"""The prefetch (`app/assistant/graph/prefetch.py`): an object the PO named is read with `get_items`
before the model and becomes the focus, with its card."""

import asyncio

from app.assistant.checkpoint import read_focus
from app.assistant.refs import ObjectRef
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.support.fakes import answer_json


def test_a_named_object_is_prefetched_with_get_items_and_becomes_the_focus_with_its_card() -> None:
    chat = Chat(STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."))
    chat.ask("Où en est la demande 11 ?")

    call = next(e for e in chat.events if e["type"] == "tool_call")
    assert (call["name"], call["args"], call["auto"]) == ("get_items", {"refs": ["REQ-11"]}, True)
    focus = asyncio.run(read_focus(chat.saver, THREAD))
    assert focus.primary == ObjectRef("request", 11)
    (card,) = focus.cards
    assert card.label == "Export Gantt PDF" and ("position", 1) in card.facts
    assert chat.answers()[0]["fallback"] is False
