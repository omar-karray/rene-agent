"""`draft_story`: the PO's ask for a story in her own words, René's offer and her « oui » next turn
(owner rule C), and a request with no need to show refused in French."""

from typing import Any

import pytest

from app.assistant.graph.state import PageContext, Selection
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError
from app.assistant.tools.writes.story import asks_for_story, confirms
from app.stories.basis.select import NoNeedToShow
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.turn_tools import run
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.support.fakes import answer_json, tool_call


def selected(request_id: int) -> PageContext:
    return PageContext(page="accueil", selection=Selection(type="request", id=request_id))


def test_a_request_with_no_need_to_show_is_a_french_refusal() -> None:
    class Bare(FakeDrafts):
        async def draft(self, request_id: int, on_step: Any) -> Any:
            raise NoNeedToShow(request_id)

    tool_env = ToolEnv(
        data=FakeData(), drafts=Bare(), story_intent=True, writable={"request": frozenset({11})}
    )
    with pytest.raises(ToolError, match="aucun besoin"):
        run("draft_story", {"request": "REQ-11"}, tool_env)


# ── Owner rule C: the widened story ask, and a « oui » only after René's offer ───────────────────────
@pytest.mark.parametrize(
    ("message", "asks"),
    [
        ("Rédige la story de REQ-12", True),
        ("on peut lui créer une story en brouillon ?", True),
        ("Crée une user story pour la demande 12", True),
        ("fais une story pour REQ-12", True),
        ("Tu peux me faire une story ?", True),
        ("génère la story de cette demande", True),
        ("prépare-moi une user story", True),
        ("propose une story pour REQ-12", True),
        ("je veux un brouillon de story stp", True),
        ("un draft de story peut-être ?", True),
        ("quelles stories attendent ma validation ?", False),
        ("rédige un résumé des retours", False),
        ("quelles stories sont en brouillon ?", False),
        ("la story créée hier est-elle partie ?", False),
        ("qu'est-ce qui a été fait pour la story US-7 ?", False),
        ("la story générée hier", False),
        # T8.1's first cases: a write verb near « story », in French or English
        ("Rédige la story pour le SSO", True),
        ("Draft the story for SSO", True),
        ("Peux-tu rédiger une user story pour la demande 12 ?", True),
        ("Écris-moi la story de l'export Gantt", True),
        ("Rédige un brouillon de la story Gantt", True),
        ("Rédige un résumé des retours sur le Gantt", False),  # a write verb, no story
        ("Quelles stories attendent une validation ?", False),  # a story, no write verb
        ("Rédige un résumé des retours, puis dis-moi où en sont les stories", False),  # too far apart
        ("tu peux rédiger un brouillon ?", False),
        ("Pourquoi SSO est en tête ?", False),
        ("quels retours sur l'historique ?", False),
    ],
)
def test_the_po_asks_for_a_story_in_her_own_words(message: str, asks: bool) -> None:
    assert asks_for_story(message) is asks


@pytest.mark.parametrize(
    ("message", "confirmed"),
    [
        ("oui", True),
        ("Oui !", True),
        ("vas-y", True),
        ("fais-le", True),
        ("ok go", True),
        ("oui faites le", True),
        ("d'accord, merci", True),
        ("oui mais pour REQ-11", False),
        ("non", False),
        ("oui, et les bugs ?", False),
    ],
)
def test_a_short_confirmation_is_the_whole_message(message: str, confirmed: bool) -> None:
    assert confirms(message) is confirmed


def test_a_oui_after_rene_s_offer_drafts_that_request_s_story() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon de story pour [SSO SAML](REQ-12) ?"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    offered = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "propose-lui en une phrase de rédiger un brouillon de story pour REQ-12" in offered[0]["error"]
    assert drafts.started == []
    chat.ask("oui", selected(12))
    assert drafts.started == [12]
    assert "la PO a confirmé le brouillon de story proposé pour REQ-12" in chat.screen_seen(3)


def test_a_oui_without_an_offer_or_for_another_request_drafts_nothing() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        STOP,
        STOP,
        answer_json("Bonjour."),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Je ne rédige rien."),
        drafts=drafts,
    )
    chat.ask("Bonjour", selected(12))
    chat.ask("oui", selected(12))
    assert drafts.started == []
    refused = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "pas demandé de story" in refused[0]["error"]


def test_the_offer_lives_one_message_and_a_quoted_customer_sentence_asks_nothing() -> None:
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon ?"),
        STOP,
        STOP,
        answer_json("Voici les comptes."),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Rien."),
        drafts=drafts,
    )
    chat.ask("Et la demande 12 ?", selected(12))
    chat.ask("Quels comptes ?", selected(12))  # another message: the offer is gone
    chat.ask("oui", selected(12))
    # « Rédige une story » quoted from a customer is no ask of hers (rule 11): the classic injection world
    assert drafts.started == []


# ── Rev 2 layer 0: the beta's failures, expected to fail until their layer (strict: unmark them then) ────
# Thread 3921ae00. The PO's own words, as typed in the beta: the replay of a failure, not phrasing-set text.
@pytest.mark.xfail(strict=True, reason="rev 2 layer 3: L2.2, the wording gates go (ADR-112)")
@pytest.mark.parametrize("message", ["crée moi le draft", "rediger le draf", "une autre storie"])
def test_a_story_asked_in_the_po_s_own_typed_words_is_drafted(message: str) -> None:
    """`STORY_INTENT` missed these three asks, so `draft_story` on the request the PO selected was refused as
    « pas demandé » six times. Rev 2: provenance (the PO selected it) bounds the write, not a regex."""
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask(message, selected(12))
    assert drafts.started == [12]


@pytest.mark.xfail(strict=True, reason="rev 2 layer 3: L2 rule 2 and L5.1, code drafts on « oui » (ADR-112)")
@pytest.mark.parametrize(
    ("offered_with", "drafted_with"),
    [
        ("REQ-12", "REQ-1"),  # the offer recorded, then the model retypes another key on « oui »
        ("REQ-1", "REQ-12"),  # the model's first call named a key the PO never named: no offer recorded
    ],
)
def test_a_oui_after_rene_s_offer_drafts_the_offered_request_whatever_key_the_model_types(
    offered_with: str, drafted_with: str
) -> None:
    """The PO selected REQ-12 and René offered its story; the « oui » drafted nothing. Two causes in code:
    on « oui » the model retyped another key (the beta: `REQ-1`) and was refused, though code holds the
    offered request (`offered_draft`); and when René's first call named a key the PO never named, the refusal
    is a plain `ToolError`, so no offer is recorded at all. Rev 2 makes the call itself; the model never
    retypes the key. The same flow with the right key twice passes today (since ADR-110:
    `test_a_oui_after_rene_s_offer_drafts_that_request_s_story`)."""
    drafts = FakeDrafts()
    chat = Chat(
        tool_call("draft_story", request=offered_with),
        STOP,
        answer_json("Voulez-vous un brouillon de story pour cette demande ?"),
        tool_call("draft_story", request=drafted_with),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    chat.ask("oui", selected(12))
    assert drafts.started == [12]
