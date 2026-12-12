"""`/assistant/threads` (T8.1): turns in the background, their events replayed and live, stop, offline.

One `TestClient` context per test: the request and the background turn share its event loop.
"""

import asyncio
import contextlib
import time
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from app.assistant.hub import AssistantHub
from app.assistant.memory.budget import ContextBudget
from app.assistant.tools.sets.v2 import V2
from tests.assistant.support.api import connect, events, follow, thread_of
from tests.assistant.support.chat import STOP, WIDE_WINDOW, Blocking, Chat
from tests.support.fakes import answer_json, tool_call, with_usage


@pytest.fixture
def answering() -> Iterator[tuple[TestClient, Chat]]:
    chat = Chat(
        with_usage(tool_call("search", scope="feedback", query="Gantt"), 1200, 20),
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
        "context_window": WIDE_WINDOW,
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
    assert (empty["entries"], empty["running"], empty["provider"]) == ([], False, "local")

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
        tool_call("search", "c1", scope="feedback", query="Gantt"),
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
        assert empty == {"primary": None, "working_set": [], "skill": None, "pinned": False}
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
    chat = Chat(tool_call("search", "c1", scope="feedback", query="Gantt"), data=data)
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


def test_a_message_may_name_a_tool_set_and_its_run_says_which() -> None:
    """A message may name its set (ADR-073); René has one since TC.35, so a retired name (`v1`, `classic`,
    `six`) is read as `v2`, silently, and an unknown one is refused (ADR-110). The product chat sends none and
    keeps the global setting. The run row says which set answered and its revision."""
    chat = Chat(*[STOP, STOP, answer_json("Bonjour.")] * 3)
    for client in connect(chat):
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/messages"
        assert client.post(url, json={"text": "x", "tools": "nine"}).status_code == 422
        assert client.post(url, json={"text": "Bonjour", "tools": "v1"}).status_code == 202
        follow(client, thread)
        assert client.post(url, json={"text": "Bonjour", "tools": "six"}).status_code == 202
        follow(client, thread)
        assert client.post(url, json={"text": "Bonjour"}).status_code == 202
        follow(client, thread)
    assert all([t["function"]["name"] for t in bound] == list(V2.reads) for bound in chat.model.tools)
    recorded = [(r["stats"]["toolset"], r["stats"]["toolset_revision"]) for r in chat.runs.runs.values()]
    assert recorded == [("v2", "v2.10")] * 3


def test_the_usage_reports_the_context_window_of_the_settings() -> None:
    """A model its catalog entry gives no window runs in the settings' (`CONTEXT_WINDOW`, ADR-061)."""
    chat = Chat(STOP, STOP, with_usage(answer_json("Bonjour."), 900, 5), window=None)
    for client in connect(chat, budget=ContextBudget(window=32768)):
        thread = thread_of(client)
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Bonjour"})
        usage = next(e for e in follow(client, thread) if e["type"] == "usage")
    assert usage["context_window"] == 32768
