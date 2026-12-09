"""The prioritization endpoints, v2 (TV.1 V3), at the addresses the screen and René already read (owner
decision 7: `/prioritize` stays; `/triage` is its own page, unchanged). Every number is code's; no read
endpoint calls a model.

- `GET /prioritize[?lens=&horizon_sprints=]` → `PlanView`: the plan rebuilt by code from the stored judgments,
  the requests' current needs and the PO's overrides (`ranking.plan_view`). `horizon_sprints` (1 to 12) is the
  PO's trial span, never saved. 422 for an unknown lens.
- `POST /prioritize/preview {lens?, horizon_sprints?, changes: [{request_id, impact_level?, effort_points?,
  moscow?, sprint?}]}` → `PreviewView`: the moves of a what-if (a change's missing fields keep the current
  values; `sprint` pins `in` or `out` of the next sprint, `none` takes the pin away, ADR-092), nothing
  written (D10). 422 for an unknown lens.
- `POST /prioritize/run[?rejudge_all=]` → 202 `{run_id}`: starts a v2 run in the background
  (`run_prioritization`, the console's model for `prioritize`); follow it at `GET /runs/{id}/trace`. Only the
  new or changed requests are judged, every one with `rejudge_all` (« Tout réévaluer »). 409 while another
  prioritization, an analysis or a reset runs: they share the model, or change what is judged.
- `GET /prioritize/run` → `{run_id, running}`: the last run this API process started, as before.
- `POST /prioritize/explain/{request_id}[?lens=]` → `RationaleView`: « Expliquer » (D8), one model call for
  a feature outside the horizon (or a stale rationale), written on its judgment. 404 for an unknown request,
  422 for a bug or a request with no need to show, 409 for a feature not judged yet, 502 when the answer
  failed twice or the provider was lost.

The PO's overrides have no route of their own: they are the change log's `reprioritize` operation
(`POST /changes/preview`, `POST /changes`, `POST /changes/{id}/undo`, `GET /changes?target=REQ-34`), and
René's proposals are decided at `POST /proposals/{id}/decision`, as every change is.
"""

from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.settings import Settings, get_settings
from app.platform.llm import Router
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext, live_context
from app.prioritization.graphs.runner import explain_on_demand, run_prioritization
from app.prioritization.rules.capacity import MAX_SPRINTS
from app.prioritization.views import PlanView, PreviewRequest, PreviewView, RationaleView
from app.runtime.graph_runs import (
    GraphRunner,
    RunStatus,
    Started,
    get_analysis_runner,
    get_batch_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from app.seed.world import World, load_world

router = APIRouter(tags=["prioritize"])


@lru_cache
def _world(repo_dir: Path) -> World:
    return load_world(repo_dir / "seed" / "world")


def get_prioritization_context(
    settings: Annotated[Settings, Depends(get_settings)], llm: Router
) -> PrioritizationContext:
    """The live dependencies (the tests override this with fakes); the canon is read once per process."""
    return live_context(settings, llm, log_call=lambda line: None, world=_world(settings.repo_dir))


Context = Annotated[PrioritizationContext, Depends(get_prioritization_context)]
Lens = Annotated[
    str | None, Query(description="a strategy lens id (strategy.yaml lenses); none: plain count")
]
Horizon = Annotated[
    int | None,
    Query(ge=1, le=MAX_SPRINTS, description="sprints to try instead of strategy.yaml's; not saved"),
]
Runner = Annotated[GraphRunner, Depends(get_prioritize_runner)]


def _unprocessable(e: ValueError) -> HTTPException:
    return HTTPException(status_code=422, detail=str(e))


@router.get("/prioritize")
async def get_plan(context: Context, lens: Lens = None, horizon_sprints: Horizon = None) -> PlanView:
    """The plan now: the stored judgments, the current needs, the PO's overrides. No model call."""
    try:
        return await ranking.plan_view(context, lens, horizon_sprints)
    except ValueError as e:  # an unknown lens
        raise _unprocessable(e) from e


@router.post("/prioritize/preview")
async def preview(body: PreviewRequest, context: Context) -> PreviewView:
    """What the hypothetical changes would move; nothing is written."""
    try:
        return await ranking.preview(context, body)
    except ValueError as e:
        raise _unprocessable(e) from e


@router.get("/prioritize/run")
async def run_status(runner: Runner) -> RunStatus:
    """The last prioritization run of this API process and whether it still runs (follow it at its trace)."""
    return runner.status()


@router.post("/prioritize/run", status_code=202)
async def start_run(
    context: Context,
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Runner,
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
    batch: Annotated[GraphRunner, Depends(get_batch_runner)],
    rejudge_all: bool = False,
) -> Started:
    """Starts a prioritization run on the console's model; follow it at `GET /runs/{run_id}/trace`."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="a prioritize run is already running")
    if analysis.busy:
        raise HTTPException(status_code=409, detail="an analysis is running: prioritize once it is done")
    if reset.busy:
        raise HTTPException(status_code=409, detail="a reset is running: prioritize once it is done")
    if batch.busy:  # a story batch drafts on the model from the plan this run would change
        raise HTTPException(status_code=409, detail="a story batch is drafting: prioritize once it is done")

    async def run(on_started: Callable[[int], None]) -> object:
        return await run_prioritization(context, rejudge_all=rejudge_all, trace=hub, on_started=on_started)

    return Started(run_id=await runner.launch(run))


@router.post("/prioritize/explain/{request_id}")
async def explain_request(request_id: int, context: Context, lens: Lens = None) -> RationaleView:
    """« Expliquer »: one rationale for a planned feature, written on its judgment (one model call)."""
    source = next((s for s in await context.evidence.sources() if s.request_id == request_id), None)
    if source is None:
        raise HTTPException(status_code=404, detail=f"request {request_id} does not exist")
    if source.kind == "bug":
        raise HTTPException(status_code=422, detail="a bug is triaged by severity, never ranked")
    try:
        plan = await ranking.current_plan(context, lens)
        judgment = await explain_on_demand(context, plan, request_id, lens=lens)
    except LookupError as e:  # not judged yet: no plan position to explain
        raise HTTPException(status_code=409, detail=str(e)) from e
    except ValueError as e:  # an unknown lens, or no need to show the model
        raise _unprocessable(e) from e
    if judgment is None or judgment.rationale is None:
        raise HTTPException(status_code=502, detail="the model's answer failed twice, or it was unreachable")
    stored = (await context.judgments.latest())[request_id]  # read back: its call's provider and model
    view = ranking.rationale_view(stored, stored.facts)  # written against the plan just read: not stale
    assert view is not None  # the rationale was just saved on that row
    return view
