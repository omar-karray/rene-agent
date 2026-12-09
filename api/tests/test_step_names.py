"""One vocabulary for the steps (TC.11, ARCHITECTURE §4): every step of the pipeline graphs and of
the knowledge index is named verb + object in the product's words, and one name holds everywhere.

These tests pin what code can check cheaply: a node is named after its function, no step is a lone
generic verb, and a pipeline prompt file is named after the node that sends it. Stories and assistant
keep their names: their state lives in LangGraph checkpoints, and a rename would strand a paused story
or a saved chat."""

from typing import Any

import pytest
from langgraph.graph import StateGraph

from app.analysis.graphs import ground_needs, group_themes, plan_requests, read_feedback
from app.console import knowledge as console_knowledge
from app.console.prompt_usage import USAGES
from app.ingest import graph as ingest
from app.prioritization.graphs import prioritize

# Names the steps carried before TC.11, or would carry if named by a bare verb: each says what, never on what.
LONE_VERBS = {
    "extract",
    "embed",
    "score",
    "read",
    "write",
    "explain",
    "moscow",
    "cluster",
    "upsert",
    "normalize",
    "dedupe",
}

# The analysis by its four stages (v2), in the place of v1's one graph (deleted in TC.39).
PIPELINE: dict[str, StateGraph[Any, Any, Any, Any]] = {
    "read_feedback": read_feedback.build_graph(),
    "ground_needs": ground_needs.build_graph(),
    "plan_requests": plan_requests.build_graph(),
    "group_themes": group_themes.build_graph(),
    "prioritize": prioritize.build_graph(),
    "ingest": ingest.build_graph(),
}


def function_name(graph: StateGraph[Any, Any, Any, Any], node: str) -> str:
    """The name of the Python function a node runs (LangGraph wraps it; an async node keeps it as `afunc`)."""
    runnable = graph.nodes[node].runnable
    function = getattr(runnable, "afunc", None) or getattr(runnable, "func", None)
    return str(getattr(function, "__name__", ""))


@pytest.mark.parametrize("name", PIPELINE)
def test_each_node_is_named_after_the_function_it_runs(name: str) -> None:
    graph = PIPELINE[name]
    assert {node: function_name(graph, node) for node in graph.nodes} == {node: node for node in graph.nodes}


@pytest.mark.parametrize(
    "steps",
    [*(tuple(graph.nodes) for graph in PIPELINE.values()), console_knowledge.NODES],
    ids=[*PIPELINE, "knowledge"],
)
def test_every_step_is_a_verb_and_its_object(steps: tuple[str, ...]) -> None:
    assert [s for s in steps if s in LONE_VERBS or "_" not in s] == []


def test_a_pipeline_prompt_is_named_after_the_node_that_sends_it() -> None:
    pipeline = [u for u in USAGES if u.graph in ("analyze", "prioritize")]
    assert pipeline and [(u.prompt, u.nodes) for u in pipeline] == [(u.prompt, (u.prompt,)) for u in pipeline]
