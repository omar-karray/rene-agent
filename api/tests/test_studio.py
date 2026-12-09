"""Studio entry points (TC.5): the real graphs behind dev-server factories, the live context bound by code."""

import asyncio
import typing
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, TypedDict

import pytest
from langchain_core.callbacks import BaseCallbackHandler
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.store.memory import InMemoryStore
from langgraph_sdk.runtime import ServerRuntime, _ExecutionRuntime, _ReadRuntime

from app import studio
from app.analysis.graphs import pipeline as analysis
from app.ingest import graph as ingest


@dataclass(frozen=True)
class Deps:
    """Stands for IngestContext / AnalyzeContext: an object Studio could never send as JSON."""

    name: str


class State(TypedDict, total=False):
    seen: list[str]
    loops: int


def looping_graph(turns: int) -> studio.Graph:
    """A graph that reads its context in a node and loops `turns` times (two steps per turn)."""

    async def read(state: State, runtime: Runtime[Deps]) -> State:
        return {"seen": [*state.get("seen", []), runtime.context.name], "loops": state.get("loops", 0) + 1}

    async def think(state: State) -> State:
        return {}

    graph = StateGraph(State, context_schema=Deps)
    graph.add_node("read", read)
    graph.add_node("think", think)
    graph.add_edge(START, "read")
    graph.add_edge("read", "think")
    graph.add_conditional_edges("think", lambda s: "read" if s["loops"] < turns else END, ["read", END])
    return graph.compile()


READ: ServerRuntime[Any] = _ReadRuntime(access_context="assistants.read", user=None, store=InMemoryStore())
RUN: ServerRuntime[Any] = _ExecutionRuntime(
    access_context="threads.create_run", user=None, store=InMemoryStore()
)


# ── binding ─────────────────────────────────────────────────────────────────────────────────────────


def test_a_bound_graph_runs_with_the_live_context_whatever_the_caller_sends() -> None:
    bound = studio.bind(looping_graph(1), Deps("live"), min_recursion=25)
    for sent in (None, {}, {"name": "from studio"}):
        assert asyncio.run(bound.ainvoke({}, context=sent))["seen"] == ["live"]


def test_the_servers_copy_keeps_the_binding() -> None:
    # the dev server always yields `graph.copy(update={"checkpointer": ..., "store": ...})`
    copied = studio.bind(looping_graph(1), Deps("live"), min_recursion=25).copy(
        update={"store": InMemoryStore()}
    )
    assert isinstance(copied, studio.LiveGraph)
    assert asyncio.run(copied.ainvoke({}))["seen"] == ["live"]


def test_the_recursion_limit_is_raised_to_the_graphs_need() -> None:
    graph = looping_graph(20)  # 40 steps: more than LangGraph's default of 25
    with pytest.raises(GraphRecursionError):
        asyncio.run(studio.bind(graph, Deps("live"), min_recursion=25).ainvoke({}, {"recursion_limit": 25}))
    out = asyncio.run(
        studio.bind(graph, Deps("live"), min_recursion=100).ainvoke({}, {"recursion_limit": 25})
    )
    assert out["loops"] == 20


def test_events_streaming_goes_through_the_binding_too() -> None:
    bound = studio.bind(looping_graph(1), Deps("live"), min_recursion=25)

    async def collect() -> list[str]:
        return [e["event"] async for e in bound.astream_events({}, version="v2")]

    assert "on_chain_end" in asyncio.run(collect())


def test_the_recorder_sees_every_node_of_a_bound_run() -> None:
    recorder = studio.StepRecorder()
    asyncio.run(
        studio.bind(looping_graph(2), Deps("live"), min_recursion=25, handlers=[recorder]).ainvoke({})
    )
    assert [(s.node, s.runs) for s in recorder.steps()] == [("read", 2), ("think", 2)]


# ── factories ───────────────────────────────────────────────────────────────────────────────────────


class FakeRuns:
    def __init__(self, *handlers: BaseCallbackHandler) -> None:
        self.handlers = handlers
        self.opened = 0
        self.finished: list[dict[str, Any]] = []

    @asynccontextmanager
    async def open(self) -> AsyncIterator[studio.LiveRun]:
        self.opened += 1

        async def finish(stats: dict[str, Any]) -> None:
            self.finished.append(stats)

        yield studio.LiveRun(context=Deps("live"), run_id=7, finish=finish, handlers=self.handlers)


def test_the_factory_is_a_runtime_factory_for_the_dev_server() -> None:
    # the server picks the argument by its annotation: ServerRuntime, bare or parameterized
    hints = typing.get_type_hints(studio.ingest)
    assert typing.get_origin(hints["runtime"]) is ServerRuntime


def test_introspection_opens_nothing_and_shows_the_same_graph_without_a_context_schema() -> None:
    runs = FakeRuns()
    graph = looping_graph(1)

    async def introspect() -> studio.Graph:
        async with studio.factory(graph, runs.open)(READ) as view:
            return view

    view = asyncio.run(introspect())
    assert runs.opened == 0
    assert not isinstance(view, studio.LiveGraph)
    assert view.get_context_jsonschema() is None
    assert set(view.get_graph().nodes) == set(graph.get_graph().nodes)


def test_a_run_is_opened_bound_recorded_and_finished() -> None:
    runs = FakeRuns()

    async def execute() -> dict[str, Any]:
        async with studio.factory(looping_graph(2), runs.open)(RUN) as graph:
            out: dict[str, Any] = await graph.ainvoke({})
            return out

    assert asyncio.run(execute())["seen"] == ["live", "live"]
    assert runs.opened == 1
    [stats] = runs.finished
    assert (stats["source"], stats["failed"]) == ("studio", False)
    assert [s["node"] for s in stats["steps"]] == ["read", "think"]


class NodeNames(BaseCallbackHandler):
    """Stands for the call log (TC.4): a handler the run brings, next to the step recorder."""

    def __init__(self) -> None:
        self.nodes: list[str] = []

    def on_chain_start(self, serialized: Any, inputs: Any, **kwargs: Any) -> None:
        node = (kwargs.get("metadata") or {}).get("langgraph_node")
        if node is not None and kwargs.get("name") == node:
            self.nodes.append(node)


def test_the_runs_own_handlers_see_the_run_too() -> None:
    seen = NodeNames()

    async def execute() -> None:
        async with studio.factory(looping_graph(1), FakeRuns(seen).open)(RUN) as graph:
            await graph.ainvoke({})

    asyncio.run(execute())
    assert seen.nodes == ["read", "think"]


def test_a_failed_run_still_finishes_its_row_and_raises() -> None:
    runs = FakeRuns()

    async def execute() -> None:
        async with studio.factory(looping_graph(1), runs.open)(RUN):
            raise RuntimeError("the run broke")

    with pytest.raises(RuntimeError, match="the run broke"):
        asyncio.run(execute())
    assert runs.finished[0]["failed"] is True


@pytest.mark.parametrize(
    ("factory", "graph"),
    [(studio.ingest, ingest.GRAPH), (studio.analyze, analysis.GRAPH)],
    ids=["ingest", "analyze"],
)
def test_the_real_graphs_are_registered_offline(factory: studio.Factory, graph: studio.Graph) -> None:
    async def introspect() -> studio.Graph:
        async with factory(READ) as view:
            return view

    view = asyncio.run(introspect())  # introspection only: no client, database or model is touched
    assert view.get_graph().nodes.keys() == graph.get_graph().nodes.keys()
    assert view.get_context_jsonschema() is None
