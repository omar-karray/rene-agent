"""The story parts of a turn (rev 2 layer 4b, plan L5.1 and L5.5), offline through the real graph on the
scripted chat model, the router and the proposals on:

- the PO's « oui » to René's story offer is code's own `draft_story` call: no read of the intent, no model
  round, the story skill loaded (no line: the chip says it, ADR-127 (1)), code's own answer (the card's line);
- a waiting draft handed back is an offer of another story: « oui » drafts it beside the waiting one;
- the beta's two story threads (3921ae00 turns 12-18, 0fad061d), replayed: each ask gives a card;
- « Rédiger les stories » ends at the PO's next message once its story was sent, rejected or deleted on its
  card, silently; a message naming another request (« story REQ-14 ») keeps it (René logic 2). A bug's sheet
  drafted there ends it the same way, with its own events (ADR-123).

The PO's words in the replays are the beta's, as typed (a replay of a failure, not phrasing-set text).
"""

import asyncio
from dataclasses import replace
from typing import Any

from langchain_core.messages import AIMessage

from app.assistant.checkpoint import read_focus
from app.assistant.graph.build import compiled, thread_config
from app.assistant.graph.state import AssistantContext, PageContext, Selection
from app.assistant.memory.focus import Focus
from tests.assistant.graph.test_tools_per_intent import RoutedChat, intent_json
from tests.assistant.support.chat import STOP, THREAD
from tests.assistant.support.world import FakeDrafts, card
from tests.bugs.support import FakeBugSheets
from tests.bugs.support import card as sheet_card
from tests.support.fakes import answer_json, tool_call

OFFER = "Voulez-vous un brouillon de story pour [SSO SAML](REQ-12) ?"
READY = "La story US-21 est prête : elle attend votre validation."


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def selected(request_id: int) -> PageContext:
    return PageContext(page="accueil", selection=Selection(type="request", id=request_id))


class StoryChat(RoutedChat):
    """René as the product runs him (router and proposals on), over stories in memory."""

    def __init__(
        self, *script: Any, drafts: FakeDrafts | None = None, sheets: FakeBugSheets | None = None
    ) -> None:
        super().__init__(*script)
        self.drafts = drafts or FakeDrafts()
        self.sheets = sheets or FakeBugSheets(sheet_card(14))

    def context(self) -> AssistantContext:
        context = super().context()
        return replace(context, tools=replace(context.tools, bug_sheets=self.sheets))

    def focus(self) -> Focus:
        return run(read_focus(self.saver, THREAD))

    def skill_events(self) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == "skill"]

    def skill_ends(self) -> list[str]:
        """The end events of the skill's changes (no change carries a line, ADR-127 (1))."""
        assert all("line" not in e for e in self.skill_events())
        return [e["ended_on"] for e in self.skill_events() if e["reason"] == "end"]

    def drafted(self) -> list[dict[str, Any]]:
        """The `draft_story` chips that showed a card."""
        return [
            e
            for e in self.events
            if e["type"] == "tool_result" and e["name"] == "draft_story" and e.get("story_id") is not None
        ]

    def code_calls(self) -> list[dict[str, Any]]:
        """Code's own `draft_story` calls (`auto`)."""
        return [
            e
            for e in self.events
            if e["type"] == "tool_call" and e.get("auto") and e["name"] == "draft_story"
        ]

    def said(self) -> list[str]:
        """Every AIMessage text of the transcript (never a switch line)."""
        state = run(compiled(self.saver).aget_state(thread_config(THREAD)))
        return [str(m.content) for m in state.values["messages"] if isinstance(m, AIMessage)]

    def decide(self, story_id: int, status: str, plane_issue_id: str | None = None) -> None:
        """The PO's click on the story's card, outside René's turn (the stories graph's own routes)."""
        before = self.drafts.cards[story_id]
        self.drafts.cards[story_id] = before.model_copy(
            update={"status": status, "waiting": False, "plane_issue_id": plane_issue_id}
        )

    def delete(self, story_id: int) -> None:
        del self.drafts.cards[story_id]


