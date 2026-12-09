"""Graph runs started by the API: the one background-run pattern every run route shares.

`POST /ingest/run`, `/analysis/run` and `/prioritize/run` all start their graph through a `GraphRunner`, and
so does the console's `POST /console/seed/run` (not a graph, but a run recorded and followed the same way):
they answer 202 with the run id at once (`Started`), refuse a second run of the same graph with 409, and
publish the run's live trace to the one `TraceHub`, read at `GET /runs/{id}/trace` (`analysis.routes`). A run
takes from seconds (ingest) to minutes of model calls (analyze, prioritize): longer than any HTTP request
should wait.

The runners are one per graph and per API process (`lru_cache`). They live here rather than in their route
modules because the routes check each other's: prioritize refuses to start while an analysis runs, and
analysis while a prioritize run goes on (one local model; an analysis changes the requests being judged);
ingest and seed refuse to start while the other runs (ingest would read half-seeded channels); the console's
reset (TC.9) starts only when no runner is busy, and analysis and prioritize refuse to start while it runs.
A runner's `run_id` and `busy` answer `GET /prioritize/run` (`RunStatus`), so a screen reloaded mid-run
follows its run again.

Nothing here imports a graph: each route hands `launch` the call that runs its graph.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable, Iterable
from functools import lru_cache
from typing import Any

from pydantic import BaseModel

from app.runtime.trace import TraceHub

log = logging.getLogger(__name__)

OnStarted = Callable[[int], None]


class Started(BaseModel):
    run_id: int


class RunStatus(BaseModel):
    """A runner's last run: enough for a screen opened or reloaded mid-run to follow it again."""

    run_id: int | None  # the last run this API process started; None: none since it started
    running: bool


class GraphRunner:
    """At most one run of a graph at a time, in the background of this API process.

    The task is kept so it is not garbage-collected mid-run. `run_id` is the last run it started: with `busy`,
    it lets a screen reloaded mid-run find the run again and follow its trace (`GET /prioritize/run`).
    """

    def __init__(self, graph: str) -> None:
        self.graph = graph  # for the log
        self.task: asyncio.Task[Any] | None = None
        self.run_id: int | None = None

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def status(self) -> RunStatus:
        return RunStatus(run_id=self.run_id, running=self.busy)

    async def launch(self, run: Callable[[OnStarted], Awaitable[object]]) -> int:
        """Start `run(on_started)` in the background; return the run id as soon as `on_started` gives it (the
        `run` row exists), long before the run ends."""
        started: asyncio.Future[int] = asyncio.get_running_loop().create_future()

        def on_started(run_id: int) -> None:
            self.run_id = run_id
            started.set_result(run_id)

        async def background() -> None:
            try:
                await run(on_started)
            except Exception as e:  # already recorded in the run row and the trace; nothing awaits the task
                log.exception("%s run failed", self.graph)
                if not started.done():  # failed before the run row existed
                    started.set_exception(e)

        self.task = asyncio.create_task(background())
        return await started


@lru_cache
def get_trace_hub() -> TraceHub:
    return TraceHub()


@lru_cache
def get_ingest_runner() -> GraphRunner:
    return GraphRunner("ingest")


@lru_cache
def get_analysis_runner() -> GraphRunner:
    return GraphRunner("analyze")


@lru_cache
def get_prioritize_runner() -> GraphRunner:
    return GraphRunner("prioritize")


@lru_cache
def get_seed_runner() -> GraphRunner:
    return GraphRunner("seed")


@lru_cache
def get_reset_runner() -> GraphRunner:
    """The console's « Reset analysis » (TC.9): it clears what analysis and prioritize write, so neither
    starts while it runs, and it starts only when nothing else runs (`console.reset`)."""
    return GraphRunner("reset")


@lru_cache
def get_knowledge_runner() -> GraphRunner:
    """The knowledge index's rebuild (ADR-052), from the console or at API start-up: it starts only when
    nothing else runs (`console.knowledge`); it writes only its own table, so nothing else waits for it."""
    return GraphRunner("knowledge")


@lru_cache
def get_batch_runner() -> GraphRunner:
    """A batch of story drafts (`POST /stories/batch`, TV.1 S3): minutes of model calls on the requests a
    reset would clear, so the reset waits for it."""
    return GraphRunner("draft_stories")


def busy_graph(runners: Iterable[GraphRunner]) -> str | None:
    """The graph of the first runner with a run going on, or None when all are idle."""
    return next((r.graph for r in runners if r.busy), None)


def pipeline_runners() -> tuple[GraphRunner, ...]:
    """Every runner of this process, in the console's pipeline order: what a run that waits for all checks."""
    return (
        get_seed_runner(),
        get_ingest_runner(),
        get_knowledge_runner(),
        get_reset_runner(),
        get_analysis_runner(),
        get_prioritize_runner(),
        get_batch_runner(),
    )
