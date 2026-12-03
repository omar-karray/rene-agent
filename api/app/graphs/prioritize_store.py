"""What the `prioritize` graph reads and writes (T5.2, T4.4), behind a protocol: graph tests use an in-memory
fake.

The graph's input is a `CandidateSource`: a feature request (or a bug to triage) with its evidence as scoring
reads it (`domain.scoring.Evidence`: account, segment, channel, kind, sentiment, flags) **and** the words the
model may read (the feedback text, its verbatim key quote). Scoring never sees the words; the model never sees
the counts it would be tempted to compute with.

`SqlFeatureRequests` reads the `feature_request` and `evidence` tables the `analyze` graph fills (T4.4,
ADR-037): one candidate per request, its kind as saved (`bug` is set aside for triage, never ranked), the
quote of each evidence row. Evidence whose author belongs to no account (a Cadenza employee relaying a
customer, a free-mail sender: ADR-027) cannot be counted by Reach, which counts accounts: it is listed as
`unattributed` and left out of scoring. The sales e-mail about Teams (signal #8) is such a request until the
pressure detection (TT.3) attributes the account it names: listed, never boosted.

Nothing here writes product data: the only writes are the run log (`run` row, `graph = "prioritize"`), so a
dry run shows in the developer console with its steps and model calls. Persisting scores is T5.3.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Account, Evidence, FeatureRequest, Feedback, Run
from app.domain import scoring

GRAPH_NAME = "prioritize"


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
    unattributed: tuple[str, ...] = ()  # evidence with no account: shown to the PO, not scored
    backlog: str | None = None  # the work item it matched (« CAD-7 Tâches récurrentes »), None: new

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

    async def start_run(self, at: datetime, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None: ...


# ── Feature requests (T4.4) ─────────────────────────────────────────────────────────────────────────


class EvidenceRow(BaseModel):
    """One evidence row of a request, joined to its feedback and account, as the query reads it."""

    model_config = ConfigDict(frozen=True)

    feedback_id: str
    account_id: str | None  # None: an author of no account (ADR-027)
    segment: str | None
    channel: str
    kind: str
    sentiment: float
    suspicious: bool
    text: str
    quote: str


def matched_ref(backlog_match: Mapping[str, Any] | None) -> str | None:
    """« CAD-7 Tâches récurrentes » from a stored backlog check (`feature_match.BacklogMatch` as JSON; read as
    a mapping here, since the analyze modules import this one)."""
    if not backlog_match or not backlog_match.get("work_item_id"):
        return None
    for item in backlog_match.get("shortlist", []):
        if item.get("id") == backlog_match["work_item_id"]:
            return f"{item.get('ref', '')} {item.get('title', '')}".strip()
    return str(backlog_match["work_item_id"])


def candidate_of(
    request_id: int,
    kind: Literal["feature", "bug"],
    title: str,
    description: str,
    rows: Sequence[EvidenceRow],
    backlog: str | None = None,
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
    )


class SqlFeatureRequests:
    """Reads the saved feature requests as candidates; writes only the run log."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def candidates(self) -> list[CandidateSource]:
        rows_query = (
            select(
                Evidence.feature_request_id,
                Feedback.id,
                Feedback.account_id,
                Account.segment,
                Feedback.channel,
                Feedback.kind,
                Feedback.sentiment,
                Feedback.suspicious_instruction,
                Feedback.raw_text,
                Evidence.quote,
            )
            .join(Feedback, Feedback.id == Evidence.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)  # no account: listed, not scored
            .where(Feedback.processed_at.is_not(None), Feedback.kind.is_not(None))
            .order_by(Evidence.feature_request_id, Feedback.id)
        )
        requests_query = select(
            FeatureRequest.id,
            FeatureRequest.kind,
            FeatureRequest.title,
            FeatureRequest.description,
            FeatureRequest.backlog_match,
        ).order_by(FeatureRequest.id)
        async with self._sessions() as session:
            by_request: dict[int, list[EvidenceRow]] = defaultdict(list)
            for request_id, fid, account, segment, channel, kind, sentiment, suspicious, text, quote in (
                await session.execute(rows_query)
            ).tuples():
                by_request[request_id].append(
                    EvidenceRow(
                        feedback_id=str(fid),
                        account_id=account,
                        segment=None if segment is None else str(segment),
                        channel=str(channel),
                        kind=str(kind),
                        sentiment=float(sentiment or 0.0),
                        suspicious=bool(suspicious),
                        text=text,
                        quote=quote,
                    )
                )
            requests = (await session.execute(requests_query)).tuples().all()
        return [
            candidate_of(
                i, "bug" if kind == "bug" else "feature", title, description, by_request[i], matched_ref(m)
            )
            for i, kind, title, description, m in requests
            if by_request[i]
        ]

    async def start_run(self, at: datetime, provider: str, model: str) -> int:
        async with self._sessions() as session, session.begin():
            run = Run(graph=GRAPH_NAME, provider=provider, model=model, started_at=at)
            session.add(run)
            await session.flush()
            return run.id

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(update(Run).where(Run.id == run_id).values(finished_at=at, stats=stats))
