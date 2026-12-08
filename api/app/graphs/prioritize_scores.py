"""Where the ranking's inputs live (T5.3, ADR-039): the `score` table, behind a Protocol the tests fake.

- Agent rows: one per ranked request and prioritize run (`run_id`), with the factors as code computed them
  at run time (history) and the model's `Judgment` in `details` (what `prioritize_ranking.rerank` reads).
- PO rows (`source = po`, no run): each override writes the request's full override state; the latest row per
  request is the current one, the earlier rows are its history.

Both writes stage `ranking.updated` in their transaction (ADR-064): a run's ranking (actor `pipeline`, its
size), the PO's override of one request (actor `po`, its key).
"""

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.db.models import CustomerRequest, Framework, Run, Score, ScoreSource
from app.domain.activity import NewEvent, run_key
from app.domain.keys import format_key
from app.domain.scoring import FeatureScore
from app.graphs.prioritize_ranking import Judgment, Override, RunInfo


class ScoresStore(Protocol):
    async def save_run(
        self,
        run_id: int,
        judgments: dict[int, Judgment],
        scores: dict[int, FeatureScore],
        provider: str,
        model: str,
    ) -> None: ...

    async def latest(self) -> tuple[RunInfo | None, dict[int, Judgment]]:
        """The judgments of the latest run that saved any, and that run; `(None, {})` before the first."""
        ...

    async def overrides(self) -> dict[int, Override]: ...

    async def save_override(self, request_id: int, override: Override) -> None: ...

    async def request_kind(self, request_id: int) -> str | None:
        """`feature` or `bug`; None when there is no such request."""
        ...


class SqlScores:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def save_run(
        self,
        run_id: int,
        judgments: dict[int, Judgment],
        scores: dict[int, FeatureScore],
        provider: str,
        model: str,
    ) -> None:
        async with self._sessions() as session, session.begin():
            for rid, judgment in judgments.items():
                score = scores[rid]
                session.add(
                    Score(
                        request_id=rid,
                        framework=Framework.RICE,
                        reach=score.reach.value,
                        impact=score.impact.value,
                        confidence=score.confidence.value,
                        effort=score.effort.points,
                        value=score.value,
                        moscow=judgment.category,
                        rationale=judgment.rationale,
                        source=ScoreSource.AGENT,
                        provider=provider,
                        model=model,
                        run_id=run_id,
                        details=judgment.model_dump(mode="json"),
                    )
                )
            if judgments:
                ranked = {"ranked": len(judgments)}
                ranking = NewEvent("ranking.updated", "pipeline", (run_key(run_id),), ranked, run_id)
                await stage(session, ranking)

    async def latest(self) -> tuple[RunInfo | None, dict[int, Judgment]]:
        async with self._sessions() as session:
            run_id = await session.scalar(
                select(Score.run_id)
                .where(Score.source == ScoreSource.AGENT, Score.run_id.is_not(None))
                .order_by(Score.run_id.desc())
                .limit(1)
            )
            if run_id is None:
                return None, {}
            run = await session.get(Run, run_id)
            rows = (
                await session.execute(
                    select(Score.request_id, Score.details).where(
                        Score.run_id == run_id, Score.source == ScoreSource.AGENT
                    )
                )
            ).all()
        assert run is not None  # the foreign key
        stats = run.stats or {}
        info = RunInfo(
            run_id=run_id,
            scored_at=run.finished_at or run.started_at,
            lens=stats.get("lens"),
            provider=run.provider,
            model=run.model,
        )
        return info, {rid: Judgment.model_validate(details) for rid, details in rows}

    async def overrides(self) -> dict[int, Override]:
        query = (
            select(Score.request_id, Score.details)
            .where(Score.source == ScoreSource.PO)
            .order_by(Score.request_id, Score.created_at.desc(), Score.id.desc())
            .distinct(Score.request_id)  # Postgres DISTINCT ON: the latest row per request
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).all()
        return {rid: Override.model_validate(details or {}) for rid, details in rows}

    async def save_override(self, request_id: int, override: Override) -> None:
        async with self._sessions() as session, session.begin():
            session.add(
                Score(
                    request_id=request_id,
                    framework=Framework.RICE,
                    effort=override.effort_points,
                    moscow=override.moscow,
                    rationale=override.note,
                    source=ScoreSource.PO,
                    details=override.model_dump(mode="json"),
                )
            )
            overridden = {"override": sorted(override.model_dump(exclude_none=True, exclude={"note"}))}
            refs = (format_key("request", request_id),)
            await stage(session, NewEvent("ranking.updated", "po", refs, overridden))

    async def request_kind(self, request_id: int) -> str | None:
        async with self._sessions() as session:
            kind = await session.scalar(select(CustomerRequest.kind).where(CustomerRequest.id == request_id))
        return None if kind is None else str(kind)
