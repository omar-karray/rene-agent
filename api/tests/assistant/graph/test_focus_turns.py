"""The focus and the context budget in René's real turn (René v2 P1, ADR-061), offline: several turns on one
thread, the fake chat model, the tools' fakes, LangGraph's in-memory checkpointer.

What is proven here: the focus is state, kept in the checkpoint and set by code; follow-ups (« celle-ci »,
« les autres », a page change mid-thread) resolve in code and are read before the model; a quote cannot move
the focus; the PO's edit changes the next turn; the volatile blocks come last; every call's tokens are
reported per block, and the budget is enforced."""

import asyncio
from dataclasses import replace
from typing import Any

import pytest
from langchain_core.messages import BaseMessage

from app.assistant.checkpoint import FocusError, read_focus, write_focus
from app.assistant.graph.state import AssistantContext, PageContext
from app.assistant.memory.budget import BLOCKS, ContextBudget
from app.assistant.memory.focus import Focus
from app.assistant.memory.history import TOOLS_USED
from app.assistant.refs import ObjectRef
from app.assistant.tools.result import ToolResult
from app.assistant.tools.sets.toolset import WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2
from tests.assistant.support.chat import STOP, THREAD, Chat, Collide
from tests.support.fakes import answer_json, tool_call

REQ11 = ObjectRef("request", 11)
REQ12 = ObjectRef("request", 12)
TH1 = ObjectRef("theme", 1)
FB101 = ObjectRef("feedback", 101)
FB12 = ObjectRef("feedback", 12)


class FocusChat(Chat):
    """`Chat` with a budget of the test's choosing, and the focus of the thread at hand."""

    def __init__(self, *script: Any, budget: ContextBudget | None = None, **kw: Any) -> None:
        super().__init__(*script, **kw)
        self.budget = budget or ContextBudget()

    def context(self) -> AssistantContext:
        return replace(super().context(), budget=self.budget)

    def focus(self) -> Focus:
        return asyncio.run(read_focus(self.saver, THREAD))

    def set_focus(self, primary: ObjectRef | None, *working: ObjectRef) -> Focus:
        return asyncio.run(write_focus(self.context(), THREAD, primary, working))

    def prefetched(self, turn_events: list[dict[str, Any]]) -> list[str]:
        return [
            r for e in turn_events if e["type"] == "tool_call" and e.get("auto") for r in e["args"]["refs"]
        ]

    def turn_events(self, turn: int) -> list[dict[str, Any]]:
        """The events of one turn (1-based), from its `user` event to the next."""
        starts = [i for i, e in enumerate(self.events) if e["type"] == "user"] + [len(self.events)]
        return self.events[starts[turn - 1] : starts[turn]]

    def stats(self, run_id: int) -> dict[str, Any]:
        return self.runs.runs[run_id]["stats"]


def page(page_name: str, kind: str | None = None, ident: int | None = None) -> PageContext:
    selection = None if kind is None else {"type": kind, "id": ident}
    return PageContext.model_validate({"page": page_name, "selection": selection})


# ── The focus is state, set by code, kept by the checkpoint ─────────────────────────────────────────


def test_what_the_po_named_is_the_focus_and_celle_ci_reads_it_again_next_turn() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) n'est pas dans Plane."),
    )
    chat.ask("Où en est la demande 11 ?")
    focus = chat.focus()
    assert focus.primary == REQ11
    assert focus.card(REQ11).label == "Export Gantt PDF"

    chat.ask("Celle-ci est-elle dans Plane ?")

    assert chat.prefetched(chat.turn_events(2)) == [str(REQ11)]  # resolved by code, read before the model
    block = chat.block_seen(2, "focus")
    assert block.startswith(f"sujet : {REQ11} (demande) « Export Gantt PDF »")
    assert f"« celle-ci » → {REQ11}" in block
    assert chat.answers()[1]["fallback"] is False


def test_the_others_are_the_last_list_without_the_subject() -> None:
    chat = FocusChat(
        tool_call("list_items", type="request", sort="rank", limit=2),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) puis [SSO SAML](REQ-12)."),
        STOP,
        answer_json("[SSO SAML](REQ-12) suit."),
    )
    chat.ask("Quel est le top 2 ?")
    assert chat.focus().working_set[:2] == (REQ11, REQ12)
    chat.ask("Où en est la demande 11, et les autres ?")

    block = chat.block_seen(3, "focus")
    assert f"sujet : {REQ11}" in block and f"« les autres » → {REQ12}" in block
    assert chat.prefetched(chat.turn_events(2)) == [str(REQ11)]  # « les autres » is said, not fetched


