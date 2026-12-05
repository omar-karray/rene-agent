"""Live trace (TT.8 / T4.5): the hub catches up then follows, and a real analyze run is traced, offline.
Since TC.10 a model call's event also carries its call-log number, model, tokens and retry flag."""

import asyncio
import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import uuid4

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from app.core.llm import ATTEMPT, LLMRouter
from app.graphs.analyze import run_analyze
from app.graphs.analyze_store import Processed
from app.graphs.call_numbers import CallNumbers
from app.graphs.calls import CallLog, CallRecord
from app.graphs.trace import TraceHandler, TraceHub, counts, is_retry
from tests.test_analyze_graph import ANDROID, GANTT, QUESTION, TWO_NAMES, MemoryStore, ScriptedModel, context
from tests.test_calls import ENV, RULES, Answer, JsonChatModel, MemorySink, State

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def test_counts_keep_numbers_only() -> None:
    output = {
        "pending": [1, 2, 3],
        "cursor": 25,
        "kinds": {"bug": 2},
        "stopped": None,
        "label": "Gantt",
        "ok": True,
    }
    assert counts(output) == {"pending": 3, "cursor": 25, "kinds": 1}
    assert counts("not a mapping") == {}


async def collect(hub: TraceHub, run_id: int) -> list[dict[str, Any]]:
    return [event async for event in hub.subscribe(run_id)]


async def test_a_late_subscriber_catches_up_then_follows_until_the_last_event() -> None:
    hub = TraceHub()
    hub.open(1)
    await hub.publish(1, {"type": "run"})
    follower = asyncio.create_task(collect(hub, 1))
    await asyncio.sleep(0)
    await hub.publish(1, {"type": "node_start"})
    await hub.publish(1, {"type": "done"}, last=True)
    await hub.publish(1, {"type": "after the end"})  # ignored
    assert [e["type"] for e in await follower] == ["run", "node_start", "done"]
    assert [e["type"] for e in await collect(hub, 1)] == ["run", "node_start", "done"]  # replay after the end


async def test_unknown_runs_yield_nothing_and_old_runs_are_dropped() -> None:
    hub = TraceHub(keep=2)
    for run_id in (1, 2, 3):
        hub.open(run_id)
    assert (hub.is_live(1), hub.is_live(3)) == (False, True)
    assert await collect(hub, 99) == []


async def test_an_analyze_run_is_traced_from_start_to_done_without_any_text() -> None:
    hub, store = TraceHub(), MemoryStore.of(*GANTT, *ANDROID, QUESTION)
    seen: list[int] = []
    report = await run_analyze(
        context(store, ScriptedModel(names=TWO_NAMES)), trace=hub, on_started=seen.append
    )

    events = await collect(hub, report.run_id)
    assert seen == [report.run_id]  # told before the work, for the API to answer at once
    assert {k: v for k, v in events[0].items() if k != "at"} == {
        "type": "run",
        "run_id": report.run_id,
        "graph": "analyze",
        "model": "gemma-test",
    }
    ats = [e["at"] for e in events]
    assert ats == sorted(ats)  # every event stamped by the hub's one clock, runner's events included
    assert events[-1]["type"] == "done" and events[-1]["report"]["themes"] == report.themes
    nodes = [(e["type"], e["node"]) for e in events if e["type"].startswith("node_")]
    assert nodes[:2] == [("node_start", "load_unread_feedback"), ("node_end", "load_unread_feedback")]
    assert ("node_end", "save_themes") in nodes
    loaded = next(e for e in events if e["type"] == "node_end" and e["node"] == "load_unread_feedback")
    assert loaded["counts"]["pending"] == 9  # "read x / 9" in the console
    dumped = json.dumps(events, ensure_ascii=False)
    assert not any(text in dumped for text in (*GANTT, *ANDROID, QUESTION))  # names and numbers only
    assert "Export PDF du Gantt complet" not in dumped  # not even the model's theme names


class BrokenStore(MemoryStore):
    async def save_insights(self, rows: Sequence[Processed], at: datetime) -> None:
        raise RuntimeError("disk full")


