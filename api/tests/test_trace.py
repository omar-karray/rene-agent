"""Live trace (TT.8 / T4.5): the hub catches up then follows, and a real analyze run is traced, offline."""

import asyncio
import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any

import pytest

from app.graphs.analyze import run_analyze
from app.graphs.analyze_store import Processed
from app.graphs.trace import TraceHub, counts
from tests.test_analyze_graph import ANDROID, GANTT, QUESTION, TWO_NAMES, MemoryStore, ScriptedModel, context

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
    assert nodes[:2] == [("node_start", "load_unprocessed"), ("node_end", "load_unprocessed")]
    assert ("node_end", "save_themes") in nodes
    loaded = next(e for e in events if e["type"] == "node_end" and e["node"] == "load_unprocessed")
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
    assert [s["node"] for s in run["stats"]["steps"]][:2] == ["load_unprocessed", "extract"]
    events = await collect(hub, 1)
    assert (events[-1]["type"], events[-1]["detail"]) == ("error", "RuntimeError: disk full")
