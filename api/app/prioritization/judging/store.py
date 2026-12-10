"""The model's judgments, one per request, in the `score` table (agent rows), behind a Protocol the tests fake
(`tests/prioritization/support/fakes.py`). Review D4 and D6, migration 0022.

- A run saves one agent row per request it judged: the `Judgment` in `details`, its `fingerprint`, its
  `facts`, the run's id, provider and model, the factors at run time (history). It saves what it judged even
  when a later step lost the provider (the explain step stopping keeps the assessments and ceilings). A
  request it did not judge again but whose rationale it rewrote (missing or stale) gets a row too: the same
  judgment, the new rationale, the facts it was written against.
- `latest` reads the **latest agent row per request** (Postgres `DISTINCT ON`), whatever run wrote it: a run
  that judged three requests leaves the others' judgments in place. Only v2 rows count (they carry a
  fingerprint): v1's rows keep v1's judgment shape until the cutover.
- `save_rationale` writes an on-demand rationale (« Expliquer », D8) on the request's latest row, in place,
  with the facts it was written against, so it reads fresh: one call outside a run, never a new row (a row
  would make that call a « run » of one request).
- Both writes stage `ranking.updated` in their transaction (ADR-064), as v1 does.
"""

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Select, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.db.models import Framework, Run, Score, ScoreSource
from app.domain.activity import NewEvent, run_key
from app.domain.keys import format_key
from app.prioritization.rules.plan import Facts
from app.prioritization.rules.scoring import FeatureScore, ImpactLevel, MoSCoW, TShirt


class Judgment(BaseModel):
    """The model's judgment of one request, as `score.details` keeps it. Citations are kept as need ids and as
    their feedback ids (rule 5): the screen opens needs, the export and René read feedback."""

    model_config = ConfigDict(frozen=True)

    impact_level: ImpactLevel
    impact_justification: str
    okr: str | None = None  # checked against the canon; None: the model named none
    cited_need_ids: tuple[int, ...]
    cited_feedback_ids: tuple[str, ...]
    effort_tshirt: TShirt
    effort_rationale: str
    moscow_proposed: MoSCoW | None  # the model's ceiling before the cap; None: the proposal failed twice
    moscow_justification: str | None
    ceiling_capped: bool = False  # the weak-signal cap lowered it (decision 3)
    rationale: str | None = None  # None: not in the horizon (on demand), or it failed twice
    rationale_cited_need_ids: tuple[int, ...] = ()
    rationale_cited_feedback_ids: tuple[str, ...] = ()
    rationale_run_id: int | None = None  # the run whose call wrote it: an on-demand one comes after the row's


class RationaleAuthor(BaseModel):
    """The call that wrote an on-demand rationale (« Expliquer »): its own run's provider, model and end, read
    back from `run` (the judgment's row keeps the batch's, which did not write that text)."""

    model_config = ConfigDict(frozen=True)

    provider: str | None
    model: str | None
    at: datetime | None


