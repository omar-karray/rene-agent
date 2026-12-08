"""`/assistant/threads` (T8.1): turns in the background, their events replayed and live, stop, offline.

One `TestClient` context per test: the request and the background turn share its event loop.
"""

import asyncio
import contextlib
import json
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.assistant_routes import AssistantHub, get_assistant_context, get_assistant_hub, get_thread_store
from app.core.llm import LLMRouter
from app.graphs.assistant import AssistantContext
from app.graphs.assistant_budget import ContextBudget
from app.graphs.assistant_toolsets import CLASSIC, SIX_TOOLS
from app.llm_routes import get_llm_router
from app.main import app
from tests.fakes import MemoryThreads, answer_json, tool_call, with_usage
from tests.test_assistant_graph import ENV, STOP, Blocking, Chat


def connect(
    chat: Chat,
    router: LLMRouter | None = None,
    threads: MemoryThreads | None = None,
    budget: ContextBudget | None = None,
) -> Iterator[TestClient]:
    hub = AssistantHub()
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
        )

    app.dependency_overrides[get_assistant_context] = context
    app.dependency_overrides[get_assistant_hub] = lambda: hub
    app.dependency_overrides[get_llm_router] = lambda: llm
    app.dependency_overrides[get_thread_store] = lambda: store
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


@pytest.fixture
def answering() -> Iterator[tuple[TestClient, Chat]]:
    chat = Chat(
        with_usage(tool_call("search_feedback", query="Gantt"), 1200, 20),
        with_usage(STOP, 1500, 2),
        with_usage(answer_json("Deux retours : [FB-101](FB-101), [FB-102](FB-102)."), 1800, 60),
    )
    for client in connect(chat):
        yield client, chat


def test_a_message_answers_at_once_and_its_events_come_in_order(answering: tuple[TestClient, Chat]) -> None:
    client, _ = answering
    thread = thread_of(client)

    started = client.post(
        f"/assistant/threads/{thread}/messages", json={"text": "Quels retours sur le Gantt ?"}
    )
    assert started.status_code == 202
    turn = started.json()["turn_id"]
    got = follow(client, thread)

    kinds = [e["type"] for e in got]
    assert kinds[:2] == ["user", "status"] and kinds[-3:] == ["answer", "usage", "done"]
    assert (
        kinds.index("tool_call") < kinds.index("tool_result") < kinds.index("token") < kinds.index("answer")
    )
    assert [e["seq"] for e in got] == list(range(1, len(got) + 1))
    assert {e["run_id"] for e in got} == {turn}
    assert got[-1]["reason"] == "answered"
    assert got[-3]["text"] == "Deux retours : [FB-101](FB-101), [FB-102](FB-102)."
    assert got[-3]["refs"] == [{"type": "feedback", "id": 101}, {"type": "feedback", "id": 102}]
    usage = {k: v for k, v in got[-2].items() if k not in ("seq", "run_id")}
    assert usage == {
        "type": "usage",
        "input_tokens": 4500,
        "output_tokens": 82,
        "calls": 3,
        "context_tokens": 1800,
        "context_window": None,
    }


def test_a_reattached_stream_resumes_after_the_last_event_seen(answering: tuple[TestClient, Chat]) -> None:
    client, _ = answering
    thread = thread_of(client)
    client.post(f"/assistant/threads/{thread}/messages", json={"text": "Quels retours sur le Gantt ?"})
    whole = follow(client, thread)

    resumed = follow(client, thread, after=5)
    with client.stream(
        "GET", f"/assistant/threads/{thread}/events", headers={"Last-Event-ID": str(len(whole) - 1)}
    ) as response:
        response.read()
        last = events(response)

    assert resumed == whole[5:]  # no token twice
    assert last == whole[-1:]


def test_the_thread_is_read_back_from_its_checkpoint(answering: tuple[TestClient, Chat]) -> None:
    client, _ = answering
    thread = thread_of(client)
    empty = client.get(f"/assistant/threads/{thread}").json()
    assert (empty["entries"], empty["running"], empty["can_chat"]) == ([], False, True)

    client.post(
        f"/assistant/threads/{thread}/messages",
        json={"text": "Quels retours sur le Gantt ?", "context": {"page": "insights"}},
    )
    follow(client, thread)
    body = client.get(f"/assistant/threads/{thread}").json()

    assert [e["kind"] for e in body["entries"]] == ["user", "tool", "answer"]
    assert body["entries"][0]["context"] == {"page": "insights", "selection": None}
    assert body["entries"][2]["usage"]["input_tokens"] == 4500  # a reload shows the last answer's tokens
    assert (body["running"], body["provider"], body["last_seq"]) == (
        False,
        "local",
        len(follow(client, thread)),
    )