def test_a_page_change_mid_thread_points_celui_ci_at_the_new_selection_and_keeps_the_subject() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        STOP,
        answer_json("Le thème [Export Gantt en PDF](TH-1) monte : 6 contre 2."),
    )
    chat.ask("Où en est la demande 11 ?", page("priorisation", "request", 12))
    chat.ask("Pourquoi celui-ci monte ?", page("insights", "theme", 1))

    assert chat.prefetched(chat.turn_events(2)) == [str(TH1)]
    assert chat.focus().primary == REQ11  # pointing reads the object; only the PO makes a subject


def test_a_selection_that_does_not_fit_the_word_leaves_it_to_the_subject() -> None:
    chat = FocusChat(
        STOP,
        answer_json("Le retour [#101](FB-101) parle du Gantt."),
        STOP,
        answer_json("Le retour [#101](FB-101) vient d'un e-mail."),
    )
    on_screen = page("priorisation", "request", 12)  # « celui-ci » is a feedback or a theme, not a request
    chat.ask("Que dit le retour 101 ?", on_screen)
    chat.ask("Et celui-ci, il vient d'où ?", on_screen)

    assert chat.prefetched(chat.turn_events(2)) == [str(FB101)]


# ── « celle-ci »: a key in the message, then the object on screen, then the subject ──────────────────


def test_celle_ci_with_a_key_in_the_message_reads_the_key_only() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        STOP,
        answer_json("[SSO SAML](REQ-12) est 2e."),
    )
    chat.ask("Où en est la demande 11 ?")
    chat.ask("REQ-12 : celle-ci est-elle dans Plane ?", page("priorisation", "request", 11))

    assert chat.prefetched(chat.turn_events(2)) == ["REQ-12"]
    assert chat.focus().primary == REQ12  # a key the PO wrote is their choice of subject


def test_celle_ci_reads_the_object_on_screen_before_the_subject() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        STOP,
        answer_json("[SSO SAML](REQ-12) est 2e."),
    )
    chat.ask("Où en est la demande 11 ?")
    chat.ask("Celle-ci est-elle dans Plane ?", page("priorisation", "request", 12))

    assert chat.prefetched(chat.turn_events(2)) == ["REQ-12"]
    assert f"« celle-ci » → {REQ12}" in chat.block_seen(2, "focus")
    assert chat.focus().primary == REQ11


def test_celle_ci_with_nothing_on_screen_reads_the_subject() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) n'est pas dans Plane."),
    )
    chat.ask("Où en est la demande 11 ?", page("priorisation"))
    chat.ask("Celle-ci est-elle dans Plane ?", page("priorisation"))

    assert chat.prefetched(chat.turn_events(2)) == ["REQ-11"]


def test_on_a_new_thread_the_selection_is_a_hint_not_the_subject() -> None:
    chat = FocusChat(STOP, STOP, answer_json("Bonjour."))
    chat.ask("Bonjour", page("priorisation", "request", 12))

    assert chat.focus().primary is None
    assert "sélection à l'écran : demande REQ-12" in chat.screen_seen(0)
    assert not [e for e in chat.events if e["type"] == "tool_call"]


def test_an_object_the_model_fetched_never_becomes_the_subject() -> None:
    chat = FocusChat(tool_call("get_items", refs=["TH-1"]), STOP, answer_json("Le thème monte."))
    chat.ask("Qu'est-ce qui monte le plus ?")
    assert chat.focus().primary is None and not chat.focus().holds(TH1)


def test_a_list_the_model_fetched_is_the_working_set_never_the_subject() -> None:
    chat = FocusChat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        tool_call("list_items", type="request", sort="rank", limit=2),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) puis [SSO SAML](REQ-12)."),
    )
    chat.ask("Où en est la demande 11 ?")
    chat.ask("Et le top 2 ?")

    focus = chat.focus()
    assert focus.primary == REQ11 and focus.working_set == (REQ11, REQ12)


