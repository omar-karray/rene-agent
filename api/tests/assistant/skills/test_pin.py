"""The skill's pin through the API (rev 2 L6.4): `PATCH /assistant/threads/{id}/skill {pinned}` and the
focus's `pinned`, between turns; refused while a turn runs, and outside a skill. Offline, on fakes."""

import time

from fastapi.testclient import TestClient

from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import Blocking, Chat
from tests.support.fakes import tool_call


def skill_url(thread: str) -> str:
    return f"/assistant/threads/{thread}/skill"


def pinned_of(client: TestClient, thread: str) -> tuple[str | None, bool]:
    """The thread's skill and its pin, as the chip reads them."""
    focus = client.get(f"/assistant/threads/{thread}/focus").json()
    return (None if focus["skill"] is None else focus["skill"]["name"]), focus["pinned"]


def test_the_po_pins_and_unpins_a_skill_and_a_new_skill_starts_unpinned() -> None:
    for client in connect(Chat()):
        thread = thread_of(client)
        url = skill_url(thread)
        assert pinned_of(client, thread) == (None, False)

        started = client.post(url, json={"name": "organiser"})
        assert started.status_code == 200 and started.json()["pinned"] is False
        assert started.json()["skill"]["mode"] == "Organisation"
        pinned = client.patch(url, json={"pinned": True})
        assert pinned.status_code == 200 and pinned.json()["pinned"] is True
        assert pinned.json()["skill"]["name"] == "organiser"
        assert pinned_of(client, thread) == ("organiser", True)
        assert client.patch(url, json={"pinned": False}).json()["pinned"] is False
        assert pinned_of(client, thread) == ("organiser", False)

        client.patch(url, json={"pinned": True})
        assert client.post(url, json={"name": "point"}).json()["pinned"] is False  # another skill
        assert client.post(url, json={"name": "point", "pinned": True}).json()["pinned"] is True  # at once
        left = client.delete(url)
        assert left.status_code == 200 and (left.json()["skill"], left.json()["pinned"]) == (None, False)


def test_a_pin_is_refused_outside_a_skill_and_for_an_unknown_thread() -> None:
    for client in connect(Chat()):
        thread = thread_of(client)
        nothing = client.patch(skill_url(thread), json={"pinned": True})
        assert nothing.status_code == 404 and "no skill" in nothing.json()["detail"]
        assert client.patch(skill_url("chat-nope"), json={"pinned": True}).status_code == 404
        assert client.patch(skill_url(thread), json={}).status_code == 422  # `pinned` is required


def test_starting_pinning_or_leaving_a_skill_is_refused_while_a_turn_runs() -> None:
    data = Blocking()
    chat = Chat(tool_call("search", "c1", scope="feedback", query="Gantt"), data=data)
    for client in connect(chat):
        thread = thread_of(client)
        url = skill_url(thread)
        client.post(url, json={"name": "organiser"})
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "Gantt ?"})
        deadline = time.monotonic() + 2
        while not data.started.is_set() and time.monotonic() < deadline:
            time.sleep(0.01)
        assert data.started.is_set()  # the turn waits in the search tool

        assert client.patch(url, json={"pinned": True}).status_code == 409
        assert client.post(url, json={"name": "point"}).status_code == 409
        assert client.delete(url).status_code == 409
        client.delete(f"/assistant/threads/{thread}/turn")
        follow(client, thread)
        assert pinned_of(client, thread) == ("organiser", False)  # nothing was written
