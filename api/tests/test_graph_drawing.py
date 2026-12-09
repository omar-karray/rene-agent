"""A graph as the console draws it (`runtime/drawing.py`): stages open, their end markers replaced by the
edges that leave them, step names unique."""

import pytest
from langchain_core.runnables.graph import Edge, Graph, Node

from app.analysis.graphs import pipeline
from app.runtime.drawing import drawn, flat


def drawing(nodes: list[str], edges: list[tuple[str, str, bool]]) -> Graph:
    return Graph(
        nodes={n: Node(id=n, name=n, data=None, metadata=None) for n in nodes},
        edges=[Edge(s, t, conditional=c) for s, t, c in edges],
    )


def test_a_stage_end_is_replaced_by_the_edges_that_leave_the_stage() -> None:
    graph = drawing(
        ["__start__", "stage:load", "stage:save", "stage:__end__", "next", "__end__"],
        [
            ("__start__", "stage:load", False),
            ("stage:load", "stage:save", False),
            ("stage:save", "stage:load", True),
            ("stage:save", "stage:__end__", True),
            ("stage:__end__", "next", True),
            ("stage:__end__", "__end__", True),
            ("next", "__end__", False),
        ],
    )
    steps, edges = flat(graph)
    assert steps == ["load", "save", "next"]
    assert edges == {
        ("__start__", "load", False),
        ("load", "save", False),
        ("save", "load", True),
        ("save", "next", True),
        ("save", "__end__", True),
        ("next", "__end__", False),
    }


def test_two_stages_sharing_a_step_name_are_refused() -> None:
    graph = drawing(["a:save", "b:save"], [("a:save", "b:save", False)])
    with pytest.raises(ValueError, match="share a step name"):
        flat(graph)


def test_the_analyze_run_draws_its_reading_steps_bare() -> None:
    steps, edges, mermaid = drawn(pipeline.GRAPH)
    reading = ["load_unread_feedback", "read_feedback", "check_readings", "embed_needs", "save_readings"]
    grounding = ["load_ungrounded_needs", "retrieve_sections", "judge_needs", "save_groundings"]
    requests = [
        "load_open_needs",
        "attach_to_requests",
        "group_new_needs",
        "write_requests",
        "match_to_backlog",
        "save_requests",
    ]
    themes = ["load_unthemed_requests", "assign_to_themes", "group_new_themes", "name_themes", "save_themes"]
    assert sorted(steps) == sorted([*reading, *grounding, *requests, *themes])
    assert ("__start__", "load_unread_feedback", False) in edges
    assert ("save_readings", "load_ungrounded_needs", True) in edges  # a stage's exit enters the next one
    assert ("save_groundings", "load_open_needs", True) in edges
    assert ("save_requests", "load_unthemed_requests", True) in edges  # a stopped provider ends the run
    assert "graph TD" in mermaid or "flowchart" in mermaid
