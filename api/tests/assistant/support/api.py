"""Helpers other test files import, first written for `tests/assistant/test_routes.py`."""

import json
from collections.abc import Iterator
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.activity.log import get_activity_log
from app.assistant.dependencies import get_assistant_context, get_thread_store
from app.assistant.graph.state import AssistantContext
from app.assistant.hub import AssistantHub, get_assistant_hub
from app.assistant.memory.budget import ContextBudget
from app.core.llm import LLMRouter
from app.main import app
from app.platform.llm import get_llm_router
from tests.activity.support.fakes import FakeActivityLog
from tests.assistant.support.chat import ENV, Chat
from tests.support.fakes import MemoryThreads


def connect(
    chat: Chat,
    router: LLMRouter | None = None,
    threads: MemoryThreads | None = None,
    budget: ContextBudget | None = None,
    activity: FakeActivityLog | None = None,
) -> Iterator[TestClient]:
    """A client on fakes; `activity` is the feed a thread's read takes René's « after » lines from (empty)."""
    hub = AssistantHub()
    feed = activity if activity is not None else FakeActivityLog()
    llm = router or LLMRouter(ENV, models={"local": chat.model})
    store = threads if threads is not None else MemoryThreads(chat.runs.runs)

    def context() -> AssistantContext:
        base = chat.context()
        return AssistantContext(
            router=llm,
            tools=base.tools,
            checkpointer=base.checkpointer,
            runs=base.runs,
            demo_now=base.demo_now,
            clock=base.clock,
            budget=budget or ContextBudget(),
            toolset=base.toolset,
            guided=base.guided,
        )

    app.dependency_overrides[get_assistant_context] = context
    app.dependency_overrides[get_assistant_hub] = lambda: hub
    app.dependency_overrides[get_llm_router] = lambda: llm
    app.dependency_overrides[get_thread_store] = lambda: store
    app.dependency_overrides[get_activity_log] = lambda: feed
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def events(response: httpx.Response) -> list[dict[str, Any]]:
    out = []
    for block in response.text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines() if not line.startswith(":"))
        if fields:
            data = json.loads(fields["data"])
            assert fields["event"] == data["type"] and int(fields["id"]) == data["seq"]
            out.append(data)
    return out


def follow(client: TestClient, thread: str, **params: Any) -> list[dict[str, Any]]:
    with client.stream("GET", f"/assistant/threads/{thread}/events", params=params) as response:
        assert response.status_code == 200
        response.read()
        return events(response)


def thread_of(client: TestClient) -> str:
    created = client.post("/assistant/threads")
    assert created.status_code == 201
    thread: str = created.json()["thread_id"]
    assert thread.startswith("chat-")
    return thread
