"""What the `prioritize` graph reads and writes (T5.2), behind a protocol: graph tests use an in-memory fake.

The graph's input is a `CandidateSource`: a feature request (or a bug cluster) with its evidence as scoring
reads it (`domain.scoring.Evidence`: account, segment, channel, kind, sentiment, flags) **and** the words the
model may read (the feedback text, its verbatim key quote). Scoring never sees the words; the model never sees
the counts it would be tempted to compute with.

Until T4.4 extracts feature requests (the `feature_request` table is empty), `SqlThemeStandIns` builds one
stand-in candidate per analyze theme: its label and summary as the request, its members as the evidence. A
theme whose members are mostly bugs stands in for a bug cluster (severity triage, never RICE). Members with no
account (a Cadenza employee relaying a customer: the claim is read by the pressure detection later, ADR-027)
are left out, since scoring counts accounts.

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

from app.db.models import Account, Feedback, Run, Theme, feedback_theme
from app.domain.scoring import Evidence

GRAPH_NAME = "prioritize"


class CandidateSource(BaseModel):
    """One thing to prioritise, as collected: what scoring counts and what the model may read."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    kind: Literal["feature", "bug"] = "feature"
    title: str
    description: str = ""
    evidence: tuple[Evidence, ...] = ()
    texts: Mapping[str, str] = {}  # feedback id → the customer's text
    quotes: Mapping[str, str] = {}  # feedback id → its verbatim key quote (extraction), when it has one
    points: float | None = None  # story points of an estimated story (T6.3); None: the model sizes it
    stand_in: str | None = None  # what this candidate stands in for ("theme 3"), until T4.4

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


# ── Stand-ins from themes (until T4.4) ──────────────────────────────────────────────────────────────


class MemberRow(BaseModel):
    """A theme member as the stand-in query reads it."""

    model_config = ConfigDict(frozen=True)

    feedback_id: str
    account_id: str
    segment: str
    channel: str
    kind: str
    sentiment: float
    suspicious: bool
    text: str
    quote: str | None


def stand_in(theme_id: int, label: str, summary: str, members: Sequence[MemberRow]) -> CandidateSource:
    """A theme read as a feature request: mostly bugs (strict majority) → a bug cluster, set aside."""
    bugs = sum(1 for m in members if m.kind == "bug")
    evidence = tuple(
        Evidence.model_validate(
            {
                "feedback_id": m.feedback_id,
                "account_id": m.account_id,
                "segment": m.segment,
                "channel": m.channel,
                "kind": m.kind,
                "sentiment": m.sentiment,
                "suspicious_instruction": m.suspicious,
            }
        )
        for m in members
    )
    return CandidateSource(
        id=f"theme-{theme_id}",
        kind="bug" if bugs * 2 > len(members) else "feature",
        title=label,
        description=summary,
        evidence=evidence,
        texts={m.feedback_id: m.text for m in members},
        quotes={m.feedback_id: m.quote for m in members if m.quote},
        stand_in=f"theme {theme_id}",
    )


class SqlThemeStandIns:
    """Reads themes as stand-in candidates; writes only the run log."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def candidates(self) -> list[CandidateSource]:
        members = (
            select(
                feedback_theme.c.theme_id,
                Feedback.id,
                Feedback.account_id,
                Account.segment,
                Feedback.channel,
                Feedback.kind,
                Feedback.sentiment,
                Feedback.suspicious_instruction,
                Feedback.raw_text,
                Feedback.key_quote,
            )
            .join(Feedback, Feedback.id == feedback_theme.c.feedback_id)
            .join(Account, Account.id == Feedback.account_id)  # inner join: members with no account left out
            .where(Feedback.processed_at.is_not(None), Feedback.kind.is_not(None))
            .order_by(feedback_theme.c.theme_id, Feedback.id)
        )
        async with self._sessions() as session:
            themes = (
                await session.execute(select(Theme.id, Theme.label, Theme.summary).order_by(Theme.id))
            ).all()
            by_theme: dict[int, list[MemberRow]] = defaultdict(list)
            for theme_id, fid, account, segment, channel, kind, sentiment, suspicious, text, quote in (
                await session.execute(members)
            ).tuples():
                by_theme[theme_id].append(
                    MemberRow(
                        feedback_id=str(fid),
                        account_id=str(account),
                        segment=str(segment),
                        channel=str(channel),
                        kind=str(kind),
                        sentiment=float(sentiment or 0.0),
                        suspicious=bool(suspicious),
                        text=text,
                        quote=quote,
                    )
                )
        return [stand_in(i, label, summary, by_theme[i]) for i, label, summary in themes if by_theme[i]]

    async def start_run(self, at: datetime, provider: str, model: str) -> int:
        async with self._sessions() as session, session.begin():
            run = Run(graph=GRAPH_NAME, provider=provider, model=model, started_at=at)
            session.add(run)
            await session.flush()
            return run.id

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(update(Run).where(Run.id == run_id).values(finished_at=at, stats=stats))
