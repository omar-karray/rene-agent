"""The console's live graph (TC.12) draws each pipeline graph from a hand layout,
`web/app/console/runs/graph-layouts.json`: these tests fail when a layout and its graph drift apart.

The console has no test runner of its own, so the guard sits here, where the graphs are: the JSON the console
imports is read as is (one source, no generated copy) and compared with each compiled graph as LangGraph
describes it, its stages open (`runtime/drawing.py`: the `analyze` run's reading stage is drawn as its own
steps, the names the live trace gives): the same steps, the same edges with the same conditional flag
(LangGraph's `__start__` edges are not drawn), and the model steps marked as such (the nodes that send a
prompt, `prompt_usage.USAGES`). The knowledge index is not a LangGraph graph: its steps are
`console_knowledge.NODES`, run in a line."""

import json
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from langgraph.graph.state import CompiledStateGraph

from app.analysis.graphs import pipeline
from app.console import knowledge as console_knowledge
from app.console.prompt_usage import USAGES
from app.ingest import graph as ingest
from app.prioritization.graphs import prioritize
from app.runtime.drawing import drawn

LAYOUTS_FILE = Path(__file__).resolve().parents[2] / "web/app/console/runs/graph-layouts.json"
LAYOUTS: dict[str, Any] = json.loads(LAYOUTS_FILE.read_text())
START, END = "__start__", "__end__"

GRAPHS: dict[str, CompiledStateGraph[Any, Any, Any, Any]] = {
    "analyze": pipeline.GRAPH,
    "prioritize": prioritize.GRAPH,
    "ingest": ingest.GRAPH,
}
NAMES = [*GRAPHS, "knowledge"]

Edge = tuple[str, str, bool]


def graph_steps(name: str) -> tuple[list[str], set[Edge]]:
    """The steps and edges of a pipeline graph, as the layout must draw them."""
    if name == "knowledge":
        steps = list(console_knowledge.NODES)
        return steps, {(a, b, False) for a, b in pairwise(steps)} | {(steps[-1], END, False)}
    steps, edges, _ = drawn(GRAPHS[name])
    return steps, {e for e in edges if e[0] != START}


def layout_edges(layout: dict[str, Any]) -> set[Edge]:
    return {(e["from"], e["to"], e.get("conditional", False)) for e in layout["edges"]}


def test_every_pipeline_graph_has_a_layout_and_only_those() -> None:
    assert set(LAYOUTS) == set(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_every_step_has_one_position_and_every_position_a_step(name: str) -> None:
    ids = [n["id"] for n in LAYOUTS[name]["nodes"]]
    steps, _ = graph_steps(name)
    assert len(ids) == len(set(ids)), "a step is placed twice"
    missing, unknown = sorted(set(steps) - set(ids)), sorted(set(ids) - set(steps))
    assert {"missing": missing, "unknown": unknown} == {"missing": [], "unknown": []}


@pytest.mark.parametrize("name", NAMES)
def test_the_layout_draws_the_graphs_edges(name: str) -> None:
    _, edges = graph_steps(name)
    drawn = layout_edges(LAYOUTS[name])
    missing, unknown = sorted(edges - drawn), sorted(drawn - edges)
    assert {"missing": missing, "unknown": unknown} == {"missing": [], "unknown": []}


@pytest.mark.parametrize("name", NAMES)
def test_the_model_steps_are_the_ones_that_send_a_prompt(name: str) -> None:
    marked = {n["id"] for n in LAYOUTS[name]["nodes"] if n.get("model", False)}
    sending = {node for u in USAGES if u.graph == name for node in u.nodes}
    assert marked == sending


@pytest.mark.parametrize("name", NAMES)
def test_positions_and_exit_rings_fit_in_the_drawing(name: str) -> None:
    layout = LAYOUTS[name]
    points = [(n["x"], n["y"]) for n in layout["nodes"]]
    for edge in layout["edges"]:
        points += [tuple(p) for p in [*edge.get("via", []), *([edge["end"]] if "end" in edge else [])]]
    width, height = layout["width"], layout["height"]
    assert [p for p in points if not (0 <= p[0] <= width and 0 <= p[1] <= height)] == []
    # An exit needs its ring; an edge between two steps has none.
    assert [e for e in layout["edges"] if (e["to"] == END) != ("end" in e)] == []
