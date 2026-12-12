"""René's « after » lines kept in the conversation (`app/assistant/after_lines.py`, owner 2026-12-11):
a reload shows, between the messages, what the live stream told the open chat."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.activity.heard import Heard
from app.assistant.after_lines import interleave
from tests.activity.support.fakes import FakeActivityLog, event
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import STOP, Chat
from tests.support.fakes import answer_json, tool_call

T = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def user(turn: int, minute: int) -> dict[str, Any]:
    return {"kind": "user", "turn": turn, "text": "?", "at": (T + timedelta(minutes=minute)).isoformat()}


def answer(turn: int) -> dict[str, Any]:
    return {"kind": "answer", "turn": turn, "text": "!"}


def heard(id: int, minute: int) -> Heard:
    return Heard(
        id=id, type="story.pushed", refs=["US-7"], plane_ref="CAD-12", at=T + timedelta(minutes=minute)
    )


def laid(entries: list[dict[str, Any]]) -> list[str]:
    return [
        f"after:{e['heard']['id']}" if e["kind"] == "after" else f"{e['kind']}:{e['turn']}" for e in entries
    ]


def test_each_line_sits_between_the_turns_it_happened_between() -> None:
    entries = [user(1, 0), answer(1), user(2, 10), answer(2)]

    out = interleave(entries, [heard(41, -5), heard(42, 4), heard(43, 6), heard(44, 12)])

    assert laid(out) == [
        "after:41",
        "user:1",
        "answer:1",
        "after:42",
        "after:43",
        "user:2",
        "answer:2",
        "after:44",
    ]
    assert [e["turn"] for e in out if e["kind"] == "after"] == [0, 1, 1, 2]


def test_a_line_heard_while_a_turn_ran_comes_after_that_turn_as_the_live_chat_shows_it() -> None:
    entries = [user(1, 0), {"kind": "tool", "turn": 1, "args": {}}, answer(1)]

    out = interleave(entries, [heard(42, 0)])  # the PO sent a story while René was still answering

    assert laid(out) == ["user:1", "tool:1", "answer:1", "after:42"]


def test_the_line_carries_what_the_stream_sends() -> None:
    (line,) = [e for e in interleave([user(1, 0)], [heard(42, 3)]) if e["kind"] == "after"]

    assert line["heard"] == {
        "id": 42,
        "type": "story.pushed",
        "refs": ["US-7"],
        "operation": None,
        "status": None,
        "proposed": False,
        "plane_ref": "CAD-12",
        "at": "2026-12-11T09:03:00Z",
        "kind": "story",
        "priority": None,
    }
    assert line["at"] == "2026-12-11T09:03:00+00:00"


def test_no_line_leaves_the_entries_as_they_are() -> None:
    entries = [user(1, 0), answer(1)]

    assert interleave(entries, []) == entries


# ── Through the thread's read ─────────────────────────────────────────────────────────────────────────


@pytest.fixture
def feed() -> FakeActivityLog:
    return FakeActivityLog()


@pytest.fixture
def client(feed: FakeActivityLog) -> Iterator[TestClient]:
    chat = Chat(tool_call("search", scope="feedback", query="Gantt"), STOP, answer_json("Deux retours."))
    yield from connect(chat, activity=feed)


def after(minutes: int) -> datetime:
    """A moment after the thread was created (on the wall clock, as the route dates it)."""
    return datetime.now(UTC) + timedelta(minutes=minutes)


def ask(client: TestClient, thread: str, text: str = "Quels retours sur le Gantt ?") -> None:
    assert client.post(f"/assistant/threads/{thread}/messages", json={"text": text}).status_code == 202
    follow(client, thread)


def entries(client: TestClient, thread: str, **headers: str) -> list[dict[str, Any]]:
    body: list[dict[str, Any]] = client.get(f"/assistant/threads/{thread}", headers=headers).json()["entries"]
    return body


def test_the_history_holds_the_line_of_a_story_sent_from_the_stories_page(
    client: TestClient, feed: FakeActivityLog
) -> None:
    thread = thread_of(client)
    ask(client, thread)
    feed.events.append(
        event(
            51,
            "story.pushed",
            "po",
            at=after(1),
            refs=("US-7", "REQ-34"),
            plane_ref="CAD-12",
            plane_issue_id="x",
        )
    )

    shown = entries(client, thread)

    assert [e["kind"] for e in shown] == ["user", "tool", "answer", "after"]
    assert shown[-1]["turn"] == 1
    assert shown[-1]["heard"] | {"at": None} == {
        "id": 51,
        "type": "story.pushed",
        "refs": ["US-7", "REQ-34"],
        "operation": None,
        "status": None,
        "proposed": False,
        "plane_ref": "CAD-12",
        "at": None,
        "kind": "story",
        "priority": None,
    }


def test_no_line_from_another_person_from_this_conversation_or_from_a_run(
    client: TestClient, feed: FakeActivityLog
) -> None:
    thread = thread_of(client)
    ask(client, thread)
    feed.events += [
        event(51, "story.pushed", "po", at=after(1), username="camille", refs=("US-7",)),
        event(
            52, "change.applied", "rene", at=after(2), thread_id=thread, refs=("REQ-34",), operation="rename"
        ),
        event(53, "story.drafted", "pipeline", at=after(3), refs=("US-8",)),
        event(54, "story.deleted", "po", at=after(4), refs=("US-9",)),
    ]

    assert [e["heard"]["id"] for e in entries(client, thread) if e["kind"] == "after"] == [54]


def test_a_line_older_than_the_conversation_is_not_its_own(client: TestClient, feed: FakeActivityLog) -> None:
    feed.events.append(event(51, "story.deleted", "po", at=datetime(2026, 12, 1, tzinfo=UTC), refs=("US-9",)))
    thread = thread_of(client)
    ask(client, thread)

    assert [e["kind"] for e in entries(client, thread)] == ["user", "tool", "answer"]


def test_a_console_conversation_hears_nothing(client: TestClient, feed: FakeActivityLog) -> None:
    thread = client.post("/assistant/threads", json={"origin": "console"}).json()["thread_id"]
    ask(client, thread)
    feed.events.append(event(51, "story.deleted", "po", at=after(1), refs=("US-9",)))

    assert [e["kind"] for e in entries(client, thread)] == ["user", "tool", "answer"]


def test_a_feed_that_cannot_be_read_leaves_the_conversation_readable(
    client: TestClient, feed: FakeActivityLog
) -> None:
    thread = thread_of(client)
    ask(client, thread)
    feed.down = True

    assert [e["kind"] for e in entries(client, thread)] == ["user", "tool", "answer"]
