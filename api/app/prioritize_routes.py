"""Prioritization endpoints (T5.3, ADR-039): run the model's judgments once, re-rank by code at will.

- `POST /prioritize/run[?lens=]` starts the `prioritize` graph in the background (202 with its run id at once;
  follow it at `GET /runs/{id}/trace`). About 30 model calls, one at a time: it refuses to start (409) while
  another prioritize run or an analysis runs, since both share the one local model and an analysis changes
  the requests being judged, and while the console's reset clears them (TC.9).
- `GET /prioritize/run`: `{run_id, running}`, the last run this API process started and whether it still
  runs. The Priorisation screen reads it on load: a page reloaded mid-run (or opened while the console's run
  goes on) finds the run and follows its trace again, which replays from the first event. After a 409 it also
  tells the screen which run is in the way: `running` true is a prioritize run, false an analysis. The run
  table is not read for this: a run row left unfinished by a crashed process would look like a live run.
- `GET /prioritize[?lens=&capacity=]`: the ranking now, rebuilt by code from the last run's judgments, the
  requests' current evidence and the PO's overrides (`graphs/prioritize_ranking.rerank`). No model call.
  `capacity` (story points, T7.2) tries another sprint capacity: it moves MoSCoW, never RICE or the rank, and
  is not saved.
- `PATCH /requests/{id}/score[?lens=&capacity=]`: the PO overrides Impact level, Effort points and/or the
  MoSCoW ceiling, with an optional note (`null` clears a field). Stored as a `source = po` row; answers with
  the new ranking under the same lens and capacity, so the screen re-ranks without a second call.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.domain.scoring import ImpactLevel, MoSCoW
from app.graph_runs import (
    GraphRunner,
    RunStatus,
    Started,
    get_analysis_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_trace_hub,
)
from app.graphs.prioritize import PrioritizeContext, prioritize_context, run_prioritize
from app.graphs.prioritize_ranking import Override, Ranking, rerank
from app.graphs.prioritize_scores import ScoresStore, SqlScores
from app.graphs.prioritize_store import CandidateSource, SqlRequestCandidates
from app.graphs.trace import TraceHub
from app.llm_routes import Router
from app.seed.world import World, load_world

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
    return RankingSources(requests=SqlRequestCandidates(sessions), scores=SqlScores(sessions), world=_world())


Sources = Annotated[RankingSources, Depends(get_ranking_sources)]
LENS_HELP = "a strategy lens id (strategy.yaml lenses); none: plain count"
Lens = Annotated[str | None, Query(description=LENS_HELP)]
CAPACITY_HELP = "story points to try instead of the sprint's (strategy.yaml); not saved"
Capacity = Annotated[float | None, Query(ge=0, le=500, description=CAPACITY_HELP)]


async def current_ranking(
    sources: RankingSources, lens: str | None, capacity: float | None = None
) -> Ranking:
    """The ranking now, rebuilt by code; `ValueError` on an unknown lens. Shared by the routes and the chat
    assistant's tools (T8.1), each mapping the error its own way."""
    run, judgments = await sources.scores.latest()
    return rerank(
        await sources.requests.candidates(),
        run,
        judgments,
        await sources.scores.overrides(),
        sources.world,
        lens,
        capacity=capacity,
    )


async def ranking_or_422(sources: RankingSources, lens: str | None, capacity: float | None) -> Ranking:
    try:
        return await current_ranking(sources, lens, capacity)
    except ValueError as e:  # an unknown lens
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/prioritize")
async def get_prioritize(sources: Sources, lens: Lens = None, capacity: Capacity = None) -> Ranking:
    """The ranking now: the last run's judgments, the current evidence, the PO's overrides. No model call."""
    return await ranking_or_422(sources, lens, capacity)


# ── The PO's override ───────────────────────────────────────────────────────────────────────────────


class OverridePatch(BaseModel):
    """Any subset of the overridable inputs; a field sent as `null` clears that override."""

    model_config = ConfigDict(extra="forbid")

    impact_level: ImpactLevel | None = None
    effort_points: float | None = Field(default=None, gt=0, le=100)
    moscow: MoSCoW | None = None
    note: str | None = Field(default=None, max_length=500)


@router.patch("/requests/{request_id}/score")
async def override_score(
    request_id: int,
    patch: OverridePatch,
    sources: Sources,
    lens: Lens = None,
    capacity: Capacity = None,
) -> Ranking:
    """Overrides the model's inputs for one request and answers with the re-ranked list."""
    kind = await sources.scores.request_kind(request_id)
    if kind is None:
        raise HTTPException(status_code=404, detail=f"request {request_id} does not exist")
    if kind == "bug":
        raise HTTPException(status_code=422, detail="a bug is triaged by severity, never ranked")
    current = (await sources.scores.overrides()).get(request_id, Override())
    changes = {name: getattr(patch, name) for name in patch.model_fields_set}  # validated by OverridePatch
    await sources.scores.save_override(request_id, current.model_copy(update=changes))
    return await ranking_or_422(sources, lens, capacity)


# ── The model's run ─────────────────────────────────────────────────────────────────────────────────


def get_prioritize_context_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[..., PrioritizeContext]:
    """The live dependencies (the tests override this with fakes)."""
    return lambda llm, lens: prioritize_context(settings, llm, log_call=lambda line: None, lens=lens)


Runner = Annotated[GraphRunner, Depends(get_prioritize_runner)]


@router.get("/prioritize/run")
async def prioritize_run_status(runner: Runner) -> RunStatus:
    """The last prioritize run of this API process and whether it still runs (follow it at its trace)."""
    return runner.status()


@router.post("/prioritize/run", status_code=202)
async def prioritize_run(
    llm: Router,
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Runner,
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
    make_context: Annotated[Callable[..., PrioritizeContext], Depends(get_prioritize_context_factory)],
    lens: Lens = None,
) -> Started:
    """Starts `prioritize` on the active provider; follow it at `GET /runs/{run_id}/trace`."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="a prioritize run is already running")
    if analysis.busy:
        raise HTTPException(status_code=409, detail="an analysis is running: prioritize once it is done")
    if reset.busy:
        raise HTTPException(status_code=409, detail="a reset is running: prioritize once it is done")
    context = make_context(llm, lens)
    try:
        context.segment_weights()  # an unknown lens is refused before any row or call
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return Started(
        run_id=await runner.launch(
            lambda on_started: run_prioritize(context, trace=hub, on_started=on_started)
        )
    )
