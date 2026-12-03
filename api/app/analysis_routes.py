"""Analysis endpoints (T4.5, with TT.8's live trace): start the `analyze` graph, follow a run as it happens.

- `POST /analysis/run` starts a run in the background and answers at once (202) with its id: a full run is
  minutes of model calls, longer than any HTTP request should wait. One analysis at a time per process
  (409 otherwise): the local model takes one request at a time anyway, and two runs would cluster the same
  residual twice.
- `GET /runs/{id}/trace` streams the run's events (server-sent events), from the first: a tab opened late
  catches up, then follows live, until `done` or `error`. Only runs started by this API process are live;
  a run from `make analyze` has its `run` row and its call log, not a live trace (404 here).

The provider is the router's active one (the Réglages switch, `llm_routes.get_llm_router`). The trace holds
names and numbers only (`graphs/trace.py`).
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.settings import Settings, get_settings
from app.graphs.analyze import AnalyzeContext, analyze_context, run_analyze
from app.graphs.trace import TraceHub
from app.llm_routes import Router

log = logging.getLogger(__name__)
router = APIRouter(tags=["analysis"])


@lru_cache
def get_trace_hub() -> TraceHub:
    return TraceHub()


class AnalysisRunner:
    """At most one analysis at a time; the task is kept so it is not garbage-collected mid-run."""

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    async def start(self, context: AnalyzeContext, hub: TraceHub) -> int:
        """Start a run and return its id once its `run` row exists."""
        started: asyncio.Future[int] = asyncio.get_running_loop().create_future()

        async def run() -> None:
            try:
                await run_analyze(context, trace=hub, on_started=started.set_result)
            except Exception as e:  # already recorded in the run row and the trace; nothing awaits the task
                log.exception("analyze run failed")
                if not started.done():  # failed before the run row existed
                    started.set_exception(e)

        self.task = asyncio.create_task(run())
        return await started


@lru_cache
def get_runner() -> AnalysisRunner:
    return AnalysisRunner()


def get_context_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[..., AnalyzeContext]:
    """The live dependencies (the tests override this with fakes)."""
    return lambda llm: analyze_context(settings, llm, log_call=lambda line: None)


Hub = Annotated[TraceHub, Depends(get_trace_hub)]


class Started(BaseModel):
    run_id: int


@router.post("/analysis/run", status_code=202)
async def analysis_run(
    llm: Router,
    hub: Hub,
    runner: Annotated[AnalysisRunner, Depends(get_runner)],
    make_context: Annotated[Callable[..., AnalyzeContext], Depends(get_context_factory)],
) -> Started:
    """Starts `analyze` on the active provider; follow it at `GET /runs/{run_id}/trace`."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="an analysis is already running")
    return Started(run_id=await runner.start(make_context(llm), hub))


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