def offered_then_oui(drafts: FakeDrafts | None = None) -> StoryChat:
    """René offers REQ-12's story on a question; the PO answers « oui »."""
    chat = StoryChat(
        intent_json("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json(OFFER),
        drafts=drafts,
    )
    chat.ask("Qu'en est-il de la demande 12 ?", selected(12))
    chat.ask("oui", selected(12))
    return chat


# ── L5.1: « oui » is code's own draft ──────────────────────────────────────────────────────────────────
def test_oui_to_rene_s_offer_drafts_by_code_with_no_model_round() -> None:
    chat = offered_then_oui()
    assert chat.drafts.started == [12]
    assert len(chat.model.seen) == 4  # the first turn's four calls; the « oui » called no model
    [call] = chat.code_calls()
    assert call["name"] == "draft_story" and call["args"]["request"] == 12
    assert [e["story_id"] for e in chat.drafted()] == [21]


def test_oui_loads_the_story_skill_with_no_line() -> None:
    chat = offered_then_oui()
    assert chat.focus().skill == "story"
    assert [(e["name"], e["reason"]) for e in chat.skill_events()] == [("story", "auto")]
    assert chat.skill_ends() == []
    assert all("Je passe en mode" not in said for said in chat.said())  # a switch line is never a message


def test_after_code_s_draft_code_writes_the_answer_the_card_s_line() -> None:
    chat = offered_then_oui()
    answer = chat.answers()[-1]
    assert answer["text"] == READY
    assert answer["story_line"]["line"] == "drafted"
    assert answer["model"] is None  # code's words, no model's
    assert answer["refs"] == [{"type": "story", "id": 21}, {"type": "request", "id": 12}]


def test_a_waiting_draft_handed_back_is_an_offer_and_oui_drafts_another_beside_it() -> None:
    drafts = FakeDrafts(waiting={12: card(story_id=7, request_id=12)})
    chat = StoryChat(
        intent_json("change", action="draft_story"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Une story attend déjà pour [SSO SAML](REQ-12) : la voici."),
        drafts=drafts,
    )
    chat.ask("une story pour REQ-12")
    assert drafts.started == []  # the waiting one is shown, nothing new drafted
    assert chat.drafted()[-1]["story_line"]["line"] == "waiting"
    chat.ask("oui")
    assert (drafts.started, drafts.another) == ([12], [12])
    assert chat.code_calls()[-1]["args"]["autre"] is True
    assert chat.answers()[-1]["text"] == READY


def test_a_story_asked_by_name_loads_the_story_skill_on_that_request() -> None:
    chat = StoryChat(
        intent_json("change", action="draft_story"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon de [SSO SAML](REQ-12) attend votre validation."),
    )
    chat.ask("une story pour REQ-12")
    assert chat.focus().skill == "story"
    assert [e["name"] for e in chat.skill_events()] == ["story"]
    assert chat.drafts.started == [12]


# ── The beta's story threads, replayed ─────────────────────────────────────────────────────────────────
def test_replay_3921ae00_turns_12_to_18_each_ask_gives_a_draft_card() -> None:
    """« crée moi le draft », « rediger le draf », « une autre storie » were refused as not asked (the regex
    `STORY_INTENT`), then « oui » after René's offer was refused because the model retyped `REQ-1`. Each ask
    now gives a card; the « oui » is code's own call on the offered key."""
    chat = StoryChat(
        intent_json("change"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        intent_json("change"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json("Le brouillon attend votre validation."),
        intent_json("change"),
        tool_call("draft_story", request="REQ-12", autre=True),
        STOP,
        answer_json("Une autre story attend votre validation."),
        intent_json("question"),
        tool_call("draft_story", request="REQ-12"),
        STOP,
        answer_json(OFFER),
    )
    for message in ["crée moi le draft", "rediger le draf", "une autre storie", "et pour cette demande ?"]:
        chat.ask(message, selected(12))
    chat.ask("oui", selected(12))  # the beta's model typed REQ-1 here; no model is asked now
    assert len(chat.drafted()) == 4  # three asks and the « oui »; the question only offered
    assert chat.drafts.started == [12, 12, 12, 12]
    assert chat.drafts.another == [12]
    assert [c["args"]["request"] for c in chat.code_calls()] == [12]  # code's call: the offered key


def test_replay_0fad061d_an_edit_asked_in_chat_is_a_card_and_drop_this_draft_is_a_delete_card() -> None:
    """The PO asked René to change a waiting draft from the chat, then « jette ce brouillon »: René wrote the
    story as plain text and deleted nothing. Now each ask is a card the PO applies; nothing changes before."""
    drafts = FakeDrafts(waiting={12: card(story_id=7, request_id=12)})
    chat = StoryChat(
        intent_json("change", action="edit_story"),
        tool_call("propose_story_edit", story="US-7", titre="Se connecter avec le SSO SAML de l'entreprise"),
        STOP,
        answer_json("Voici la modification proposée pour [la story](US-7)."),
        intent_json("change", action="delete_story"),
        tool_call("propose_story_delete", story="US-7"),
        STOP,
        answer_json("Voici la suppression proposée pour [la story](US-7)."),
        drafts=drafts,
    )
    chat.ask("change le titre de US-7 : Se connecter avec le SSO SAML de l'entreprise")
    chat.ask("jette ce brouillon US-7")
    proposed = [
        e["story_proposal"] for e in chat.events if e["type"] == "tool_result" and e.get("story_proposal")
    ]
    assert [(p["kind"], p["story_id"]) for p in proposed] == [("edit", 7), ("delete", 7)]
    assert proposed[0]["changed"] == ["title"]
    assert drafts.cards[7].status == "draft" and drafts.texts[7].title == card().title  # nothing applied


# ── L5.5: the story skill ends with its story ──────────────────────────────────────────────────────────
def test_the_skill_ends_at_the_next_message_once_its_story_was_sent_with_the_plane_key() -> None:
    chat = offered_then_oui()
    chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Avec plaisir.")])
    chat.decide(21, "pushed", plane_issue_id="wi-1")  # the PO's click on « Valider et envoyer dans Plane »
    chat.ask("merci")
    assert chat.focus().skill is None
    assert chat.skill_ends() == ["story_pushed"]


def test_the_skill_ends_on_a_set_aside_or_deleted_story() -> None:
    for decide, line in [
        (lambda c: c.decide(21, "set_aside"), "story_set_aside"),
        (lambda c: c.delete(21), "story_deleted"),
    ]:
        chat = offered_then_oui()
        chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Bien.")])
        decide(chat)
        chat.ask("ok")
        assert chat.focus().skill is None
        assert chat.skill_ends() == [line]


def test_the_skill_stays_while_its_story_waits() -> None:
    chat = offered_then_oui()
    chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Elle attend.")])
    chat.ask("elle en est où ?")
    assert chat.focus().skill == "story" and len(chat.skill_events()) == 1


def test_a_story_asked_for_another_request_after_one_was_sent_keeps_the_skill() -> None:
    """The owner's thread (René logic 2): US-27 sent to Plane, then « story REQ-295 » typed without the
    slash; René left « Rédiger les stories » and came back in the same turn, or stayed out when the read did
    not hold. A message naming a request the skill drafts for keeps it, whatever the read: no end, no
    switch, the skill's tools bound in that turn."""
    chat = offered_then_oui()
    chat.model.script.extend([intent_json("question"), STOP, answer_json("Bien.")])
    chat.decide(21, "pushed", plane_issue_id="wi-1")
    chat.ask("story REQ-14")
    assert chat.focus().skill == "story"
    assert chat.skill_ends() == [] and len(chat.skill_events()) == 1  # the « oui »'s load only
    assert "draft_story" in chat.offered()[-1]


# ── A bug's sheet ends the story skill too (ADR-123) ───────────────────────────────────────────────────
def sheet_drafted() -> StoryChat:
    """« fais la fiche du bug de REQ-14 » in « Rédiger les stories »: the sheet's card waits for the PO."""
    chat = StoryChat(
        intent_json("change", action="draft_story"),
        tool_call("draft_bug_sheet", request="REQ-14"),
        STOP,
        answer_json("La fiche du bug [Push Android](REQ-14) attend votre validation."),
    )
    chat.ask("fais la fiche du bug de REQ-14")
    assert chat.sheets.asked == [14] and chat.focus().skill == "story"
    return chat


def test_the_skill_ends_at_the_next_message_once_its_sheet_was_sent_with_the_plane_key() -> None:
    chat = sheet_drafted()
    chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Avec plaisir.")])
    chat.sheets.decide(14, "pushed", plane_issue_id="wi-1")  # the PO's « Valider et envoyer dans Plane »
    chat.ask("merci")
    assert chat.focus().skill is None
    assert chat.skill_ends() == ["bug_pushed"]


def test_the_skill_ends_on_a_set_aside_or_deleted_sheet() -> None:
    for decide, ended in [
        (lambda c: c.sheets.decide(14, "set_aside"), "bug_set_aside"),
        (lambda c: c.sheets.delete(14), "bug_deleted"),
    ]:
        chat = sheet_drafted()
        chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Bien.")])
        decide(chat)
        chat.ask("ok")
        assert chat.focus().skill is None
        assert chat.skill_ends() == [ended]


def test_the_skill_stays_while_its_sheet_waits_and_watches_it_across_turns() -> None:
    chat = sheet_drafted()
    chat.model.script.extend([intent_json("question"), STOP, STOP, answer_json("Elle attend.")] * 2)
    chat.ask("elle en est où ?")
    assert chat.focus().skill == "story"
    chat.sheets.decide(14, "pushed", plane_issue_id="wi-1")
    chat.ask("et maintenant ?")  # the sheet waited at the last message: still watched, two turns on
    assert chat.focus().skill is None
    assert chat.skill_ends() == ["bug_pushed"]
