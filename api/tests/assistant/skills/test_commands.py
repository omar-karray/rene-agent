"""Skill commands (`app/assistant/skills/commands.py`): a command is the first word of the PO's message,
it starts the skill for the next turns too, a customer text naming one starts nothing, and the API
starts and leaves a skill between turns."""

import asyncio

import pytest

from app.assistant.checkpoint import read_focus
from app.assistant.skills.commands import command_in
from app.assistant.skills.registry import SKILLS
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.support.fakes import answer_json, tool_call


@pytest.mark.parametrize(
    ("message", "skill"),
    [
        ("/organiser REQ-12", "organiser"),
        ("  /point", "point"),
        ("/organiser", "organiser"),
        ("/inconnu REQ-12", None),
        ("Peux-tu lancer /organiser ?", None),  # a command is the message's first word
        ("organiser les demandes", None),
    ],
)
def test_a_command_is_the_first_word_of_the_po_s_message(message: str, skill: str | None) -> None:
    found = command_in(message)
    assert (None if found is None else found.name) == skill


def test_a_command_starts_the_skill_binds_its_tools_and_the_next_turn_keeps_it() -> None:
    chat = Chat(STOP, STOP, answer_json("Sur quelle demande travailler ?"), STOP, STOP, answer_json("Oui."))
    chat.ask("/point")
    focus = asyncio.run(read_focus(chat.saver, THREAD))
    assert focus.skill == "point"
    assert [t["function"]["name"] for t in chat.model.tools[0]] == list(SKILLS["point"].tools)
    assert "« Point du jour » (/point, version 3)" in chat.system_seen(0)
    assert "la PO a lancé la compétence « Point du jour »" in chat.screen_seen(0)
    chat.ask("Et ensuite ?")
    assert [t["function"]["name"] for t in chat.model.tools[2]] == list(SKILLS["point"].tools)


def test_a_customer_text_naming_a_command_starts_nothing() -> None:
    chat = Chat(tool_call("search", query="organiser", scope="feedback"), STOP, answer_json("Rien."))
    chat.ask("Que disent les retours sur l'organisation ?")
    assert asyncio.run(read_focus(chat.saver, THREAD)).skill is None


def test_the_skill_api_starts_and_leaves_a_skill_between_turns() -> None:
    chat = Chat(STOP, STOP, answer_json("Bonjour."))
    for client in connect(chat):
        assert [s["command"] for s in client.get("/assistant/skills").json()] == [
            "/analyser",
            "/organiser",
            "/point",
            "/story",
        ]
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/skill"
        assert client.post(url, json={"name": "inconnue"}).status_code == 404
        assert client.post("/assistant/threads/chat-nope/skill", json={"name": "point"}).status_code == 404
        assert client.post(url, json={"name": "organiser", "target": "FB-3"}).status_code == 422
        started = client.post(url, json={"name": "organiser", "target": "REQ-11"})
        assert started.status_code == 200
        body = started.json()
        assert body["skill"]["title"] == "Organiser les demandes" and body["primary"]["ref"] == "REQ-11"
        client.post(f"/assistant/threads/{thread}/messages", json={"text": "On commence ?"})
        follow(client, thread)
        left = client.delete(url)
        assert left.status_code == 200 and left.json()["skill"] is None
    # writes off here: the skill's reads alone (its proposal tools bind with writes on)
    assert [t["function"]["name"] for t in chat.model.tools[0]] == ["get_items", "list_items", "search"]
