"""Checkpointer (T1.4), offline: the factory's configuration, and interrupt → resume on the probe graph.

The same probe graph runs against the real Postgres saver in `make db-check`; here it runs on LangGraph's
in-memory saver, so the pause/resume logic is tested without a database (hard rule 7).
"""

from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from psycopg.rows import dict_row

from app.db import checkpointer
from app.db.check import build_probe_graph

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def test_pool_is_built_closed_with_the_connection_settings_the_saver_needs() -> None:
    pool = checkpointer.connection_pool("postgresql+psycopg://user:pw@db.invalid:5432/copilot")
    assert pool.closed  # nothing connects until the caller opens it
    assert pool.conninfo == "postgresql://user:pw@db.invalid:5432/copilot"  # psycopg wants no driver tag
    assert pool.kwargs == {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
    assert (pool.min_size, pool.max_size) == (1, checkpointer.POOL_MAX_SIZE)


class FakePool:
    """Records the pool's lifecycle; the saver only stores it until a graph runs."""

    def __init__(self) -> None:
        self.events: list[str] = []

    async def __aenter__(self) -> "FakePool":
        self.events.append("open")
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.events.append("close")


async def test_factory_yields_a_saver_on_an_open_pool_and_closes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    pool = FakePool()
    monkeypatch.setattr(checkpointer, "connection_pool", lambda url: pool)
    async with checkpointer.open_checkpointer("postgresql+psycopg://db.invalid/copilot") as saver:
        assert pool.events == ["open"]
        assert saver.conn is pool
    assert pool.events == ["open", "close"]


async def test_probe_graph_pauses_at_interrupt_and_resumes_with_the_decision() -> None:
    graph = build_probe_graph(InMemorySaver())
    config: Any = {"configurable": {"thread_id": "t-1"}}

    first = await graph.ainvoke({"draft": "US-1"}, config)
    assert first["__interrupt__"][0].value == {"draft": "US-1"}
    paused = await graph.aget_state(config)
    assert paused.next == ("review",)

    final = await graph.ainvoke(Command(resume="approved"), config)
    assert final == {"draft": "US-1", "decision": "approved"}
    assert (await graph.aget_state(config)).next == ()


async def test_threads_are_independent() -> None:
    graph = build_probe_graph(InMemorySaver())
    a: Any = {"configurable": {"thread_id": "a"}}
    b: Any = {"configurable": {"thread_id": "b"}}
    await graph.ainvoke({"draft": "US-a"}, a)
    await graph.ainvoke({"draft": "US-b"}, b)
    assert (await graph.ainvoke(Command(resume="rejected"), b))["decision"] == "rejected"
    assert (await graph.aget_state(a)).next == ("review",)
