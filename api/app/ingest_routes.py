"""Ingest endpoint (T3.2): pull the four feedback channels into the database, on demand.

`POST /ingest/run` starts the `ingest` graph in the background and answers at once (202) with its run id,
like `/analysis/run` and `/prioritize/run` (`graph_runs.GraphRunner`): a run takes a few seconds and no
model call, but the console follows all three runs the same way, step by step, at `GET /runs/{id}/trace`.
One ingest at a time (409 otherwise): two runs would fetch and dedupe the same new items concurrently. Refused
too (409) while the console loads the seed (`POST /console/seed/run`): the channels are half filled.

The per-channel report (`IngestReport`) comes in the trace's last event (`done`), the way analyze and
prioritize end theirs: whoever follows the run gets it the moment it ends, with no second request. The `run`
row keeps the same numbers in its stats for later. A source that is down is reported in its channel's
`error` and the run still ends `done`: the other channels are ingested, and the next run picks up what was
missed.

`make ingest` (`python -m app.graphs.ingest`) runs the same graph in its own process, synchronously.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.settings import Settings, get_settings
from app.graph_runs import (
    GraphRunner,
    OnStarted,
    RunStatus,
    Started,
    get_ingest_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.graphs.ingest import IngestContext, ingest_context, run_ingest
from app.graphs.trace import TraceHub
from app.storage_routes import StorageDep

router = APIRouter(tags=["ingest"])

ContextFactory = Callable[[], AbstractAsyncContextManager[IngestContext]]


def get_ingest_context_factory(
    storage: StorageDep, settings: Annotated[Settings, Depends(get_settings)]
) -> ContextFactory:
    """The live dependencies (the tests override this with fakes)."""
    return lambda: ingest_context(settings, storage)


@router.post("/ingest/run", status_code=202)
async def ingest_run(
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Annotated[GraphRunner, Depends(get_ingest_runner)],
    seed: Annotated[GraphRunner, Depends(get_seed_runner)],
    open_context: Annotated[ContextFactory, Depends(get_ingest_context_factory)],
) -> Started:
    """Starts `ingest`; follow it at `GET /runs/{run_id}/trace`, whose `done` event holds the report per
    channel. Idempotent: a re-run adds 0."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="an ingest is already running")
    if seed.busy:
        raise HTTPException(status_code=409, detail="the seed is loading: ingest once it is done")

    async def run(on_started: OnStarted) -> object:
        async with open_context() as context:  # the clients are opened in the run's task, closed at its end
            return await run_ingest(context, trace=hub, on_started=on_started)

    return Started(run_id=await runner.launch(run))


@router.get("/ingest/run")
async def ingest_status(runner: Annotated[GraphRunner, Depends(get_ingest_runner)]) -> RunStatus:
    """The last ingest this API process started and whether it still runs (like `GET /prioritize/run`)."""
    return runner.status()
