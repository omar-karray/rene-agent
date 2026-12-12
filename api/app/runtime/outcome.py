"""The end-of-run outcome summary of Analysis and Prioritize (TC.9): the facts, gathered when a run ends.

`run_analyze` and `run_prioritize` call `analysis_outcome` / `prioritize_outcome` once their report is built,
when their context has an `outcome` source (the live one is `SqlOutcomeSource`; tests leave it out or pass a
fake). The summary itself is assembled and compared by pure code in `domain/run_outcome.py`.

- Analysis reads the state the data is in after the run, from Postgres: themes, requests by kind, bug requests
  by severity (`prioritization/rules/triage.py` on their reports, each report's kind its needs' in that
  request, `domain/needs.evidence_kind`, at the demo clock, as `GET /triage` computes it), feedback read, and
  feedback with an open need (`domain/needs.is_open`: to build or fix, or not grounded yet) held by no theme
  (`unthemed`, analysis v2: a feedback reaches a theme through its needs' requests; one with no need, or whose
  needs the documentation answers, is never meant to).
- The S1 alarm (plan LB.5, ADR-123): the bug requests' severity that counts (the PO's override, else code's
  triage) read before a run and after it (`OutcomeSource.severities`); `s1_alarms` keeps, by key, each bug
  request the run made S1 with the report that tipped it (`bugs/alarm.new_s1`), for the run's stats
  (`alarms`): its end event carries them to the open chat (`db/runs.end_event`, `activity/heard.py`). The
  batch analysis (`analysis/graphs/runner.py`) and each guided step (`analysis/guided/session.py`) raise it.
- Prioritize needs nothing but its own report: the ranking and its titles are in it.
- Both count the run's retries in the call log (`llm_call`): a call carrying the retry message of
  `core/llm.py` is the second ask after a refused answer, so it is recognised by that message's opening, as
  the console's prompt view does (`prompt_usage.marker`).

A summary is a convenience for whoever tunes models and prompts: one that cannot be gathered is logged and
left out (`None`), never a failed run.
"""

import logging
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, cast

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import RequestFeedback, open_need, request_needs
from app.bugs.alarm import SeverityNow, new_s1
from app.core.llm import RETRY_PROMPT
from app.db.models import (
    Account,
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    LlmCall,
    RequestKind,
    Theme,
    feedback_theme,
)
from app.domain.keys import format_key
from app.domain.needs import NeedFacts, evidence_kind
from app.domain.run_outcome import AnalysisOutcome, PrioritizeOutcome, run_cost, top_ranked
from app.domain.vocabulary import FeedbackKind, Segment, Severity
from app.prioritization.rules.triage import Report, Triage, TriageRules, triage

log = logging.getLogger(__name__)

RETRY_MARKER = RETRY_PROMPT.split("{", 1)[0]  # what a retry's last message opens with


@dataclass(frozen=True)
class DataState:
    """The derived data after an Analysis run, counted by Postgres and triaged by code."""

    themes: int
    requests: dict[str, int]
    bugs_by_severity: dict[str, int]
    read: int
    unthemed: int


class OutcomeSource(Protocol):
    async def data_state(self) -> DataState: ...

    async def severities(self) -> dict[int, SeverityNow]:
        """Each bug request with a counted report: its severity that counts now (the PO's override, else
        code's triage) and the reports triage counted."""
        ...

    async def retries(self, run_id: int) -> int:
        """The run's model calls that re-asked after a refused answer."""
        ...


class SqlOutcomeSource:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        triage_rules: TriageRules,
        clock: Callable[[], datetime],
    ) -> None:
        self._sessions = sessions
        self._rules = triage_rules
        self._clock = clock

    async def data_state(self) -> DataState:
        themed = select(feedback_theme.c.feedback_id).where(feedback_theme.c.feedback_id == Feedback.id)
        with_open_need = select(FeedbackNeed.feedback_id).where(open_need())
        async with self._sessions() as session:
            themes = await session.scalar(select(func.count()).select_from(Theme))
            kinds = (
                await session.execute(
                    select(CustomerRequest.kind, func.count()).group_by(CustomerRequest.kind)
                )
            ).tuples()
            read = await session.scalar(select(func.count(Feedback.processed_at)))
            unthemed = await session.scalar(
                select(func.count())
                .select_from(Feedback)
                .where(Feedback.processed_at.is_not(None), Feedback.id.in_(with_open_need), ~themed.exists())
            )
            reports = (await session.execute(_BUG_REPORTS)).tuples().all()
            placed = await request_needs(session)
        return DataState(
            themes=themes or 0,
            requests={str(kind): n for kind, n in kinds},
            bugs_by_severity=bug_severities(reports, placed, self._rules, self._clock()),
            read=read or 0,
            unthemed=unthemed or 0,
        )

    async def severities(self) -> dict[int, SeverityNow]:
        overrides = select(CustomerRequest.id, CustomerRequest.po_severity).where(
            CustomerRequest.kind == RequestKind.BUG, CustomerRequest.po_severity.is_not(None)
        )
        async with self._sessions() as session:
            reports = (await session.execute(_BUG_REPORTS)).tuples().all()
            placed = await request_needs(session)
            theirs = (await session.execute(overrides)).tuples().all()
        triaged = triage_bugs(reports, placed, self._rules, self._clock())
        said = {i: cast(Severity, str(po.value)) for i, po in theirs if po is not None}
        return severities_now(triaged, said)

    async def retries(self, run_id: int) -> int:
        last = LlmCall.messages[-1]["content"].astext
        async with self._sessions() as session:
            count = await session.scalar(
                select(func.count()).where(
                    LlmCall.run_id == run_id, last.startswith(RETRY_MARKER, autoescape=True)
                )
            )
        return count or 0


