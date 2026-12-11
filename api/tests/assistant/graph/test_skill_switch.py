"""René loads a skill on a clear action, stays in a pinned one, and says so in a line code writes (rev 2 L6.2,
L6.4, L6.5), offline through the real graph on the scripted chat model, the router on and writes on.

What a test checks: the skill the thread is in after the message, the `skill` event on the stream and its
entry in the thread, the tools the agent call bound, the note the model read, and that René's line never
enters the transcript as a message (rule 3, ADR-112). The shipped analysis skill and a skill that ships
nowhere (`support/skills.py`) prove the mechanism is generic.
"""

import asyncio
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.checkpoint import read_entries, read_focus, write_skill
from app.assistant.graph.build import compiled, thread_config
from app.assistant.memory.focus import Focus
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.sets.toolset import WRITE_TOOLS
from app.assistant.tools.sets.v2 import V2
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from app.domain.changes import Naming, Target
from tests.assistant.graph.test_tools_per_intent import RoutedChat, announcing, intent_json
from tests.assistant.support.chat import STOP, THREAD
from tests.assistant.support.skills import shipped, unshipped_skill
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

ANALYSE = "analyse FB-101 stp"  # invented: never the seed's
RENAME = "Renomme REQ-11 en « Export PDF et PNG »"


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


class SwitchChat(RoutedChat):
    """René with the router and the proposals on; request 11 has a name a rename can change."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        self.store = MemoryChangeStore({Target("request", 11): Naming("Export Gantt PDF")}, threads=[THREAD])
        changes = ChangesContext(changes=Changes(self.store), checkpointer=InMemorySaver())
        self.proposals = ChatProposals(changes)

    def focus(self) -> Focus:
        return run(read_focus(self.saver, THREAD))

    def skill_events(self) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == "skill"]

    def skill_entries(self) -> list[dict[str, Any]]:
        return [e for e in run(read_entries(self.saver, THREAD)) if e["kind"] == "skill"]

    def start_in(self, skill: str, *, pinned: bool) -> None:
        """The thread in `skill` before the PO's message, as the skill chip leaves it."""
        run(write_skill(self.context(), THREAD, skill, pinned=pinned))

    def said_by_the_model_or_code(self) -> list[str]:
        """Every AIMessage text of the transcript: René's answers and code's own (never a switch line)."""
        state = run(compiled(self.saver).aget_state(thread_config(THREAD)))
        return [str(m.content) for m in state.values["messages"] if isinstance(m, AIMessage)]


def test_analyse_fb_n_loads_the_analysis_and_rene_says_so_in_code_s_line() -> None:
    chat = SwitchChat(intent_json("change"), STOP, answer_json("Je regarde ce retour avec vous."))
    chat.ask(ANALYSE)

    assert (chat.focus().skill, chat.focus().pinned) == ("analyser", False)
    line = "Je passe en mode Analyse."
    assert chat.skill_events() == [
        {"type": "skill", "name": "analyser", "pinned": False, "by": "rene", "reason": "auto", "line": line}
    ]
    assert chat.kinds().index("skill") < chat.kinds().index("answer")  # said before René answers
    [entry] = chat.skill_entries()
    assert (entry["turn"], entry["by"], entry["line"]) == (1, "rene", line)
    # the skill leads this very turn: its tools and the base proposals, its method in the instructions
    assert chat.offered()[0] == list(V2.bound(True, SKILLS["analyser"].tools))
    assert "« Analyser les retours » (/analyser, version 3)" in chat.system_seen(1)
    assert "le code a chargé la compétence « Analyser les retours »" in chat.screen_seen(1)
    # never an AIMessage, never the model's words: only code's note in the screen block
    assert all(line not in said for said in chat.said_by_the_model_or_code())


def test_a_question_loads_nothing() -> None:
    chat = SwitchChat(intent_json("question"), STOP, answer_json("Il parle de l'export."))
    chat.ask("que dit FB-101 exactement ?")

    assert chat.focus().skill is None and chat.skill_events() == [] and chat.skill_entries() == []


def test_nothing_loads_while_the_intent_is_unclear() -> None:
    chat = SwitchChat(intent_json("change", "low"), STOP, answer_json("Que voulez-vous faire de ce retour ?"))
    chat.ask(ANALYSE)

    assert chat.focus().skill is None and chat.skill_events() == []


def test_a_change_on_several_kinds_of_objects_loads_nothing() -> None:
    """« range le besoin de FB-101 dans REQ-11 »: a base action (place), no skill's own."""
    chat = SwitchChat(intent_json("change"), STOP, answer_json("Je peux vous le proposer."))
    chat.ask("range le besoin de FB-101 dans REQ-11")

    assert chat.focus().skill is None and chat.skill_events() == []


def test_a_skill_that_ships_nowhere_loads_on_its_own_trigger() -> None:
    with shipped(unshipped_skill()):
        chat = SwitchChat(
            intent_json("change"),
            tool_call("propose_rename", ref="REQ-11", title="Export PDF et PNG"),
            STOP,
            announcing("Je propose de renommer [la demande](REQ-11) : à vous de décider.", "proposition"),
        )
        chat.ask(RENAME)

        assert chat.focus().skill == "story"
        assert chat.skill_events()[0]["line"] == "Je passe en mode Story."
        assert chat.offered()[0] == ["get_items", *WRITE_TOOLS]  # its list, then the base proposals
    assert len(chat.store.tables.proposals) == 1  # the base action ran in it


def test_pinned_rene_does_not_switch_the_base_action_still_runs_and_his_line_says_he_stays() -> None:
    with shipped(unshipped_skill()):  # the rename would load « story »; the PO pinned « Organiser »
        chat = SwitchChat(
            intent_json("change"),
            tool_call("propose_rename", ref="REQ-11", title="Export PDF et PNG"),
            STOP,
            announcing("Je propose de renommer [la demande](REQ-11) : à vous de décider.", "proposition"),
        )
        chat.start_in("organiser", pinned=True)
        chat.ask(RENAME)

    assert (chat.focus().skill, chat.focus().pinned) == ("organiser", True)  # no switch
    stay = "Je reste en Organisation (épinglée)."
    assert chat.skill_events() == [
        {"type": "skill", "name": "organiser", "pinned": True, "by": "rene", "reason": "auto", "line": stay}
    ]
    assert chat.offered()[0] == list(V2.bound(True, SKILLS["organiser"].tools))  # the base proposals too
    assert len(chat.store.tables.proposals) == 1  # never refuses work: the rename is proposed
    assert "épinglée par la PO" in chat.screen_seen(1)
    assert all(stay not in said for said in chat.said_by_the_model_or_code())


def test_unpinned_rene_switches_from_the_skill_the_po_started() -> None:
    chat = SwitchChat(intent_json("change"), STOP, answer_json("Je regarde ce retour avec vous."))
    chat.start_in("organiser", pinned=False)
    chat.ask(ANALYSE)

    assert chat.focus().skill == "analyser"
    assert [e["line"] for e in chat.skill_events()] == ["Je passe en mode Analyse."]


def test_the_po_s_command_starts_a_skill_even_over_a_pin_and_has_no_line() -> None:
    chat = SwitchChat(intent_json("question"), STOP, STOP, answer_json("Voici le point."))
    chat.start_in("organiser", pinned=True)
    chat.ask("/point")

    assert (chat.focus().skill, chat.focus().pinned) == ("point", False)
    assert chat.skill_events() == [
        {"type": "skill", "name": "point", "pinned": False, "by": "po", "reason": "start", "line": None}
    ]
