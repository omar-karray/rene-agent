"""What the `prioritize` graph reads and writes (T5.2, T4.4), behind a protocol: graph tests use an in-memory
fake.

The graph's input is a `CandidateSource`: a request (a feature, or a bug to triage) with its evidence as
scoring reads it (`domain.scoring.Evidence`: account, segment, channel, kind, sentiment, flags) **and** the
words the model may read (the feedback text, its verbatim key quote). Scoring never sees the words; the model
never sees the counts it would be tempted to compute with.

`SqlRequestCandidates` reads the `request` and `evidence` tables the analysis fills (T4.4, ADR-037; since
v2, evidence derived from the needs, ADR-057): one candidate per request, its kind as saved (`bug` is set
aside for triage, never ranked), the quote of each evidence row. Each evidence row's kind is the feedback's
kind **in that request** (`domain/needs.evidence_kind`): the kind of its needs placed there, so a feedback
that reports a defect and asks for a feature backs the feature request as a feature ask (scored) and the bug
request as a bug report (triaged), and a need the documentation answers (`exists`, `shipped`) is not a
request. A feedback is one evidence row per request (the table's key): Reach counts its account once there.
Evidence whose author belongs to no account (a free-mail sender, ADR-027; a
Cadenza employee whose message names no single account) cannot be counted by Reach, which counts accounts:
it is listed as `unattributed` and left out of scoring. A staff message that names one account (the sales
e-mail about Teams, signal #8) was linked to it by ingest (TT.3, ADR-040) and scores with `internal_author`:
one account, or only staff, carrying a request is single-account pressure, which caps Confidence.

An approved story's estimate is the request's Effort (T6.3, ADR-043): `estimated_points` takes, per request,
the latest story the PO approved or pushed (highest id), never a draft or a rejected one, and its points
become `CandidateSource.points`, which scoring prefers to the model's T-shirt size. A PO override of Effort
still wins over both (ADR-039).

Nothing here writes product data: the only writes are the run log (`run` row, `graph = "prioritize"`), so a
dry run shows in the developer console with its steps and model calls. Persisting scores is T5.3.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.changes.shown import request_title
from app.db import runs
from app.db.models import Account, CustomerRequest, Evidence, Feedback, Story, StoryStatus
from app.domain import scoring
from app.domain.needs import evidence_kind
from app.domain.requests import matched_ref
from app.need_reader import own_kind, request_needs

GRAPH_NAME = "prioritize"
# The story statuses whose estimate sizes a request: decided by the PO, to be built.
DECIDED = frozenset({StoryStatus.APPROVED.value, StoryStatus.PUSHED.value})


class CandidateSource(BaseModel):
    """One thing to prioritise, as collected: what scoring counts and what the model may read."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    kind: Literal["feature", "bug"] = "feature"
    title: str
    description: str = ""
    evidence: tuple[scoring.Evidence, ...] = ()
    texts: Mapping[str, str] = {}  # feedback id → the customer's text
    quotes: Mapping[str, str] = {}  # feedback id → its verbatim key quote (extraction), when it has one
    points: float | None = None  # story points of an estimated story (T6.3); None: the model sizes it
    story_id: int | None = None  # the approved story the points come from
    unattributed: tuple[str, ...] = ()  # evidence with no account: shown to the PO, not scored
    backlog: str | None = None  # the reference of the work item it matched (« CAD-7 »), None: new
    theme_id: int | None = None  # the theme it was gathered from; None: a residual need (TU.3: links only)

    @model_validator(mode="after")
    def _texts_cover_evidence(self) -> "CandidateSource":
        missing = sorted({e.feedback_id for e in self.evidence} - set(self.texts))
        if missing:
            raise ValueError(f"{self.id}: no text for evidence {missing}")
        return self


class PrioritizeStore(Protocol):
    async def candidates(self) -> list[CandidateSource]:
        """Everything to prioritise, in a stable order."""
        ...

    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


# ── Requests (T4.4) ─────────────────────────────────────────────────────────────────────────────────


class EvidenceRow(BaseModel):
    """One evidence row of a request, joined to its feedback and account, as the query reads it."""

    model_config = ConfigDict(frozen=True)

    feedback_id: str
    account_id: str | None  # None: an author of no account (ADR-027)
    segment: str | None
    channel: str
    kind: str  # the feedback's kind in this request (`needs.evidence_kind`)
    sentiment: float
    suspicious: bool
    text: str
    quote: str
    internal: bool = False  # written by Cadenza staff relaying the account (TT.3)