def test_unknown_threads_and_bad_messages_are_refused(answering: tuple[TestClient, Chat]) -> None:
    client, _ = answering
    assert client.get("/assistant/threads/chat-nope").status_code == 404
    assert client.post("/assistant/threads/chat-nope/messages", json={"text": "x"}).status_code == 404
    assert client.get("/assistant/threads/chat-nope/events").status_code == 204
    thread = thread_of(client)
    assert client.post(f"/assistant/threads/{thread}/messages", json={"text": ""}).status_code == 422
    bad_page = {"text": "x", "context": {"page": "admin"}}
    assert client.post(f"/assistant/threads/{thread}/messages", json=bad_page).status_code == 422
    assert client.delete(f"/assistant/threads/{thread}/turn").status_code == 409


def test_a_second_stop_is_accepted_and_cancels_nothing_more() -> None:
    async def scenario() -> tuple[bool, bool, int, bool]:
        hub = AssistantHub()
        task = asyncio.create_task(asyncio.Event().wait())
        hub.begin("chat-x", task)
        first, second = hub.stop("chat-x"), hub.stop("chat-x")
        cancels = task.cancelling()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        return first, second, cancels, hub.stop("chat-x")

    assert asyncio.run(scenario()) == (True, True, 1, False)  # once over, there is nothing to stop


def test_replay_cannot_chat() -> None:
    chat = Chat()
    for client in connect(chat, LLMRouter({**ENV, "LLM_PROVIDER": "replay"})):
        thread = thread_of(client)
        refused = client.post(f"/assistant/threads/{thread}/messages", json={"text": "Bonjour"})
        assert refused.status_code == 409 and "replay" in refused.json()["detail"]
        assert client.get(f"/assistant/threads/{thread}").json()["can_chat"] is False
        assert chat.model.seen == []


def test_a_lost_model_ends_the_turn_with_a_retryable_error() -> None:
    chat = Chat(httpx.ConnectError("refused"))
    for client in connect(chat):
        thread = thread_of(client)
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Bonjour"})
        got = follow(client, thread)
        # a reload shows the failure where the stream showed it (ADR-081), with the question to retry
        kept = client.get(f"/assistant/threads/{thread}").json()["entries"]

    error, done = got[-2:]
    assert error["type"] == "error" and error["retryable"] is True and "injoignable" in error["detail"]
    assert error["summary"] == "Le serveur auto-hébergé (Mac mini) ne répond pas pour le moment."
    assert done == {"type": "done", "reason": "failed", "seq": done["seq"], "run_id": 1}
    assert [(e["kind"], e["turn"]) for e in kept] == [("user", 1), ("error", 1)]
    assert (kept[1]["summary"], kept[1]["question"], error["turn"]) == (error["summary"], "Bonjour", 1)


def test_a_running_turn_refuses_a_second_message_and_stops_on_demand() -> None:
    data = Blocking()
    chat = Chat(
        tool_call("search_feedback", "c1", query="Gantt"),
        STOP,
        STOP,  # the next turn calls no tool: reminded once
        answer_json("Reprenons."),
        data=data,
    )
    for client in connect(chat):
        thread = thread_of(client)
        assert (
            client.post(f"/assistant/threads/{thread}/messages", json={"text": "Gantt ?"}).status_code == 202
        )
        deadline = time.monotonic() + 2
        while not data.started.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert data.started.is_set()  # the turn waits in the search tool

        assert client.post(f"/assistant/threads/{thread}/messages", json={"text": "Et ?"}).status_code == 409
        assert client.get(f"/assistant/threads/{thread}").json()["running"] is True
        assert client.delete(f"/assistant/threads/{thread}/turn").status_code == 202
        stopped = follow(client, thread)
        assert stopped[-1]["type"] == "done" and stopped[-1]["reason"] == "stopped"
        assert [e["type"] for e in stopped].count("tool_call") == 1

        again = client.post(f"/assistant/threads/{thread}/messages", json={"text": "On reprend ?"})
        assert again.status_code == 202
        resumed = follow(client, thread)
        assert resumed[0]["seq"] > stopped[-1]["seq"]  # one sequence per thread, across turns
        assert resumed[-1]["reason"] == "answered"
        entries = client.get(f"/assistant/threads/{thread}").json()["entries"]

    assert [(e["kind"], e["turn"]) for e in entries] == [("user", 1), ("user", 2), ("answer", 2)]
    assert chat.runs.runs[1]["stats"]["stopped"] is True


