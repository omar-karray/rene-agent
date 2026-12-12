"""`GET /triage` (TT.4, signal #9, ADR-042): every bug request, most severe first, with its severity and the
inputs behind it. The single source for both screens: Insights (the theme card's badge) and Priorisation (the
bugs set aside from the ranking) join it by `request_id`; nothing copies a severity elsewhere.

Computed on read by `prioritization/rules/triage.py`, at the demo clock (`screens.catalog.get_now`, rule 13),
with the PO's thresholds from `strategy.yaml`: nothing stored, nothing to bake. No model is called. No author
field and no text is returned: the counts, the dates and the feedback ids (rule 5) are enough to open the
evidence.

A report's kind is the feedback's kind in that bug request (`domain/needs.evidence_kind`, analysis v2): its
needs placed there. So a feedback whose bug need backs the request is a bug report even when it opens with a
feature ask, and a need the documentation answers (`exists`, `shipped`) is no report. The criteria keep their
meaning: accounts with an urgent report (the feedback's urgency), accounts reporting, an enterprise account.
"""

from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import own_kind, request_needs
from app.changes.shown import request_title
from app.core.settings import get_settings
from app.db.models import Account, CustomerRequest, Evidence, Feedback, RequestKind
from app.db.session import get_sessionmaker
from app.domain.needs import evidence_kind
from app.domain.vocabulary import FeedbackKind, Segment, Severity
from app.prioritization.rules.triage import Report, Triage, TriageRules, sort_key, triage
from app.screens.catalog import Now
from app.seed.world import load_world

router = APIRouter(tags=["triage"])


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class BugRow(_Row):
    id: int
    title: str
    theme_id: int | None


class ReportRow(_Row):
    """One feedback in a bug request's evidence: what triage reads, never its author or its text."""

    request_id: int
    feedback_id: int
    kind: FeedbackKind | None
    account_id: str | None
    segment: Segment | None
    urgency: int | None
    received_at: datetime
    suspicious: bool


class TriageReader(Protocol):
    async def bugs(self) -> list[BugRow]:
        """Every request of kind `bug`."""
        ...

    async def reports(self) -> list[ReportRow]:
        """The evidence of every bug request."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class BlockingView(BaseModel):
    met: bool
    accounts: int  # accounts with a report at urgency 3
    threshold: int


class LargeView(BaseModel):
    met: bool
    accounts: int  # distinct reporting accounts
    enterprise: int  # of which enterprise: one is enough
    threshold: int


class RecencyView(BaseModel):
    recent: int  # reports of the last 14 days (demo clock)
    previous: int  # reports of the 14 days before


class TriageView(BaseModel):
    request_id: int
    title: str
    theme_id: int | None
    severity: Severity
    blocking: BlockingView
    large: LargeView
    accounts: dict[Segment, int]  # reporting accounts per segment
    reports: list[int]  # the bug reports the severity reads, by feedback id (rule 5)
    suspicious_excluded: list[int]  # set aside as instructions to an AI (signal #7)
    first_report: datetime | None
    last_report: datetime | None
    trend: RecencyView


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def _view(bug: BugRow, t: Triage, rules: TriageRules) -> TriageView:
    return TriageView(
        request_id=bug.id,
        title=bug.title,
        theme_id=bug.theme_id,
        severity=t.severity,
        blocking=BlockingView(
            met=t.blocking, accounts=len(t.blocking_accounts), threshold=rules.blocking_accounts
        ),
        large=LargeView(
            met=t.large,
            accounts=t.account_count,
            enterprise=t.accounts.get("enterprise", 0),
            threshold=rules.large_accounts,
        ),
        accounts=dict(t.accounts),
        reports=list(t.counted),
        suspicious_excluded=list(t.suspicious),
        first_report=t.first,
        last_report=t.last,
        trend=RecencyView(recent=t.trend.recent, previous=t.trend.previous),
    )


def build_triage(
    bugs: list[BugRow], reports: list[ReportRow], rules: TriageRules, at: datetime
) -> list[TriageView]:
    by_request: dict[int, list[Report]] = defaultdict(list)
    for r in reports:
        by_request[r.request_id].append(
            Report(
                feedback_id=r.feedback_id,
                kind=r.kind,
                account_id=r.account_id,
                segment=r.segment,
                urgency=r.urgency,
                received_at=r.received_at,
                suspicious=r.suspicious,
            )
        )
    found = [(bug, triage(by_request[bug.id], rules, at)) for bug in bugs]
    found.sort(key=lambda pair: sort_key(pair[0].id, pair[1]))
    return [_view(bug, t, rules) for bug, t in found]


def feedback_behind(views: list[TriageView], severity: Severity) -> frozenset[int]:
    """The bug reports behind every bug request code triages at `severity` (Flux's « Derrière un bug S1 »):
    the reports its severity reads (`reports`, rule 5), never a set-aside one."""
    return frozenset(i for view in views if view.severity == severity for i in view.reports)


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


class SqlTriageReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def bugs(self) -> list[BugRow]:
        query = (
            select(CustomerRequest.id, request_title(), CustomerRequest.theme_id)
            .where(CustomerRequest.kind == RequestKind.BUG)
            .order_by(CustomerRequest.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [BugRow(id=i, title=title, theme_id=t) for i, title, t in rows]

    async def reports(self) -> list[ReportRow]:
        query = (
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
            .order_by(Evidence.request_id, Feedback.id)
        )
        async with self._sessions() as session:
            placed = await request_needs(session)
            rows = (await session.execute(query)).tuples()
            return [  # kind and segment validated against the vocabulary (the columns' StrEnums)
                ReportRow.model_validate(
                    {
                        "request_id": request,
                        "feedback_id": i,
                        "kind": evidence_kind(own_kind(kind), placed.get((request, i), ())),
                        "account_id": account,
                        "segment": segment,
                        "urgency": urgency,
                        "received_at": at,
                        "suspicious": bool(flag),
                    }
                )
                for request, i, kind, account, segment, urgency, at, flag in rows
            ]


def get_triage_reader() -> TriageReader:
    return SqlTriageReader(get_sessionmaker())


@lru_cache
def get_triage_rules() -> TriageRules:
    """The PO's thresholds, from `seed/world/strategy.yaml` (read once). Tests override it."""
    return load_world(get_settings().repo_dir / "seed" / "world").strategy.triage


Reader = Annotated[TriageReader, Depends(get_triage_reader)]
Rules = Annotated[TriageRules, Depends(get_triage_rules)]


@router.get("/triage")
async def triage_bugs(reader: Reader, rules: Rules, at: Now) -> list[TriageView]:
    """Every bug request, most severe first, then the widest; an empty list when there is none."""
    return build_triage(await reader.bugs(), await reader.reports(), rules, at)