# A bug request's reports, as triage reads them (the same columns as `GET /triage`); a bug request with no
# evidence has no row here and no severity to count.
_BUG_REPORTS = (
    select(
        Evidence.request_id,
        Feedback.id,
        Feedback.kind,
        Feedback.account_id,
        Account.segment,
        Feedback.urgency,
        Feedback.received_at,
        Feedback.suspicious_instruction,
    )
    .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
    .join(Feedback, Feedback.id == Evidence.feedback_id)
    .outerjoin(Account, Account.id == Feedback.account_id)
    .where(CustomerRequest.kind == RequestKind.BUG)
)


def bug_severities(
    rows: Iterable[tuple[Any, ...]],
    placed: Mapping[RequestFeedback, Sequence[NeedFacts]],
    rules: TriageRules,
    now: datetime,
) -> dict[str, int]:
    """Bug requests by code's severity (the run's outcome counts code's, not the PO's)."""
    found = Counter(t.severity for t in triage_bugs(rows, placed, rules, now).values())
    return dict(sorted(found.items()))


def triage_bugs(
    rows: Iterable[tuple[Any, ...]],
    placed: Mapping[RequestFeedback, Sequence[NeedFacts]],
    rules: TriageRules,
    now: datetime,
) -> dict[int, Triage]:
    """Each bug request's triage, from its evidence rows (`_BUG_REPORTS`) and the needs placed in it: each
    report's kind is its needs' in that request (`needs.evidence_kind`), as `GET /triage` reads it."""
    by_request: dict[int, list[Report]] = defaultdict(list)
    for request, feedback, kind, account, segment, urgency, at, flag in rows:
        by_request[request].append(
            Report(
                feedback_id=feedback,
                kind=evidence_kind(cast(FeedbackKind | None, kind), placed.get((request, feedback), ())),
                account_id=account,
                segment=cast(Segment | None, segment),
                urgency=urgency,
                received_at=at,
                suspicious=bool(flag),
            )
        )
    return {request: triage(reports, rules, now) for request, reports in by_request.items()}


def severities_now(
    triaged: Mapping[int, Triage], overrides: Mapping[int, Severity]
) -> dict[int, SeverityNow]:
    """The severity that counts per bug request (the PO's override, else code's), with the reports counted."""
    return {
        request: SeverityNow(overrides.get(request, t.severity), t.counted) for request, t in triaged.items()
    }


# ── The S1 alarm (plan LB.5) ────────────────────────────────────────────────────────────────────────


async def severities_before(source: OutcomeSource | None) -> dict[int, Severity] | None:
    """The bug requests' severity that counts before a run; None without a source, or when it cannot be read
    (the alarm is a courtesy: it never fails the run)."""
    if source is None:
        return None
    try:
        return {request: now.severity for request, now in (await source.severities()).items()}
    except Exception:
        log.warning("the severities before the run could not be read: no S1 alarm", exc_info=True)
        return None


async def s1_alarms(
    source: OutcomeSource | None, before: Mapping[int, Severity] | None
) -> list[dict[str, str]]:
    """The bug requests the run made S1, by key, with the report that tipped each (`bugs/alarm.new_s1`):
    `[{"request": "REQ-34", "feedback": "FB-29"}]`; none when nothing was read before, or now."""
    if source is None or before is None:
        return []
    try:
        after = await source.severities()
    except Exception:
        log.warning("the severities after the run could not be read: no S1 alarm", exc_info=True)
        return []
    return [
        {"request": format_key("request", a.request_id), "feedback": format_key("feedback", a.feedback_id)}
        for a in new_s1(before, after)
    ]


async def analysis_outcome(
    source: OutcomeSource,
    run_id: int,
    steps: Iterable[Mapping[str, Any]],
    *,
    failed: int,
    seconds: float,
) -> dict[str, Any] | None:
    """The outcome of an Analysis run, for `stats["outcome"]`; None when it cannot be gathered."""
    try:
        state = await source.data_state()
        cost = run_cost(steps, retries=await source.retries(run_id), failed=failed, seconds=seconds)
    except Exception:  # a summary never fails the run it describes
        log.warning("analysis run %s: outcome summary skipped", run_id, exc_info=True)
        return None
    outcome = AnalysisOutcome(
        themes=state.themes,
        requests=state.requests,
        bugs_by_severity=state.bugs_by_severity,
        read=state.read,
        unthemed=state.unthemed,
        cost=cost,
    )
    return outcome.model_dump(mode="json")


async def prioritize_outcome(
    source: OutcomeSource,
    run_id: int,
    steps: Iterable[Mapping[str, Any]],
    *,
    lens: str | None,
    candidates: int,
    ranked: Iterable[tuple[int, str, float, str]],
    unscored: int,
    set_aside: int,
    failed: int,
    seconds: float,
) -> dict[str, Any] | None:
    """The outcome of a Prioritize run: `ranked` is its plan as `(rank, title, rice, moscow)`."""
    ranked = list(ranked)
    try:
        cost = run_cost(steps, retries=await source.retries(run_id), failed=failed, seconds=seconds)
    except Exception:
        log.warning("prioritize run %s: outcome summary skipped", run_id, exc_info=True)
        return None
    outcome = PrioritizeOutcome(
        lens=lens,
        candidates=candidates,
        ranked=len(ranked),
        unscored=unscored,
        set_aside=set_aside,
        top=top_ranked(ranked),
        cost=cost,
    )
    return outcome.model_dump(mode="json")
