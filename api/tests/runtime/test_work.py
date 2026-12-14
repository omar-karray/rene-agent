"""The run work log's writer (R7, ADR-126, `app/runtime/work.py`), offline: rows batched per tick, objects
left open closed `unfinished`, a draft mapped to its id, the model call that served each object, a sink that
fails never failing the run."""

import asyncio
from typing import Any

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.runnables import RunnableConfig, RunnableLambda

from app.runtime.call_numbers import CallNumbers
from app.runtime.calls import CallLog, CallRecord
from app.runtime.work import NULL_WORK, UNFINISHED, WorkWriter, row_values, watching, work_of
from tests.support.work import MemoryWorkSink

pytestmark = pytest.mark.anyio


async def test_rows_told_within_a_tick_are_one_insert() -> None:
    sink = MemoryWorkSink()
    async with WorkWriter(7, "analyze", sink, tick=0.05) as work:
        for feedback_id in range(1, 101):
            work.start("read_feedback", "feedback", feedback_id)
            work.end("read_feedback", "feedback", feedback_id, {"needs": 1, "bugs": 0})
        await asyncio.sleep(0.15)  # one tick passes: the 200 rows go in one insert
        assert [len(b) for b in sink.batches] == [200]
        work.start("judge_needs", "need", 5, {"feedback_id": 1})
    assert [len(b) for b in sink.batches] == [200, 2]  # the close writes the rest at once
    assert sink.told("judge_needs") == [
        ("judge_needs", "need", 5, "start", {"feedback_id": 1}),
        ("judge_needs", "need", 5, "fail", UNFINISHED),  # still open when the run ended
    ]
    first = sink.rows[0]
    assert (first.run_id, first.graph, first.call_seq) == (7, "analyze", None)


async def test_nothing_told_is_nothing_written() -> None:
    sink = MemoryWorkSink()
    async with WorkWriter(1, "analyze", sink, tick=0.01):
        await asyncio.sleep(0.03)
    assert sink.batches == []


async def test_a_draft_is_told_by_its_key_then_mapped_to_its_id_at_its_save() -> None:
    sink = MemoryWorkSink()
    async with WorkWriter(3, "analyze", sink) as work:
        work.start("write_requests", "request", "feature-581", {"needs": [581, 590]})
        work.end("write_requests", "request", "feature-581", {"title": "Notifications par SMS"})
        work.map_draft("save_requests", "request", "feature-581", 42)
    assert sink.told() == [
        ("write_requests", "request", (None, "feature-581"), "start", {"needs": [581, 590]}),
        ("write_requests", "request", (None, "feature-581"), "end", {"title": "Notifications par SMS"}),
        ("save_requests", "request", (42, "feature-581"), "end", {"draft": "feature-581"}),
    ]


async def test_a_step_begun_on_a_draft_ends_on_its_id_and_leaves_nothing_open() -> None:
    """A new story: `draft` begins on its request's key and ends once its row exists."""
    sink = MemoryWorkSink()
    async with WorkWriter(3, "stories", sink) as work:
        work.start("draft", "story", "request-12", {"request_id": 12})
        work.map_draft("draft", "story", "request-12", 88, {"request_id": 12})
    assert [r.phase for r in sink.rows] == ["start", "end"]  # no `unfinished` row for the draft


async def test_a_long_draft_key_keeps_its_distinct_end() -> None:
    sink = MemoryWorkSink()
    async with WorkWriter(3, "analyze", sink) as work:
        work.start("write_requests", "request", "feature-1234567890123456789012345678/2")
    assert sink.rows[0].draft == "e-1234567890123456789012345678/2"  # its last 32 characters


async def test_the_call_that_served_an_object_is_on_its_end_the_retry_when_there_was_one() -> None:
    sink, numbers = MemoryWorkSink(), CallNumbers()
    model = FakeListChatModel(responses=["a", "b", "c"])
    async with WorkWriter(9, "analyze", sink, numbers=numbers) as work:
        config: RunnableConfig = {"callbacks": [work.handler]}

        async def step(_: Any) -> None:
            work.start("read_feedback", "feedback", 1)
            await model.ainvoke("lis", config)  # call 1
            await model.ainvoke("relis", config)  # call 2: the retry
            work.end("read_feedback", "feedback", 1)
            await model.ainvoke("hors objet", config)  # call 3: no object open
            work.start("check_readings", "feedback", 1)
            work.end("check_readings", "feedback", 1)

        await RunnableLambda(step).ainvoke(None, config)
    assert [(r.step, r.phase, r.call_seq) for r in sink.rows] == [
        ("read_feedback", "start", None),
        ("read_feedback", "end", 2),
        ("check_readings", "start", None),
        ("check_readings", "end", None),  # code's step: no call served it
    ]


async def test_one_call_serves_every_object_open_and_the_seq_is_the_call_logs() -> None:
    """`judge_needs`: one call per feedback judges all its needs; the call log numbers it the same."""
    sink, numbers, logged = MemoryWorkSink(), CallNumbers(), []

    class Calls:
        async def save(self, run_id: int, call: CallRecord) -> None:
            logged.append(call.seq)

    model = FakeListChatModel(responses=["x", "y"])
    async with WorkWriter(9, "analyze", sink, numbers=numbers) as work:
        config: RunnableConfig = {"callbacks": [CallLog(9, Calls(), numbers=numbers), work.handler]}
        await model.ainvoke("avant", config)
        for need_id in (11, 12):
            work.start("judge_needs", "need", need_id)
        await model.ainvoke("juge", config)
        for need_id in (11, 12):
            work.end("judge_needs", "need", need_id)
    assert [r.call_seq for r in sink.rows if r.phase == "end"] == [2, 2] and logged == [1, 2]


async def test_a_sink_that_fails_never_fails_the_run() -> None:
    sink = MemoryWorkSink(down=True)
    async with WorkWriter(1, "analyze", sink, tick=0.01) as work:
        work.start("read_feedback", "feedback", 1)
        await asyncio.sleep(0.03)
        work.end("read_feedback", "feedback", 1)
    assert sink.batches == []  # lost, logged: the run went on


async def test_watching_tells_a_valid_answer_and_an_answer_invalid_twice() -> None:
    sink = MemoryWorkSink()
    async with WorkWriter(1, "prioritize", sink) as work:
        watch = watching(work, "assess_impact", "request", lambda a: {"impact": a}, target=int)
        watch.began("4")
        watch.ended("4", "high")
        watch.began("5")
        watch.ended("5", None)
    assert sink.told() == [
        ("assess_impact", "request", 4, "start", {}),
        ("assess_impact", "request", 4, "end", {"impact": "high"}),
        ("assess_impact", "request", 5, "start", {}),
        ("assess_impact", "request", 5, "fail", {"reason": "invalid_twice"}),
    ]


async def test_a_context_without_a_sink_keeps_no_log() -> None:
    async with work_of(1, "analyze", None, CallNumbers()) as (work, handlers):
        work.start("read_feedback", "feedback", 1)  # does nothing, raises nothing
    assert work is NULL_WORK and handlers == []


def test_a_row_is_the_inserts_parameters_without_id_nor_time() -> None:
    from app.runtime.work import WorkRow

    row = WorkRow(1, "analyze", "read_feedback", "feedback", 3, None, "end", {"needs": 2}, 4)
    assert row_values(row) == {
        "run_id": 1,
        "graph": "analyze",
        "step": "read_feedback",
        "kind": "feedback",
        "object_id": 3,
        "draft": None,
        "phase": "end",
        "outcome": {"needs": 2},
        "call_seq": 4,
    }
