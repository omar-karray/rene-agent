"""LangGraph Studio entry points (TC.5): the same compiled graphs, with the live context made by code.

`make studio` runs LangGraph's local dev server (`langgraph dev`, config `api/langgraph.json`) inside the
copilot-api container; LangGraph Studio, opened in Chrome at
`https://smith.langchain.com/studio/?baseUrl=http://localhost`, talks to it through Traefik (bound to
127.0.0.1; bare `localhost` is the host Studio accepts by default). Tracing to LangSmith and CLI
analytics are off for that process.

The problem this module solves: our graphs take their dependencies (HTTP clients, the LLM router, the
stores) through LangGraph's `context_schema`, as Python objects; Studio can only send JSON. So each graph
is registered as a **factory** (the dev server's documented hook, an async context manager receiving a
`ServerRuntime`):
- for introspection (Studio drawing the graph, reading schemas or state), it yields a copy of the compiled
  graph without a context schema: same nodes and edges, nothing opened, and no JSON schema generated from
  dataclasses whose fields are clients;
- for a run (`runtime.execution_runtime` set), it opens the live context exactly as `make ingest` /
  `make analysis` do, records a `run` row (`stats.source = "studio"`, with the per-node steps of TC.3), and
  yields the compiled graph bound to that context; the context is closed and the row finished when the run
  ends, failed or not.

Binding is done by `LiveGraph`, a subclass of the compiled graph built from the graph's own attributes
(as `Pregel.copy` does) that overrides `astream` only: every way the server runs a graph (`ainvoke`,
`astream_events` v2/v3) goes through it. It passes the live context whatever Studio sends (the context is
infrastructure, not a run option), raises `recursion_limit` to the graph's need (the analysis loops per
chunk: `RECURSION_LIMIT`), and adds the run's handlers to its callbacks: the step recorder (TC.3) and,
for analyze, the call log (TC.4), so a Studio run's model calls show in the console like any other.
The graph code itself is not forked: `ingest.GRAPH` and the analysis's `pipeline.GRAPH` (v2, since the v1
graph was deleted in TC.39) are reused as they are.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field, replace
from functools import cache
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langchain_core.runnables.config import merge_configs
from langgraph.graph.state import CompiledStateGraph
from langgraph_sdk.runtime import ServerRuntime

from app.analysis.context import live_context as analysis_context
from app.analysis.graphs import pipeline as analysis_graph
from app.analysis.graphs.runner import RECURSION_LIMIT as ANALYSIS_RECURSION_LIMIT
from app.console.assignments import live_router
from app.core.llm import LLMRouter
from app.core.settings import get_settings
from app.core.storage import Storage
from app.ingest import graph as ingest_graph
from app.runtime.calls import CallLog
from app.runtime.recorder import StepRecorder

logger = logging.getLogger(__name__)

Graph = CompiledStateGraph[Any, Any, Any, Any]
DEFAULT_RECURSION_LIMIT = 25  # LangGraph's own default, what a Studio run sends unless changed
SOURCE = "studio"


class LiveGraph(CompiledStateGraph[Any, Any, Any, Any]):
    """A compiled graph that runs with a context made by code, not the one the caller sends."""

    def __init__(
        self,
        *,
        live_context: Any,
        min_recursion: int = DEFAULT_RECURSION_LIMIT,
        handlers: Sequence[BaseCallbackHandler] = (),
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        # kept in __dict__, so the server's `graph.copy(update=...)` carries them over
        self.live_context = live_context
        self.min_recursion = min_recursion
        self.handlers = list(handlers)

    def astream(
        self, input: Any, config: RunnableConfig | None = None, *, context: Any = None, **kwargs: Any
    ) -> AsyncIterator[Any]:
        if context:
            logger.info("studio: the context sent with the run is ignored, the live one is used")
        run_config = merge_configs(config, {"callbacks": self.handlers}) if self.handlers else (config or {})
        limit = max(run_config.get("recursion_limit") or DEFAULT_RECURSION_LIMIT, self.min_recursion)
        return super().astream(
            input, {**run_config, "recursion_limit": limit}, context=self.live_context, **kwargs
        )


def _attributes(graph: Graph) -> dict[str, Any]:
    """What `Pregel.copy` passes to the constructor: the compiled graph's own attributes."""
    return {k: v for k, v in graph.__dict__.items() if k != "__orig_class__"}


