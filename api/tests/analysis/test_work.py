"""What the analysis stages tell the run's work log (R7, ADR-126), offline: per object, as each step begins
on it and finishes it, on a scripted model; a reading invalid twice is a `fail`, a grounding code decided
after an invalid answer a `fallback`, a request or theme a draft until its save maps it to its id."""

from dataclasses import replace
from typing import Any

import pytest

from app.analysis.graphs import group_themes, pipeline, plan_requests
from app.analysis.graphs.runner import run_analysis
from app.runtime.work import UNFINISHED
from tests.analysis.reading.test_graph import PDF_BUG, QUESTION, SMS_AND_FILTERS, sensible
from tests.analysis.requests import test_graph as requests_test
from tests.analysis.support.fakes import (
    MemoryReadingStore,
    MemoryRequestStore,
    MemoryThemeStore,
    ReadingModel,
    analysis_context,
    as_read,
    shown_needs,
    verdicts,
)
from tests.analysis.support.themes import Namer, feedback_vectors
from tests.analysis.support.themes import context as themes_context
from tests.analysis.themes.test_graph import world as themes_world
from tests.support.work import MemoryWorkSink

pytestmark = pytest.mark.anyio


def graph_nodes(*graphs: Any) -> set[str]:
    """Every node's own name, a stage's steps included (drawn `read_new_feedback:read_feedback`)."""
    return {node.split(":")[-1] for graph in graphs for node in graph.get_graph(xray=True).nodes}


def judge_pdf_badly(user_message: str) -> dict[str, Any]:
    """The bug's verdict is never valid (it judges no need); the others stand as read."""
    if any("PDF" in n.statement for n in shown_needs(user_message)):
        return {"verdicts": []}
    return verdicts(as_read)(user_message)


def question_invalid(text: str) -> dict[str, Any]:
    """The question's reading is never valid (no nature, no need): it stays unread."""
    if text == QUESTION:
        return {"language": "fr", "needs": []}
    return sensible(text)


async def test_an_analysis_of_three_feedbacks_tells_each_one_and_each_need() -> None:
    sink = MemoryWorkSink()
    store = MemoryReadingStore.of(SMS_AND_FILTERS, PDF_BUG, QUESTION)
    context = analysis_context(store, ReadingModel(question_invalid, judge=judge_pdf_badly))
    report = await run_analysis(replace(context, works=sink), pipeline.GRAPH)

    assert (report.extracted, report.extract_failed, report.ground_failed) == (2, 1, 1)
    assert sink.told("read_feedback", "check_readings", "judge_needs") == [
        ("read_feedback", "feedback", 1, "start", {}),
        ("read_feedback", "feedback", 1, "end", {"needs": 2, "bugs": 0}),
        ("read_feedback", "feedback", 2, "start", {}),
        ("read_feedback", "feedback", 2, "end", {"needs": 1, "bugs": 1}),
        ("read_feedback", "feedback", 3, "start", {}),
        ("read_feedback", "feedback", 3, "fail", {"reason": "invalid_twice"}),
        ("check_readings", "feedback", 1, "start", {}),
        ("check_readings", "feedback", 1, "end", {"quotes_dropped": 0}),
        ("check_readings", "feedback", 2, "start", {}),
        ("check_readings", "feedback", 2, "end", {"quotes_dropped": 0}),
        ("judge_needs", "need", 1000, "start", {"feedback_id": 1}),  # both needs of #1: one call
        ("judge_needs", "need", 1001, "start", {"feedback_id": 1}),
        (
            "judge_needs",
            "need",
            1000,
            "end",
            {"resolution": "new", "cited": 0, "fallback": False, "feedback_id": 1},
        ),
        (
            "judge_needs",
            "need",
            1001,
            "end",
            {"resolution": "new", "cited": 0, "fallback": False, "feedback_id": 1},
        ),
        ("judge_needs", "need", 2000, "start", {"feedback_id": 2}),
        (
            "judge_needs",
            "need",
            2000,
            "end",
            {"resolution": "defect", "cited": 0, "fallback": True, "feedback_id": 2},
        ),
    ]
    assert {r.run_id for r in sink.rows} == {1} and {r.graph for r in sink.rows} == {"analyze"}
    # The scripted model is no chat model (no `on_chat_model_start`): no call to name here. Which call served
    # an object is `tests/runtime/test_work.py`'s, on LangChain's fake chat model.
    assert {r.call_seq for r in sink.rows} == {None}
    assert {r.step for r in sink.rows} <= graph_nodes(pipeline.GRAPH)