def test_an_object_fetched_after_customer_words_never_enters_the_focus() -> None:
    """Rule 11: the search read quotes; the model's next fetch may have been chosen by one of them."""
    chat = FocusChat(
        tool_call("search", scope="feedback", query="Gantt"),
        tool_call("get_items", refs=["REQ-12"]),
        STOP,
        answer_json("Voir [#101](FB-101)."),
    )
    chat.ask("Quels retours sur le Gantt ?")

    focus = chat.focus()
    assert focus.primary is None
    assert focus.working_set == (FB101, ObjectRef("feedback", 102), ObjectRef("feedback", 208))
    assert not focus.holds(REQ12)


# ── The PO sees and edits it ────────────────────────────────────────────────────────────────────────


def test_removing_the_subject_changes_the_next_turn_s_context() -> None:
    chat = FocusChat(STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."))
    chat.ask("Où en est la demande 11 ?")
    assert chat.set_focus(None) == Focus()

    chat.ask("Celle-ci est-elle dans Plane ?")

    assert chat.prefetched(chat.turn_events(2)) == []
    # nothing left to point at: code asks which, with no model call (T9.8); before, the model asked
    asked = chat.answers()[-1]
    assert asked["clarify"] is True and asked["text"].startswith("Laquelle ?")
    assert len(chat.model.seen) == 2


def test_an_object_the_po_adds_is_checked_carded_and_citable() -> None:
    chat = FocusChat(STOP, STOP, answer_json("Le thème [Export Gantt en PDF](TH-1) est au focus."))
    focus = chat.set_focus(TH1, REQ11)  # before the thread's first message
    assert focus.card(TH1).label == "Export Gantt en PDF"
    assert focus.card(REQ11).label == "Export Gantt PDF"

    chat.ask("Bonjour, on en est où ?")

    assert chat.focus().refs() == (TH1, REQ11)
    assert f"sujet : {TH1} (thème) « Export Gantt en PDF »" in chat.block_seen(0, "focus")
    assert chat.answers()[0]["fallback"] is False  # theme 1 is citable: the PO put it in the focus


def test_an_object_that_does_not_exist_is_refused_in_french() -> None:
    chat = FocusChat()
    with pytest.raises(FocusError, match=r"la demande REQ-999 n.existe pas"):
        chat.set_focus(ObjectRef("request", 999))


# ── With the typed keys (ADR-060): a bare number, a question code asks, a proposal ─────────────────


def test_a_bare_number_is_settled_by_the_focus_before_the_whole_thread() -> None:
    """FB-12 and REQ-12 were both shown in the thread; the conversation is now about REQ-12: « #12 » is it."""
    chat = FocusChat(
        *(STOP, answer_json("Je regarde.")),
        *(STOP, answer_json("Je regarde.")),
        *(STOP, answer_json("[SSO SAML](REQ-12) est 2e.")),
        data=Collide(),
    )
    chat.ask("Que dit le retour 12 ?")
    chat.ask("Et la demande 12 ?")
    assert chat.focus().primary == REQ12 and not chat.focus().holds(FB12)

    chat.ask("Et le #12, il est classé ?")

    assert chat.prefetched(chat.turn_events(3)) == ["REQ-12"]  # no question asked: the focus settled it


def test_a_question_code_asks_leaves_the_focus_as_it_was() -> None:
    # a theme, not a request: a request's priority names the plan's cut-line neighbours (REQ-12 among them),
    # and a number the thread has shown is settled without a question (ADR-099)
    chat = FocusChat(STOP, answer_json("[Export Gantt en PDF](TH-1) monte."), data=Collide())
    chat.ask("Où en est le thème 1 ?")
    before = chat.focus()

    chat.ask("c'est quoi le 12 ?")  # FB-12 or REQ-12, neither in the conversation: code asks

    assert chat.answers()[-1]["clarify"] is True
    assert chat.focus() == before


def test_a_rename_proposal_has_its_target_for_subject() -> None:
    tool = WRITE_TOOLS["propose_rename"]
    args = tool.spec.args.model_validate({"ref": "TH-1", "title": "Exports"})
    assert tool.subjects(args, ToolResult(data={})) == [TH1]


# ── The budget: the volatile blocks last, every call reported, the limits held ──────────────────────


def _first(messages: list[BaseMessage]) -> str:
    return str(messages[0].content)


def test_the_instructions_stay_byte_for_byte_the_same_while_screen_and_focus_change() -> None:
    chat = FocusChat(STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."), STOP, STOP, answer_json("Ok."))
    chat.ask("Où en est la demande 11 ?", page("priorisation", "request", 12))
    chat.ask("Et les thèmes ?", page("insights", "theme", 1))

    calls = chat.model.seen
    assert _first(calls[0]) == _first(calls[2])  # the prompt cache keeps the instructions
    asked = str(calls[2][1].content)  # history keeps the question and what was read, not its blocks
    assert asked.split(TOOLS_USED)[0] == "Où en est la demande 11 ?" and "<focus>" not in asked


def test_each_call_reports_its_tokens_per_block_in_the_run_s_stats() -> None:
    chat = FocusChat(
        tool_call("list_items", type="request", sort="rank", limit=2),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
    )
    outcome = chat.ask("Quel est le top 2 ?", page("priorisation", "request", 12))

    stats = chat.stats(outcome.run_id)
    assert [c["call"] for c in stats["context"]] == ["agent", "agent", "answer"]
    first, second, answering = stats["context"]
    assert list(first["blocks"]) == list(BLOCKS)
    assert first["blocks"]["tools"] == V2.tokens(False) and answering["blocks"]["tools"] == 0
    assert first["blocks"]["results"] == 0 < second["blocks"]["results"]
    assert first["blocks"]["screen"] > 0 and first["blocks"]["focus"] > 0
    assert all(c["total"] == sum(c["blocks"].values()) for c in stats["context"])
    assert stats["focus"] == {
        "primary": None,  # the selection is a hint, never the subject by itself
        "working_set": [{"type": "request", "id": 11}, {"type": "request", "id": 12}],
        "skill": None,
        "pinned": False,
    }


def test_the_oldest_results_of_a_turn_become_their_keys_when_even_abridged_they_do_not_fit() -> None:
    """Past the abridged form (ADR-072, `tests/assistant/answers/test_citations.py`), a result is its keys,
    under a note that says its figures are gone (never « déjà lu plus haut »: the model may never have seen
    it)."""
    chat = FocusChat(
        tool_call("list_items", type="theme"),
        tool_call("list_items", type="request", sort="rank", limit=2),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) est 1re."),
        budget=ContextBudget(results=10),
    )
    outcome = chat.ask("Les thèmes, puis le classement ?")

    answering = chat.stats(outcome.run_id)["context"][-1]
    assert answering["cut"] == {"results": 1}
    sent = str(chat.model.seen[-1][-1].content)
    assert "résultat réduit à ses clés pour tenir le budget de contexte" in sent  # the themes: their keys
    assert '"position": 1' in sent  # the ranking whole


def test_the_oldest_exchanges_are_left_out_over_the_history_budget() -> None:
    long = "x" * 400
    chat = FocusChat(
        *(STOP, STOP, answer_json(f"Premier : {long}")),  # a turn without a tool is nudged once
        *(STOP, STOP, answer_json(f"Deuxième : {long}")),
        *(STOP, STOP, answer_json("Troisième.")),
        budget=ContextBudget(history=150),
    )
    chat.ask("Bonjour")
    chat.ask("Et ensuite ?")
    outcome = chat.ask("Et enfin ?")

    agent = chat.stats(outcome.run_id)["context"][0]
    assert agent["cut"] == {"history": 1}
    assert "Premier" not in repr(chat.model.seen[-1]) and "Deuxième" in repr(chat.model.seen[-1])


def test_the_window_from_the_settings_applies_when_the_model_declares_none() -> None:
    """ADR-061: the chosen model's own window first; a model the catalog says nothing of runs in
    `CONTEXT_WINDOW`'s, reported per call and in the turn's usage."""
    chat = FocusChat(STOP, STOP, answer_json("Bonjour."), budget=ContextBudget(window=48_000), window=None)
    outcome = chat.ask("Bonjour")

    calls = chat.stats(outcome.run_id)["context"]
    assert {(c["window"], c["window_source"]) for c in calls} == {(48_000, "settings")}
    assert all(c["total"] <= c["room"] for c in calls)
    usage = next(e for e in chat.events if e["type"] == "usage")
    assert usage["context_window"] == 48_000
