"""Prioritization endpoints (T5.3, ADR-039): run the model's judgments once, re-rank by code at will.

- `POST /prioritize/run[?lens=]` starts the `prioritize` graph in the background (202 with its run id at once;
  follow it at `GET /runs/{id}/trace`). About 30 model calls, one at a time: it refuses to start (409) while
  another prioritize run or an analysis runs, since both share the one local model and an analysis changes
  the requests being judged.
- `GET /prioritize[?lens=]`: the ranking now, rebuilt by code from the last run's judgments, the requests'
  current evidence and the PO's overrides (`graphs/prioritize_ranking.rerank`). No model call.
- `PATCH /features/{id}/score[?lens=]`: the PO overrides Impact level, Effort points and/or the MoSCoW
  ceiling, with an optional note (`null` clears a field). Stored as a `source = po` row; answers with the new
  ranking, so the screen re-ranks without a second call.
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.analysis_routes import AnalysisRunner, Started, get_runner, get_trace_hub
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.domain.scoring import ImpactLevel, MoSCoW
from app.graphs.prioritize import PrioritizeContext, prioritize_context, run_prioritize
from app.graphs.prioritize_ranking import Override, Ranking, rerank
from app.graphs.prioritize_scores import ScoresStore, SqlScores
from app.graphs.prioritize_store import CandidateSource, SqlFeatureRequests
from app.graphs.trace import TraceHub
from app.llm_routes import Router
from app.seed.world import World, load_world

log = logging.getLogger(__name__)
router = APIRouter(tags=["prioritize"])


class Candidates(Protocol):
    async def candidates(self) -> list[CandidateSource]: ...


@dataclass(frozen=True)
class RankingSources:
    """What a ranking is rebuilt from (the tests override this with fakes)."""

    requests: Candidates
    scores: ScoresStore
    world: World


@lru_cache
def _world() -> World:
    return load_world(get_settings().repo_dir / "seed" / "world")


def get_ranking_sources() -> RankingSources:
    sessions = get_sessionmaker()
    return RankingSources(requests=SqlFeatureRequests(sessions), scores=SqlScores(sessions), world=_world())


Sources = Annotated[RankingSources, Depends(get_ranking_sources)]
LENS_HELP = "a strategy lens id (strategy.yaml lenses); none: plain count"
Lens = Annotated[str | None, Query(description=LENS_HELP)]


async def current_ranking(sources: RankingSources, lens: str | None) -> Ranking:
    run, judgments = await sources.scores.latest()
    try:
        return rerank(
            await sources.requests.candidates(),
            run,
            judgments,
            await sources.scores.overrides(),
            sources.world,
            lens,
        )
    except ValueError as e:  # an unknown lens
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/prioritize")
async def get_prioritize(sources: Sources, lens: Lens = None) -> Ranking:
    """The ranking now: the last run's judgments, the current evidence, the PO's overrides. No model call."""
    return await current_ranking(sources, lens)


# ── The PO's override ───────────────────────────────────────────────────────────────────────────────


class OverridePatch(BaseModel):
    """Any subset of the overridable inputs; a field sent as `null` clears that override."""

    model_config = ConfigDict(extra="forbid")

    impact_level: ImpactLevel | None = None
    effort_points: float | None = Field(default=None, gt=0, le=100)
    moscow: MoSCoW | None = None
    note: str | None = Field(default=None, max_length=500)


@router.patch("/features/{feature_request_id}/score")
async def override_score(
    feature_request_id: int, patch: OverridePatch, sources: Sources, lens: Lens = None
) -> Ranking:
    """Overrides the model's inputs for one request and answers with the re-ranked list."""
    kind = await sources.scores.request_kind(feature_request_id)
    if kind is None:
        raise HTTPException(status_code=404, detail=f"feature request {feature_request_id} does not exist")
    if kind == "bug":
        raise HTTPException(status_code=422, detail="a bug is triaged by severity, never ranked")
    current = (await sources.scores.overrides()).get(feature_request_id, Override())
    changes = {name: getattr(patch, name) for name in patch.model_fields_set}  # validated by OverridePatch
    await sources.scores.save_override(feature_request_id, current.model_copy(update=changes))
    return await current_ranking(sources, lens)


# ── The model's run ─────────────────────────────────────────────────────────────────────────────────


class PrioritizeRunner:
    """At most one prioritize run at a time; the task is kept so it is not garbage-collected mid-run."""

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    async def start(self, context: PrioritizeContext, hub: TraceHub) -> int:
        """Start a run and return its id once its `run` row exists."""
        started: asyncio.Future[int] = asyncio.get_running_loop().create_future()

        async def run() -> None:
            try:
                await run_prioritize(context, trace=hub, on_started=started.set_result)
            except Exception as e:  # already recorded in the run row and the trace; nothing awaits the task
                log.exception("prioritize run failed")
                if not started.done():  # failed before the run row existed
                    started.set_exception(e)

        self.task = asyncio.create_task(run())
        return await started


@lru_cache
def get_prioritize_runner() -> PrioritizeRunner:
    return PrioritizeRunner()


def get_prioritize_context_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[..., PrioritizeContext]:
    """The live dependencies (the tests override this with fakes)."""
    return lambda llm, lens: prioritize_context(settings, llm, log_call=lambda line: None, lens=lens)


@router.post("/prioritize/run", status_code=202)
async def prioritize_run(
    llm: Router,
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Annotated[PrioritizeRunner, Depends(get_prioritize_runner)],
    analysis: Annotated[AnalysisRunner, Depends(get_runner)],
    make_context: Annotated[Callable[..., PrioritizeContext], Depends(get_prioritize_context_factory)],
    lens: Lens = None,
) -> Started:
    """Starts `prioritize` on the active provider; follow it at `GET /runs/{run_id}/trace`."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="a prioritize run is already running")
    if analysis.busy:
        raise HTTPException(status_code=409, detail="an analysis is running: prioritize once it is done")
    context = make_context(llm, lens)
    try:
        context.segment_weights()  # an unknown lens is refused before any row or call
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return Started(run_id=await runner.start(context, hub))