async def test_each_feedback_waits_in_the_queue_with_its_place_until_its_reading_begins() -> None:
    sink = MemoryWorkSink()
    store = MemoryReadingStore.of(SMS_AND_FILTERS, PDF_BUG, QUESTION)
    await run_analysis(
        replace(analysis_context(store, ReadingModel(question_invalid)), works=sink), pipeline.GRAPH
    )

    queue = sink.told("load_unread_feedback")
    assert queue[:3] == [
        ("load_unread_feedback", "feedback", 1, "start", {"position": 1, "of": 3}),
        ("load_unread_feedback", "feedback", 2, "start", {"position": 2, "of": 3}),
        ("load_unread_feedback", "feedback", 3, "start", {"position": 3, "of": 3}),
    ]
    assert queue[3:] == [("load_unread_feedback", "feedback", f, "end", {}) for f in (1, 2, 3)]
    # Out of the queue the moment its reading begins: the next row of that feedback is the read's start.
    told = sink.told("load_unread_feedback", "read_feedback")
    for f in (1, 2, 3):
        ended = told.index(("load_unread_feedback", "feedback", f, "end", {}))
        assert told[ended + 1] == ("read_feedback", "feedback", f, "start", {})
    # Ended, never left open: the run's end closes nothing as `unfinished`.
    assert not [r for r in sink.rows if r.outcome == UNFINISHED]


async def test_each_reading_saved_is_told_with_its_needs() -> None:
    sink = MemoryWorkSink()
    store = MemoryReadingStore.of(SMS_AND_FILTERS, PDF_BUG, QUESTION)
    await run_analysis(
        replace(analysis_context(store, ReadingModel(question_invalid)), works=sink), pipeline.GRAPH
    )

    assert sink.told("save_readings") == [
        ("save_readings", "feedback", 1, "start", {}),
        ("save_readings", "feedback", 1, "end", {"needs": 2}),
        ("save_readings", "feedback", 2, "start", {}),
        ("save_readings", "feedback", 2, "end", {"needs": 1}),
    ]  # the question, invalid twice, was not saved: no row
    assert {r.step for r in sink.rows} <= graph_nodes(pipeline.GRAPH)


async def test_a_stop_leaves_no_object_at_work() -> None:
    """The provider goes away on the second feedback: it is closed `unfinished` when the run ends."""
    from app.core.llm import LLMUnavailable

    def reader(text: str) -> dict[str, Any] | Exception:
        return LLMUnavailable("connection refused") if text == PDF_BUG else sensible(text)

    sink = MemoryWorkSink()
    store = MemoryReadingStore.of(SMS_AND_FILTERS, PDF_BUG, QUESTION)
    report = await run_analysis(
        replace(analysis_context(store, ReadingModel(reader)), works=sink), pipeline.GRAPH
    )

    assert report.stopped
    assert sink.told("read_feedback")[-2:] == [
        ("read_feedback", "feedback", 2, "start", {}),
        ("read_feedback", "feedback", 2, "fail", UNFINISHED),
    ]


async def test_requests_are_drafts_while_written_and_matched_then_ids_from_their_save() -> None:
    sink = MemoryWorkSink()
    store = MemoryRequestStore(needs=requests_test.digest_and_more(), unrequestable={8})
    context = replace(requests_test.context(store, requests_test.Answers()), works=sink)
    report = await run_analysis(context, plan_requests.GRAPH)

    assert report.requests == [1, 2, 3, 4]
    written = sink.told("write_requests")
    sms = [row for row in written if row[2] == (None, "feature-1")]
    assert sms == [
        (
            "write_requests",
            "request",
            (None, "feature-1"),
            "start",
            {"needs": [1, 3, 7], "feedback_ids": [843, 844, 848], "feedback": 3, "accounts": 3},
        ),
        (
            "write_requests",
            "request",
            (None, "feature-1"),
            "end",
            {"title": "Notifications par SMS", "kind": "feature"},
        ),
    ]
    gantt = next(r for r in store.rows if r.title == "Exporter le Gantt complet en PDF")
    assert (
        "match_to_backlog",
        "request",
        (None, "feature-5"),
        "end",
        {"backlog_key": "CAD-7"},
    ) in sink.told()
    # Nothing near is said, not left out: the card writes « rien de proche ».
    assert ("match_to_backlog", "request", (None, "bug-6"), "end", {"backlog_key": None}) in sink.told()
    saves = sink.told("save_requests")
    assert ("save_requests", "request", (gantt.id, "feature-5"), "end", {"draft": "feature-5"}) in saves
    assert len(saves) == 4 and all(row[3] == "end" for row in saves)
    assert {r.step for r in sink.rows} <= graph_nodes(plan_requests.GRAPH)


