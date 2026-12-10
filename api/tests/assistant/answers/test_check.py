"""The answer check (`app/assistant/answers/check.py`): links to objects no tool read this turn are
dropped, their words kept; a story is never written out as chat text (rev 2)."""

import pytest

from app.assistant.answers.answer import Answer
from app.assistant.answers.check import STORY_FORM, unlink_unread
from app.assistant.graph.state import PageContext, Selection
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.world import FakeDrafts
from tests.support.fakes import answer_json


# ── Owner rule B: links to unread objects dropped; a failing turn ends on a question ─────────────────
def test_unread_links_are_dropped_their_words_kept_and_the_rest_untouched() -> None:
    seen = {"request": [11], "wiki": [7]}
    answer = Answer(reponse="[Export](REQ-11), [SSO](REQ-12) et [la FAQ](wiki:8).", refs=["REQ-11", "REQ-12"])
    kept, dropped = unlink_unread(answer, seen)
    assert kept.reponse == "[Export](REQ-11), SSO et la FAQ." and kept.refs == ["REQ-11"]
    assert dropped == ["REQ-12", "wiki:8"]
    same, none = unlink_unread(Answer(reponse="[Export](REQ-11).", refs=[]), seen)
    assert none == [] and same.reponse == "[Export](REQ-11)."


# ── Rev 2 layer 0: the beta's failures, expected to fail until their layer (strict: unmark them then) ────
# Invented story text: never the seed's, never the beta thread's.
PLAIN_STORY = (
    "Voici la story : en tant que cheffe de projet, je veux recevoir un rappel la veille d'une échéance, "
    "afin de ne plus découvrir un retard le jour même. Critères d'acceptation : étant donné une tâche qui "
    "arrive à échéance demain, quand la journée se termine, alors son responsable reçoit un rappel."
)


@pytest.mark.xfail(strict=True, reason="rev 2 layer 3: L2.1, a story-shaped answer with no draft (ADR-112)")
def test_a_story_written_as_chat_text_with_no_draft_never_reaches_the_po() -> None:
    """Thread 3921ae00: René wrote a story as plain chat text, with no `draft_story` call, so no card, no
    store and nothing the PO could send. Today the check refuses a story's form only when a drafted story is
    shown (`story_shown`). Rev 2: a story-shaped answer with no draft this turn is refused, and the PO gets
    code's line instead."""
    drafts = FakeDrafts()
    chat = Chat(
        STOP,  # the selected request is prefetched by code: the model calls no tool
        answer_json(PLAIN_STORY),
        answer_json(PLAIN_STORY),  # the one retry, the same story again
        answer_json(PLAIN_STORY),
        drafts=drafts,
    )
    page = PageContext(page="accueil", selection=Selection(type="request", id=12))
    chat.ask("tu me fais la story pour cette demande", page)
    shown = chat.answers()[-1]["text"]
    assert drafts.started == [] and STORY_FORM.search(shown) is None