def view(graph: Graph) -> Graph:
    """The graph for introspection: same nodes and edges, no context schema (its fields are clients)."""
    return graph.copy(update={"context_schema": None})


def bind(
    graph: Graph, context: Any, *, min_recursion: int, handlers: Sequence[BaseCallbackHandler] = ()
) -> LiveGraph:
    """The graph for one run, bound to its live context, with the run's callback handlers."""
    attributes = _attributes(graph) | {"context_schema": None}
    return LiveGraph(live_context=context, min_recursion=min_recursion, handlers=handlers, **attributes)


# ── factories ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class LiveRun:
    """What a run needs from its graph: the live context, how to close its `run` row, its own handlers."""

    context: Any
    run_id: int
    finish: Callable[[dict[str, Any]], Awaitable[None]]
    handlers: Sequence[BaseCallbackHandler] = field(default=())


OpenRun = Callable[[], AbstractAsyncContextManager[LiveRun]]
Factory = Callable[[ServerRuntime[Any]], AbstractAsyncContextManager[Graph]]


def factory(graph: Graph, open_run: OpenRun, *, min_recursion: int = DEFAULT_RECURSION_LIMIT) -> Factory:
    """A dev-server graph factory: a plain view for introspection, a recorded live run for execution."""

    @asynccontextmanager
    async def make(runtime: ServerRuntime[Any]) -> AsyncIterator[Graph]:
        if runtime.execution_runtime is None:
            yield view(graph)
            return
        recorder = StepRecorder()
        async with open_run() as run:
            failed = True
            try:
                handlers = [recorder, *run.handlers]
                yield bind(graph, run.context, min_recursion=min_recursion, handlers=handlers)
                failed = False
            finally:
                steps = [step.model_dump() for step in recorder.steps()]
                await run.finish({"source": SOURCE, "failed": failed, "steps": steps})

    return make


@asynccontextmanager
async def _ingest_run() -> AsyncIterator[LiveRun]:
    settings = get_settings()
    async with ingest_graph.ingest_context(settings, Storage.from_settings(settings)) as context:
        run_id = await context.store.start_run("ingest")

        async def finish(stats: dict[str, Any]) -> None:
            await context.store.finish_run(run_id, stats)

        yield LiveRun(context=context, run_id=run_id, finish=finish)


@cache
def _router() -> LLMRouter:
    """One router per dev-server process, like the API's (the console's choice per graph reaches it: it is in
    the database)."""
    return live_router()


@asynccontextmanager
async def _analyze_run() -> AsyncIterator[LiveRun]:
    router = await _router().for_graph("analyze")  # the console's choice, pinned for this run (ADR-062)
    context = analysis_context(get_settings(), router, logger.info)
    run_id = await context.runs.start_run(router.provider, router.model_name)

    async def finish(stats: dict[str, Any]) -> None:
        await context.runs.finish_run(run_id, stats)

    calls = [CallLog(run_id, context.calls)] if context.calls is not None else []
    yield LiveRun(context=replace(context, run_id=run_id), run_id=run_id, finish=finish, handlers=calls)


# Registered in langgraph.json: "ingest": "./app/studio.py:ingest", "analyze": "./app/studio.py:analyze".
ingest = factory(ingest_graph.GRAPH, _ingest_run)
analyze = factory(analysis_graph.GRAPH, _analyze_run, min_recursion=ANALYSIS_RECURSION_LIMIT)
