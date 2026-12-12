"""Analysis endpoints (T4.5, with TT.8's live trace): start the `analyze` run, follow it as it happens.

The run is analysis v2 (ADR-057, `app/analysis/graphs/pipeline.py`): the reading stage, the grounding, then
the requests and themes stages (ADR-059, ADR-069); v1 was deleted in TC.39. When a run ends having created or
changed requests, code starts the v2 prioritization after it
(`prioritization.graphs.runner.start_after_analysis`, TV.1 W3): the plan never reads stale requests.

- `POST /analysis/run` starts a run in the background and answers at once (202) with its id: a full run is
  minutes of model calls, longer than any HTTP request should wait. One analysis at a time per process
  (409 otherwise): the local model takes one request at a time anyway, and two runs would cluster the same
  residual twice. Refused too (409) while a prioritize run goes on: both use the one local model, and an
  analysis changes the requests being judged (the same rule as `/prioritize/run`, the other way round); and
  while the console's reset (TC.9) clears what an analysis writes.
- `GET /analysis/run` names the last analysis run and whether it still runs (`RunStatus`), like
  `GET /prioritize/run`: Insights shows its run panel for a run it did not start.
- `GET /runs/{id}/trace` streams the run's events (server-sent events), from the first: a tab opened late
  catches up, then follows live, until `done` or `error`. Only runs started by this API process are live;
  a run from `make analysis` has its `run` row and its call log, not a live trace (404 here). It serves every
  graph run started through `graph_runs` (ingest, analyze, prioritize).

The provider is the router's active one (the Réglages switch, `platform.llm.get_llm_router`). The trace holds
names and numbers only (`runtime/trace.py`).
"""

import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.activity.roles import AdminOnly
from app.analysis.context import AnalysisContext, live_context
from app.analysis.graphs import pipeline
from app.analysis.graphs.runner import AnalysisReport, run_analysis
from app.core.settings import Settings, get_settings
from app.platform.llm import Router
from app.prioritization.graphs.runner import start_after_analysis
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

log = logging.getLogger(__name__)
router = APIRouter(tags=["analysis"])

# What follows an analysis: its run id and stats in, the chained prioritization's run id (or None) out.
AfterAnalysis = Callable[[int, dict[str, object]], Awaitable[int | None]]


def get_after_analysis() -> AfterAnalysis:
    """The v2 prioritization after an analysis that changed requests (the tests override this)."""
    return start_after_analysis


def get_context_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[..., AnalysisContext]:
    """The live dependencies (the tests override this with fakes)."""
    return lambda llm: live_context(settings, llm, log_call=lambda line: None)


Hub = Annotated[TraceHub, Depends(get_trace_hub)]


AnalysisStarter = Callable[[], Awaitable[int]]


class AnalysisRefused(Exception):
    """Why an analysis cannot start now: another analysis, a prioritization, a reset or a story batch runs."""


def get_analysis_starter(
    llm: Router,
    hub: Hub,
    runner: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
    batch: Annotated[GraphRunner, Depends(get_batch_runner)],
    make_context: Annotated[Callable[..., AnalysisContext], Depends(get_context_factory)],
    after: Annotated[AfterAnalysis, Depends(get_after_analysis)],
) -> AnalysisStarter:
    """The one way to start `analyze` in the background: this route and Flux's test feedback (« Lancer
    l'analyse », `seedgen/sample.py`) both use it, so the same runner, refusals, trace and chained
    prioritization. The starter returns the run id once the run row exists, or raises `AnalysisRefused`."""

    async def start() -> int:
        if runner.busy:
            raise AnalysisRefused("an analysis is already running")
        if prioritize.busy:
            raise AnalysisRefused("a prioritize run is running: analyze once it is done")
        if reset.busy:
            raise AnalysisRefused("a reset is running: analyze once it is done")
        if batch.busy:  # a story batch drafts on the model from requests this run would rewrite
            raise AnalysisRefused("a story batch is drafting: analyze once it is done")
        context = make_context(llm)

        async def run(on_started: Callable[[int], None]) -> AnalysisReport:
            report = await run_analysis(context, pipeline.GRAPH, trace=hub, on_started=on_started)
            try:  # the analysis stands whatever happens next: its run is closed and its trace has ended
                chained = await after(report.run_id, report.model_dump(mode="json"))
            except Exception:
                log.exception("analysis run %s: the prioritization after it did not start", report.run_id)
            else:
                if chained is not None:
                    log.info(
                        "analysis run %s changed requests: prioritization run %s", report.run_id, chained
                    )
            return report

        return await runner.launch(run)

    return start


@router.post("/analysis/run", status_code=202, dependencies=[AdminOnly])  # a console action (ADR-107)
async def analysis_run(start: Annotated[AnalysisStarter, Depends(get_analysis_starter)]) -> Started:
    """Starts `analyze` on the active provider; follow it at `GET /runs/{run_id}/trace`. A run that changed
    requests starts a prioritization when it ends (its own run, followed the same way)."""
    try:
        return Started(run_id=await start())
    except AnalysisRefused as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.get("/analysis/run")
async def analysis_status(runner: Annotated[GraphRunner, Depends(get_analysis_runner)]) -> RunStatus:
    """The last analysis this API process started and whether it still runs: a screen opened mid-run
    (Insights, after an injection or a run from the console) follows it again at `/runs/{run_id}/trace`."""
    return runner.status()


def _event(data: dict[str, Any]) -> str:
    return f"event: {data['type']}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/runs/{run_id}/trace")
async def run_trace(run_id: int, hub: Hub) -> StreamingResponse:
    """Server-sent events: `run`, `node_start`, `node_end`, `llm_call`…, then `done` or `error`."""
    if not hub.is_live(run_id):
        raise HTTPException(
            status_code=404, detail="no live trace for this run (finished long ago, or not run by the API)"
        )

    async def events() -> AsyncIterator[str]:
        async for event in hub.subscribe(run_id):
            yield _event(event)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
