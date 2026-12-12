"""`draft_story`: bounded by provenance, never by the PO's wording (ADR-112); her ask is the intent reader's
reading; René's offer and her « oui » next turn draft the offered request whatever key the model types (owner
rule C, ADR-112 (2)); a request with no need to show refused in French."""

import json
from dataclasses import replace
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from app.assistant.graph.state import AssistantContext, PageContext, Selection
from app.assistant.memory.focus import Focus
from app.assistant.refs import ObjectRef
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.result import ToolError
from app.assistant.tools.writes.story import NotAsked, confirms
from app.stories.basis.select import NoNeedToShow
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.support.fakes import answer_json, tool_call


def selected(request_id: int) -> PageContext:
    return PageContext(page="accueil", selection=Selection(type="request", id=request_id))


def read_as(kind: str) -> AIMessage:
    """The intent reader's structured answer (`read_intent.md`), as the provider's json_schema sends it."""
    return AIMessage(json.dumps({"kind": kind, "confidence": "high", "simulation": None}))


class ReadChat(Chat):
    """The product's turn: the intent reader on (`ASSISTANT_INTENT`), each message read before he answers."""

    def context(self) -> AssistantContext:
        return replace(super().context(), intent=True)


def story_env(drafts: FakeDrafts | None = None, **turn: Any) -> ToolEnv:
    base: dict[str, Any] = {"writable": {"request": frozenset({11, 12})}}
    return ToolEnv(data=FakeData(), drafts=drafts or FakeDrafts(), **{**base, **turn})


def test_a_request_with_no_need_to_show_is_a_french_refusal() -> None:
    class Bare(FakeDrafts):
        async def draft(self, request_id: int, on_step: Any, *, another: bool = False) -> Any:
            raise NoNeedToShow(request_id)

    tool_env = ToolEnv(data=FakeData(), drafts=Bare(), writable={"request": frozenset({11})})
    with pytest.raises(ToolError, match="aucun besoin"):
        run("draft_story", {"request": "REQ-11"}, tool_env)


# ── The ask is the intent reader's, never a word list (ADR-112) ──────────────────────────────────────
@pytest.mark.parametrize("intent", ["change", None])
def test_a_change_read_or_no_reading_drafts_a_request_the_po_named(intent: str | None) -> None:
    """`change`: she asks for one; None: her message was not read (a skill she started, the router off), and
    the bound tool decides, bounded by provenance."""
    drafts = FakeDrafts()
    run("draft_story", {"request": "REQ-12"}, story_env(drafts, intent=intent))
    assert drafts.started == [12]


@pytest.mark.parametrize("intent", ["question", "what_if", "docs"])
def test_another_reading_offers_the_story_and_drafts_nothing(intent: str) -> None:
    drafts = FakeDrafts()
    with pytest.raises(NotAsked) as offered:
        run("draft_story", {"request": "REQ-12"}, story_env(drafts, intent=intent))
    assert offered.value.request_id == 12 and "REQ-12" in str(offered.value)
    assert drafts.started == []


def test_with_no_ask_the_offer_names_the_subject_when_the_model_typed_a_key_she_never_named() -> None:
    """Thread 3921ae00: René named `REQ-1`; the offer is still the conversation's subject's, REQ-12."""
    subject = Focus(primary=ObjectRef("request", 12))
    with pytest.raises(NotAsked) as offered:
        run("draft_story", {"request": "REQ-1"}, story_env(intent="question", focus=subject))
    assert offered.value.request_id == 12


def test_with_no_ask_and_no_named_request_nothing_is_offered() -> None:
    """A key a customer text may have chosen: no offer, no draft (rule 11)."""
    tool_env = story_env(intent="question", writable={"request": frozenset()})
    assert "pas demandé de story" in refusal("draft_story", {"request": "REQ-12"}, tool_env)


def test_a_confirmed_offer_drafts_the_offered_request_whatever_key_the_model_types() -> None:
    drafts = FakeDrafts()
    result = run(
        "draft_story", {"request": "REQ-1"}, story_env(drafts, intent="question", confirmed_story=12)
    )
    assert drafts.started == [12] and result.refs["request"] == [12]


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


# ── Owner rule C through the graph, the reader on: the offer, then her « oui » ──────────────────────
def test_a_oui_after_rene_s_offer_drafts_that_request_s_story() -> None:
    drafts = FakeDrafts()
    chat = ReadChat(
        read_as("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon de story pour [SSO SAML](REQ-12) ?"),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    offered = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "propose-lui en une phrase de rédiger un brouillon de story pour REQ-12" in offered[0]["error"]
    assert drafts.started == []
    calls = len(chat.model.seen)
    chat.ask("oui", selected(12))  # code's own call: no read of the intent, no model round (rev 2 L5.1)
    assert drafts.started == [12] and len(chat.model.seen) == calls
    drafted = [e for e in chat.events if e["type"] == "tool_call" and e["name"] == "draft_story"]
    assert drafted[-1]["args"] == {"request": 12, "autre": False} and drafted[-1]["auto"] is True


def test_on_oui_the_offered_request_is_drafted_though_the_model_types_another_key() -> None:
    """Thread 3921ae00: on « oui » the model retyped `REQ-1`; code holds the offered key (ADR-112 (2))."""
    drafts = FakeDrafts()
    chat = ReadChat(
        read_as("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon de story pour cette demande ?"),
        read_as("question"),
        tool_call("draft_story", request="REQ-1"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    chat.ask("oui", selected(12))
    assert drafts.started == [12]


def test_a_oui_without_an_offer_drafts_nothing() -> None:
    drafts = FakeDrafts()
    chat = ReadChat(
        read_as("question"),
        STOP,
        STOP,  # no tool in the first round: reminded once
        answer_json("Bonjour."),
        read_as("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Je ne rédige rien."),
        drafts=drafts,
    )
    chat.ask("Bonjour", selected(12))
    chat.ask("oui", selected(12))
    assert drafts.started == []
    refused = [e for e in chat.events if e["type"] == "tool_result" and e.get("error")]
    assert "propose-lui en une phrase" in refused[0]["error"]  # an offer again, never a draft


def test_the_offer_lives_one_message_and_a_quoted_customer_sentence_asks_nothing() -> None:
    drafts = FakeDrafts()
    chat = ReadChat(
        read_as("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Voulez-vous un brouillon ?"),
        read_as("question"),
        STOP,
        STOP,
        answer_json("Voici les comptes."),
        read_as("question"),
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


# ── Rev 2 layer 0: the beta's failures (thread 3921ae00), now passing ──────────────────────────────────
# The PO's own words, as typed in the beta: the replay of a failure, not phrasing-set text.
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