def estimated_points(
    stories: Sequence[tuple[int, int, str, int | None]],
) -> dict[int, tuple[int, int]]:
    """`(request id, story id, status, points)` rows → per request, the latest approved or pushed story (the
    highest id) and its points, when it has some. A draft is not decided yet and a rejected story will not be
    built: neither sizes the request."""
    decided = sorted((s for s in stories if s[2] in DECIDED), key=lambda s: s[1])  # by story id
    latest = {rid: (sid, points) for rid, sid, _, points in decided}  # the highest id is written last
    return {rid: (sid, points) for rid, (sid, points) in latest.items() if points is not None}


def candidate_of(
    request_id: int,
    kind: Literal["feature", "bug"],
    title: str,
    description: str,
    rows: Sequence[EvidenceRow],
    backlog: str | None = None,
    estimate: tuple[int, int] | None = None,
    theme_id: int | None = None,
) -> CandidateSource:
    """A saved request as prioritize reads it: evidence of an account scores, the rest is listed."""
    attributed = [r for r in rows if r.account_id is not None and r.segment is not None]
    evidence = tuple(
        scoring.Evidence.model_validate(
            {
                "feedback_id": r.feedback_id,
                "account_id": r.account_id,
                "segment": r.segment,
                "channel": r.channel,
                "kind": r.kind,
                "sentiment": r.sentiment,
                "suspicious_instruction": r.suspicious,
                "internal_author": r.internal,
            }
        )
        for r in attributed
    )
    return CandidateSource(
        id=f"fr-{request_id}",
        kind=kind,
        title=title,
        description=description,
        evidence=evidence,
        texts={r.feedback_id: r.text for r in rows},
        quotes={r.feedback_id: r.quote for r in rows},
        unattributed=tuple(r.feedback_id for r in rows if r.account_id is None or r.segment is None),
        backlog=backlog,
        points=None if estimate is None else estimate[1],
        story_id=None if estimate is None else estimate[0],
        theme_id=theme_id,
    )


class SqlRequestCandidates:
    """Reads the saved requests as candidates; writes only the run log."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def candidates(self) -> list[CandidateSource]:
        rows_query = (
            select(
                Evidence.request_id,
                Feedback.id,
                Feedback.account_id,
                Account.segment,
                Feedback.channel,
                Feedback.kind,
                Feedback.sentiment,
                Feedback.suspicious_instruction,
                Feedback.internal_author,
                Feedback.raw_text,
                Evidence.quote,
            )
            .join(Feedback, Feedback.id == Evidence.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)  # no account: listed, not scored
            .where(Feedback.processed_at.is_not(None), Feedback.kind.is_not(None))
            .order_by(Evidence.request_id, Feedback.id)
        )
        requests_query = select(
            CustomerRequest.id,
            CustomerRequest.kind,
            request_title(),
            CustomerRequest.description,
            CustomerRequest.backlog_match,
            CustomerRequest.theme_id,
        ).order_by(CustomerRequest.id)
        stories_query = select(Story.request_id, Story.id, Story.status, Story.points)
        async with self._sessions() as session:
            placed = await request_needs(session)
            by_request: dict[int, list[EvidenceRow]] = defaultdict(list)
            for row in (await session.execute(rows_query)).tuples():
                (
                    request_id,
                    fid,
                    account,
                    segment,
                    channel,
                    kind,
                    sentiment,
                    suspicious,
                    internal,
                    text,
                    quote,
                ) = row
                by_request[request_id].append(
                    EvidenceRow(
                        feedback_id=str(fid),
                        account_id=account,
                        segment=None if segment is None else str(segment),
                        channel=str(channel),
                        kind=str(evidence_kind(own_kind(kind), placed.get((request_id, fid), ()))),
                        sentiment=float(sentiment or 0.0),
                        suspicious=bool(suspicious),
                        internal=bool(internal),
                        text=text,
                        quote=quote,
                    )
                )
            requests = (await session.execute(requests_query)).tuples().all()
            estimates = estimated_points(
                [
                    (rid, sid, str(status), points)
                    for rid, sid, status, points in await session.execute(stories_query)
                ]
            )
        return [
            candidate_of(
                i,
                "bug" if kind == "bug" else "feature",
                title,
                description,
                by_request[i],
                matched_ref(m),
                estimates.get(i),
                theme,
            )
            for i, kind, title, description, m, theme in requests
            if by_request[i]
        ]

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, GRAPH_NAME, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)
