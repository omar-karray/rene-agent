"""A graph as the console draws it: its steps and edges, a stage's own steps shown in place of the stage.

The `analyze` run's nodes are compiled graphs (ADR-057): LangGraph draws them closed (`get_graph()`: one box
per stage) or open (`get_graph(xray=True)`: `stage:step` ids, with a `stage:__end__` marker the stage's exits
go through). The live trace names steps bare (`read_feedback`, from LangGraph's `langgraph_node`), so the
drawing is the open graph with the prefixes dropped and each stage's end marker replaced by the edges that
leave the stage: `save_readings → plan_requests` rather than `read_new_feedback:__end__ → plan_requests`. A
graph without stages draws as LangGraph draws it. Step names must then be unique across stages, or the trace
could not say which one ran: refused here.
"""

from typing import Any

from langchain_core.runnables.graph import Graph
from langgraph.graph.state import CompiledStateGraph

START, END = "__start__", "__end__"
Edge = tuple[str, str, bool]  # source, target, conditional (decided at run time by a routing function)


def _bare(node: str) -> str:
    return node.rsplit(":", 1)[-1]


def _is_stage_end(node: str) -> bool:
    return ":" in node and _bare(node) == END


def flat(drawable: Graph) -> tuple[list[str], set[Edge]]:
    """The steps (markers excluded) and edges of an open drawing, stages flattened (see the module's note)."""
    leaving: dict[str, list[tuple[str, bool]]] = {}
    for e in drawable.edges:
        leaving.setdefault(e.source, []).append((e.target, e.conditional))

    def targets(node: str, conditional: bool, seen: frozenset[str] = frozenset()) -> set[tuple[str, bool]]:
        if not _is_stage_end(node):
            return {(_bare(node), conditional)}
        if node in seen:
            return set()
        found: set[tuple[str, bool]] = set()
        for target, onward in leaving.get(node, []):
            found |= targets(target, conditional or onward, seen | {node})
        return found

    edges = {
        (_bare(e.source), target, conditional)
        for e in drawable.edges
        if not _is_stage_end(e.source)
        for target, conditional in targets(e.target, e.conditional)
    }
    steps = [_bare(n) for n in drawable.nodes if _bare(n) not in (START, END)]
    if len(set(steps)) != len(steps):
        raise ValueError(f"two stages share a step name: {sorted(s for s in steps if steps.count(s) > 1)}")
    return steps, edges


def drawn(graph: CompiledStateGraph[Any, Any, Any, Any]) -> tuple[list[str], set[Edge], str]:
    """Steps, edges and the Mermaid text of a compiled graph, its stages open."""
    drawable = graph.get_graph(xray=True)
    steps, edges = flat(drawable)
    return steps, edges, drawable.draw_mermaid()