# ── Focus: read and set from the chips (René v2 P1, ADR-061) ────────────────────────────────────────


def test_the_focus_is_read_and_set_between_turns_and_the_next_turn_reads_it() -> None:
    chat = Chat(STOP, STOP, answer_json("Le thème [Export Gantt en PDF](TH-1) est au focus."))
    for client in connect(chat):
        thread = thread_of(client)
        empty = client.get(f"/assistant/threads/{thread}/focus").json()
        assert empty == {"primary": None, "working_set": [], "skill": None}
        edit = {"primary": {"type": "theme", "id": 1}, "working_set": [{"type": "request", "id": 11}]}
        put = client.put(f"/assistant/threads/{thread}/focus", json=edit)
        assert put.status_code == 200
        primary = put.json()["primary"]
        assert (primary["ref"], primary["label"]) == ("TH-1", "Export Gantt en PDF")
        assert [(i["type"], i["id"], i["label"]) for i in put.json()["working_set"]] == [
            ("request", 11, "Export Gantt PDF")
        ]

        sent = client.post(f"/assistant/threads/{thread}/messages", json={"text": "On en est où ?"})
        assert sent.status_code == 202
        assert follow(client, thread)[-1]["reason"] == "answered"
        after = client.get(f"/assistant/threads/{thread}/focus").json()

    assert after["primary"]["id"] == 1 and [i["id"] for i in after["working_set"]] == [11]
    assert "<focus>\nsujet : TH-1 (thème) « Export Gantt en PDF »" in str(chat.model.seen[0][-1].content)


def test_a_focus_edit_is_refused_for_an_unknown_thread_a_missing_object_or_a_running_turn() -> None:
    data = Blocking()
    chat = Chat(tool_call("search_feedback", "c1", query="Gantt"), data=data)
    for client in connect(chat):
        assert client.get("/assistant/threads/chat-nope/focus").status_code == 404
        assert client.put("/assistant/threads/chat-nope/focus", json={}).status_code == 404
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/focus"
        missing = client.put(url, json={"primary": {"type": "request", "id": 999}})
        assert missing.status_code == 422 and "n'existe pas" in missing.json()["detail"]
        too_many = [{"type": "feedback", "id": i} for i in range(21)]
        assert client.put(url, json={"working_set": too_many}).status_code == 422

        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Gantt ?"})
        deadline = time.monotonic() + 2
        while not data.started.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert data.started.is_set()
        assert client.put(url, json={}).status_code == 409
        client.delete(f"/assistant/threads/{thread}/turn")
        follow(client, thread)


def test_a_message_may_ask_its_own_tool_set_and_its_run_says_which() -> None:
    """The workbench compares the two sets chat by chat (ADR-073): a message may name its set, `v1` | `v2` or
    an old name (`six`, `classic`, read as them, ADR-084); the product chat sends none and keeps the global
    setting. The run row says which set answered and its revision."""
    chat = Chat(*[STOP, STOP, answer_json("Bonjour.")] * 3)
    for client in connect(chat):
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/messages"
        assert client.post(url, json={"text": "x", "tools": "nine"}).status_code == 422
        assert client.post(url, json={"text": "Bonjour", "tools": "six"}).status_code == 202
        follow(client, thread)
        assert client.post(url, json={"text": "Bonjour", "tools": "v2"}).status_code == 202
        follow(client, thread)
        assert client.post(url, json={"text": "Bonjour"}).status_code == 202
        follow(client, thread)
    first, last = chat.model.tools[0], chat.model.tools[-1]
    assert [t["function"]["name"] for t in first] == list(SIX_TOOLS.reads)
    assert [t["function"]["name"] for t in last] == list(CLASSIC.reads)  # the context's: the global setting
    recorded = [(r["stats"]["toolset"], r["stats"]["toolset_revision"]) for r in chat.runs.runs.values()]
    assert recorded == [("v2", "v2.2"), ("v2", "v2.2"), ("v1", "v1.0")]


def test_the_usage_reports_the_context_window_of_the_settings() -> None:
    chat = Chat(STOP, STOP, with_usage(answer_json("Bonjour."), 900, 5))
    for client in connect(chat, budget=ContextBudget(window=32768)):
        thread = thread_of(client)
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Bonjour"})
        usage = next(e for e in follow(client, thread) if e["type"] == "usage")
    assert usage["context_window"] == 32768
