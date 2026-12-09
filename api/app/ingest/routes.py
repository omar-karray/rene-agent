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

The console's dataset generator starts an ingest by itself once it has loaded a batch into the channels
(TC.13, `seedgen/routes.py`): it goes through the same starter (`get_ingest_starter`), so the same runner, the
same refusals and the same live trace, and cannot drift from this route.

`make ingest` (`python -m app.ingest.graph`) runs the same graph in its own process, synchronously.
"""

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.activity.roles import AdminOnly
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.ingest.graph import IngestContext, ingest_context, run_ingest
from app.ingest.store import SqlFeedbackLookup
from app.platform.storage import StorageDep
from app.runtime.graph_runs import (
    GraphRunner,
    OnStarted,
    RunStatus,
    Started,
    get_ingest_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub

router = APIRouter(tags=["ingest"])

ContextFactory = Callable[[], AbstractAsyncContextManager[IngestContext]]


def get_ingest_context_factory(
    storage: StorageDep, settings: Annotated[Settings, Depends(get_settings)]
) -> ContextFactory:
    """The live dependencies (the tests override this with fakes)."""
    return lambda: ingest_context(settings, storage)


IngestStarter = Callable[[], Awaitable[int]]


class IngestRefused(Exception):
    """Why an ingest cannot start now: another ingest, or the seed, is writing the channels."""


def get_ingest_starter(
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Annotated[GraphRunner, Depends(get_ingest_runner)],
    seed: Annotated[GraphRunner, Depends(get_seed_runner)],
    open_context: Annotated[ContextFactory, Depends(get_ingest_context_factory)],
) -> IngestStarter:
    """The one way to start `ingest` in the background: this route and the generator's load both use it.

    The starter returns the run id as soon as the run row exists, or raises `IngestRefused`.
    """

    async def start() -> int:
        if runner.busy:
            raise IngestRefused("an ingest is already running")
        if seed.busy:
            raise IngestRefused("the seed is loading: ingest once it is done")

        async def run(on_started: OnStarted) -> object:
            async with open_context() as context:  # clients opened in the run's task, closed at its end
                return await run_ingest(context, trace=hub, on_started=on_started)

        return await runner.launch(run)

    return start


def get_feedback_lookup() -> SqlFeedbackLookup:
    """A stored feedback by its channel's own id (Flux's sample; the tests override this with a fake)."""
    return SqlFeedbackLookup(get_sessionmaker())


@router.post("/ingest/run", status_code=202, dependencies=[AdminOnly])  # a console action (ADR-107)
async def ingest_run(start: Annotated[IngestStarter, Depends(get_ingest_starter)]) -> Started:
    """Starts `ingest`; follow it at `GET /runs/{run_id}/trace`, whose `done` event holds the report per
    channel. Idempotent: a re-run adds 0."""
    try:
        return Started(run_id=await start())
    except IngestRefused as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.get("/ingest/run")
async def ingest_status(runner: Annotated[GraphRunner, Depends(get_ingest_runner)]) -> RunStatus:
    """The last ingest this API process started and whether it still runs (like `GET /prioritize/run`)."""
    return runner.status()