async def test_a_request_that_grows_is_attaching_from_code_finding_its_needs_to_their_save() -> None:
    from tests.analysis.requests.test_graph import need

    store = MemoryRequestStore(needs=requests_test.digest_and_more()[:5])
    await run_analysis(requests_test.context(store, requests_test.Answers()), plan_requests.GRAPH)
    sms = next(r for r in store.rows if r.title == "Notifications par SMS")
    store.needs.append(need(9, 900, 5, "Des SMS pour les rappels d'échéance"))
    sink = MemoryWorkSink()
    await run_analysis(
        replace(requests_test.context(store, requests_test.Answers()), works=sink), plan_requests.GRAPH
    )

    assert sink.told("attach_to_requests", "save_requests") == [
        ("attach_to_requests", "request", sms.id, "start", {"attached": 1}),
        ("attach_to_requests", "request", sms.id, "end", {"attached": 1}),
        ("save_requests", "request", sms.id, "end", {"attached": 1}),
    ]
    assert {r.step for r in sink.rows} <= graph_nodes(plan_requests.GRAPH)


async def test_themes_are_drafts_while_grouped_and_named_then_ids_from_their_save() -> None:
    sink, requests = MemoryWorkSink(), themes_world()
    themes = MemoryThemeStore(requests, feedback_vectors(requests))
    namer = Namer()

    def names(schema: Any, messages: Any) -> dict[str, Any] | Exception:
        if "jours fériés" in str(messages[1].content):
            return {"label": "x"}  # invalid twice: not saved, formed again next run
        return namer(schema, messages)

    context = replace(themes_context(requests, names, themes=themes), works=sink)  # type: ignore[arg-type]
    report = await run_analysis(context, group_themes.GRAPH)

    assert report.themes == [1] and report.name_failed == 1
    assert sink.told("group_new_themes", "name_themes", "save_themes") == [
        ("group_new_themes", "theme", (None, "theme-1"), "start", {"request_ids": [1, 2]}),
        ("group_new_themes", "theme", (None, "theme-1"), "end", {"requests": 2}),
        ("group_new_themes", "theme", (None, "theme-3"), "start", {"request_ids": [3, 4]}),
        ("group_new_themes", "theme", (None, "theme-3"), "end", {"requests": 2}),
        ("name_themes", "theme", (None, "theme-1"), "start", {"request_ids": [1, 2]}),
        (
            "name_themes",
            "theme",
            (None, "theme-1"),
            "end",
            {"title": "Thème Dessiner à main levée sur le tableau blanc"},
        ),
        ("name_themes", "theme", (None, "theme-3"), "start", {"request_ids": [3, 4]}),
        ("name_themes", "theme", (None, "theme-3"), "fail", {"reason": "invalid_twice"}),
        ("save_themes", "theme", (1, "theme-1"), "end", {"requests": 2, "draft": "theme-1"}),
    ]


async def test_a_request_that_joins_a_saved_theme_tells_that_theme() -> None:
    sink, requests = MemoryWorkSink(), themes_world()
    themes = MemoryThemeStore(requests, feedback_vectors(requests))
    await run_analysis(themes_context(requests, Namer(), themes=themes), group_themes.GRAPH)
    from tests.analysis.support.themes import at, need
    from tests.analysis.themes.test_graph import stored

    requests.rows.append(stored(6, 3, "Insérer des formes sur le tableau blanc"))
    requests.needs.append(need(7, 15, 3, 6))
    themes.feedback_vectors[15] = at(3)
    context = replace(themes_context(requests, Namer(), themes=themes), works=sink)
    await run_analysis(context, group_themes.GRAPH)
    assert sink.told() == [
        ("assign_to_themes", "theme", 1, "start", {"requests": 1}),
        ("assign_to_themes", "theme", 1, "end", {"requests": 1}),
        ("save_themes", "theme", 1, "end", {"attached": 1}),
    ]
