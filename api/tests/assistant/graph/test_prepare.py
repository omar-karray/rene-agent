"""Preparing a turn (`app/assistant/graph/prepare.py`, owner rule A): the screen's object is read beside
a named one it is about, never one about something else."""

import asyncio

from app.assistant.checkpoint import read_focus
from app.assistant.graph.prepare import on_screen_about
from app.assistant.graph.state import PageContext, Selection
from app.assistant.refs import ObjectRef
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.world import FakeData
from tests.support.fakes import answer_json


# ── Owner rule A: the screen's object about what she named is read too, never the subject ────────────
def test_the_screen_s_object_is_read_beside_a_named_one_it_is_about() -> None:
    data = FakeData()
    bug, module = ObjectRef("request", 14), ObjectRef("module", "notifications")
    assert asyncio.run(on_screen_about(data, [module], bug)) == bug  # REQ-14's module was named
    assert asyncio.run(on_screen_about(data, [ObjectRef("request", 11)], ObjectRef("theme", 1))) == ObjectRef(
        "theme", 1
    )  # the reverse: a request of the theme on screen was named
    assert asyncio.run(on_screen_about(data, [ObjectRef("module", "gantt")], bug)) is None  # about another
    assert asyncio.run(on_screen_about(data, [bug], bug)) is None  # named: read once
    assert asyncio.run(on_screen_about(data, [], bug)) is None


def test_a_request_named_with_its_theme_on_screen_reads_both_and_the_request_stays_the_subject() -> None:
    # the reverse of « Spart AI » named with its bug REQ-264 on screen: REQ-11 named, its theme TH-1 on screen
    chat = Chat(STOP, answer_json("[Export Gantt PDF](REQ-11) est en tête."))
    chat.ask(
        "Où en est la demande 11 ?", PageContext(page="insights", selection=Selection(type="theme", id=1))
    )

    read = [e["args"] for e in chat.events if e["type"] == "tool_call"]
    assert read == [
        {"refs": ["REQ-11"]},
        {"refs": ["TH-1"]},
    ]  # what she named first, the screen's object beside
    focus = asyncio.run(read_focus(chat.saver, THREAD))
    assert focus.primary == ObjectRef("request", 11)  # the subject is hers, never the screen's
    assert "l'objet à l'écran TH-1 concerne ce que la PO a nommé" in chat.screen_seen(0)


def test_a_screen_object_about_something_else_is_not_read() -> None:
    chat = Chat(STOP, answer_json("[SSO SAML](REQ-12) attend."))
    chat.ask(
        "Où en est la demande 12 ?", PageContext(page="insights", selection=Selection(type="theme", id=1))
    )
    assert [e["args"] for e in chat.events if e["type"] == "tool_call"] == [{"refs": ["REQ-12"]}]