class StoredJudgment(BaseModel):
    """A judgment as read back: who wrote it, on what, and when."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    run_id: int
    judged_at: datetime
    provider: str | None = None
    model: str | None = None
    fingerprint: str
    judgment: Judgment
    facts: Facts
    rationale_by: RationaleAuthor | None = None  # an on-demand rationale's call; None: the batch's, or unread


class JudgmentStore(Protocol):
    async def save(
        self,
        run_id: int,
        judgments: Mapping[int, tuple[Judgment, str, Facts, FeatureScore]],
        provider: str,
        model: str,
    ) -> None:
        """One agent row per request: `request id → (judgment, fingerprint, facts, the score at run time)`."""
        ...

    async def latest(self) -> dict[int, StoredJudgment]:
        """The latest agent row per request; {} before the first v2 run."""
        ...

    async def save_rationale(self, request_id: int, judgment: Judgment, facts: Facts) -> None:
        """An on-demand rationale (« Expliquer », D8): the request's latest judgment replaced by `judgment`
        (the same, its rationale written) and its facts by those the rationale was written against."""
        ...


def _agent_rows() -> Select[Score]:
    """v2's agent rows (a fingerprint: v1's rows have none), the latest first per request."""
    return (
        select(Score)
        .where(Score.source == ScoreSource.AGENT, Score.fingerprint.is_not(None), Score.run_id.is_not(None))
        .order_by(Score.request_id, Score.run_id.desc(), Score.id.desc())
    )


def _stored(row: Score) -> StoredJudgment:
    if row.run_id is None or row.fingerprint is None:  # `_agent_rows` selects neither
        raise ValueError(f"score {row.id}: not a v2 agent row")
    return StoredJudgment(
        request_id=row.request_id,
        run_id=row.run_id,
        judged_at=row.created_at,
        provider=row.provider,
        model=row.model,
        fingerprint=row.fingerprint,
        judgment=Judgment.model_validate(row.details),
        facts=Facts.model_validate(row.facts),
    )


class SqlJudgmentStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def save(
        self,
        run_id: int,
        judgments: Mapping[int, tuple[Judgment, str, Facts, FeatureScore]],
        provider: str,
        model: str,
    ) -> None:
        async with self._sessions() as session, session.begin():
            for request_id, (judgment, fingerprint, facts, score) in sorted(judgments.items()):
                session.add(
                    Score(
                        request_id=request_id,
                        framework=Framework.RICE,
                        reach=score.reach.value,
                        impact=score.impact.value,
                        confidence=score.confidence.value,
                        effort=score.effort.points,
                        value=score.value,
                        moscow=facts.category,
                        rationale=judgment.rationale,
                        source=ScoreSource.AGENT,
                        provider=provider,
                        model=model,
                        run_id=run_id,
                        details=judgment.model_dump(mode="json"),
                        fingerprint=fingerprint,
                        facts=facts.model_dump(mode="json"),
                    )
                )
            if judgments:
                judged = {"judged": len(judgments)}
                await stage(
                    session, NewEvent("ranking.updated", "pipeline", (run_key(run_id),), judged, run_id)
                )

    async def latest(self) -> dict[int, StoredJudgment]:
        query = _agent_rows().distinct(Score.request_id)  # Postgres DISTINCT ON: the latest row per request
        async with self._sessions() as session:
            rows = (await session.scalars(query)).all()
            stored = {row.request_id: _stored(row) for row in rows}
            on_demand = {
                s.judgment.rationale_run_id
                for s in stored.values()
                if s.judgment.rationale_run_id is not None and s.judgment.rationale_run_id != s.run_id
            }
            authors = (
                {
                    run.id: RationaleAuthor(provider=run.provider, model=run.model, at=run.finished_at)
                    for run in (await session.scalars(select(Run).where(Run.id.in_(on_demand)))).all()
                }
                if on_demand
                else {}
            )
        for request_id, s in stored.items():
            if (author := authors.get(s.judgment.rationale_run_id or 0)) is not None:
                stored[request_id] = s.model_copy(update={"rationale_by": author})
        return stored

    async def save_rationale(self, request_id: int, judgment: Judgment, facts: Facts) -> None:
        latest = _agent_rows().where(Score.request_id == request_id).with_only_columns(Score.id).limit(1)
        async with self._sessions() as session, session.begin():
            score_id = await session.scalar(latest)
            if score_id is None:
                raise LookupError(f"request {request_id}: no judgment to explain")
            await session.execute(
                update(Score)
                .where(Score.id == score_id)
                .values(
                    details=judgment.model_dump(mode="json"),
                    facts=facts.model_dump(mode="json"),
                    rationale=judgment.rationale,
                )
            )
            refs = (format_key("request", request_id),)
            explained = NewEvent("ranking.updated", "rene", refs, {"explained": 1}, judgment.rationale_run_id)
            await stage(session, explained)