async def test_a_crashing_run_is_closed_with_its_error_and_its_trace_ends() -> None:
    hub, store = TraceHub(), BrokenStore.of(*GANTT)
    with pytest.raises(RuntimeError, match="disk full"):
        await run_analyze(context(store, ScriptedModel()), trace=hub)
    run = store.runs[1]
    assert run["stats"]["error"] == "RuntimeError: disk full"
    assert [s["node"] for s in run["stats"]["steps"]][:2] == ["load_unread_feedback", "read_feedback"]
    events = await collect(hub, 1)
    assert (events[-1]["type"], events[-1]["detail"]) == ("error", "RuntimeError: disk full")


# ── TC.10: a model call in the trace, numbered as in the call log ───────────────────────────────────


class NamedJsonModel(JsonChatModel):
    model_name: str = "gemma-test"  # what LangChain reports as `ls_model_name`, as ChatOpenAI does


async def traced_structured_call(answers: list[AIMessage]) -> tuple[list[dict[str, Any]], list[CallRecord]]:
    """One structured call inside a graph node, the call log and the trace sharing the run's numbering."""
    hub, sink, numbers = TraceHub(), MemorySink(), CallNumbers()
    model = cast(BaseChatModel, NamedJsonModel(messages=iter(answers)))
    router = LLMRouter(ENV, models={"local": model})

    async def read(state: State) -> State:
        customer = HumanMessage("<retour_client>Super</retour_client>")
        await router.structured(Answer, [SystemMessage(RULES), customer])
        return {"done": True}

    graph = StateGraph(State)
    graph.add_node("read", read)
    graph.add_edge(START, "read")
    graph.add_edge("read", END)
    hub.open(7)
    handlers = [CallLog(7, sink, numbers=numbers), TraceHandler(7, hub, numbers=numbers)]
    await graph.compile().ainvoke({}, {"callbacks": handlers})
    await hub.publish(7, {"type": "done"}, last=True)
    events = await collect(hub, 7)
    return [e for e in events if e["type"] == "llm_call"], [record for _, record in sink.saved]


async def test_a_call_and_its_retry_carry_the_call_log_seq_the_model_tokens_and_the_retry_flag() -> None:
    usage = {"input_tokens": 40, "output_tokens": 5, "total_tokens": 45}
    answers = [AIMessage("pas du JSON"), AIMessage('{"ok": true}', usage_metadata=usage)]
    calls, logged = await traced_structured_call(answers)

    first = {
        "type": "llm_call",
        "seq": 1,
        "node": "read",
        "model": "gemma-test",
        "ok": True,
        "retry": False,
        "input_tokens": None,  # the refused answer reported no usage
        "output_tokens": None,
    }
    retry = first | {"seq": 2, "retry": True, "input_tokens": 40, "output_tokens": 5}
    assert [{k: v for k, v in c.items() if k not in ("at", "seconds")} for c in calls] == [first, retry]
    assert [c["seq"] for c in calls] == [r.seq for r in logged]  # a log line opens the call it names
    dumped = json.dumps(calls, ensure_ascii=False)
    assert not any(text in dumped for text in ("Super", "pas du JSON", RULES))  # no text, ever


async def test_a_failed_call_is_traced_without_tokens() -> None:
    hub = TraceHub(clock=lambda: 0.0)
    handler = TraceHandler(5, hub, clock=iter([0.0, 3.25]).__next__)
    call = uuid4()
    hub.open(5)
    meta = {"langgraph_node": "read_feedback", "ls_model_name": "gemma-test", ATTEMPT: 1}
    await handler.on_chat_model_start(None, [[HumanMessage("bonjour")]], run_id=call, metadata=meta)
    await handler.on_llm_error(TimeoutError("read timed out"), run_id=call)
    await hub.publish(5, {"type": "done"}, last=True)

    event = (await collect(hub, 5))[0]
    assert event == {
        "at": 0.0,
        "type": "llm_call",
        "seq": 1,
        "node": "read_feedback",
        "model": "gemma-test",
        "seconds": 3.25,
        "ok": False,
        "retry": False,
        "input_tokens": None,
        "output_tokens": None,
    }


def test_call_numbers_are_given_once_per_call_whoever_asks_first() -> None:
    numbers, first, second = CallNumbers(), uuid4(), uuid4()
    assert (numbers.of(first), numbers.of(second), numbers.of(first)) == (1, 2, 1)


def test_only_a_second_attempt_is_a_retry() -> None:
    attempts: list[dict[str, Any]] = [{ATTEMPT: 2}, {ATTEMPT: 1}, {}, {ATTEMPT: "2"}]
    assert [is_retry(meta) for meta in attempts] == [True, False, False, False]
