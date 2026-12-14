"""René loads a skill on a clear action (rev 2 L6.2); the change is a `skill` event the composer's chip
follows, never a line in the thread (ADR-127 (1), René logic 2; the pin is gone), offline through the real
graph on the scripted chat model, the router on and writes on. The router names the action (`actions.py`);
the analysis's own load, which opens the guided session, is tested in `guided/test_skill_load.py`.

What a test checks: the skill the thread is in after the message, the `skill` event on the stream and its
entry in the thread (no `line`), the tools the agent call bound, the note the model read, and that no switch
line enters the transcript (rule 3, ADR-112). The shipped analysis skill and a skill that ships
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
from tests.assistant.support.proposing import change_world
from tests.assistant.support.skills import shipped, unshipped_skill
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

NOT_A_REQUEST = "REQ-11 c'est pas une demande, supprime la"  # invented: never the seed's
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

    def start_in(self, skill: str) -> None:
        """The thread in `skill` before the PO's message, as the skill chip leaves it."""
        run(write_skill(self.context(), THREAD, skill))

    def said_by_the_model_or_code(self) -> list[str]:
        """Every AIMessage text of the transcript: René's answers and code's own (never a switch line)."""
        state = run(compiled(self.saver).aget_state(thread_config(THREAD)))
        return [str(m.content) for m in state.values["messages"] if isinstance(m, AIMessage)]


def test_an_organise_action_loads_the_organiser_and_the_chip_follows_with_no_line() -> None:
    chat = SwitchChat(intent_json("change", action="delete_request"), STOP, answer_json("Je regarde REQ-11."))
    chat.ask(NOT_A_REQUEST)

    assert chat.focus().skill == "organiser"
    assert chat.skill_events() == [
        {"type": "skill", "name": "organiser", "by": "rene", "reason": "auto", "left": None}
    ]
    assert chat.kinds().index("skill") < chat.kinds().index("answer")  # the chip follows before René answers
    [entry] = chat.skill_entries()
    assert (entry["turn"], entry["by"], "line" in entry) == (1, "rene", False)
    # the skill leads this very turn: its tools and the base proposals, its method in the instructions
    assert chat.offered()[0] == list(V2.bound(True, SKILLS["organiser"].tools))
    assert (
        f"« Organiser les demandes » (/organiser, version {SKILLS['organiser'].version})"
        in chat.system_seen(1)
    )
    assert "le code a chargé la compétence « Organiser les demandes »" in chat.screen_seen(1)
    # never an AIMessage, never the model's words: only code's note in the screen block
    assert all("mode Organisation" not in said for said in chat.said_by_the_model_or_code())


def test_a_question_loads_nothing() -> None:
    chat = SwitchChat(intent_json("question"), STOP, answer_json("Il parle de l'export."))
    chat.ask("que dit FB-101 exactement ?")

    assert chat.focus().skill is None and chat.skill_events() == [] and chat.skill_entries() == []


def test_nothing_loads_on_a_read_that_does_not_hold_or_an_unclear_action() -> None:
    for read in (
        intent_json("change", "low", action="delete_request"),
        intent_json("change", action="unclear"),
    ):
        chat = SwitchChat(read, STOP, answer_json("Que voulez-vous faire de cette demande ?"))
        chat.ask(NOT_A_REQUEST)

        assert chat.focus().skill is None and chat.skill_events() == []


def test_a_change_with_no_action_named_is_unclear_and_loads_nothing() -> None:
    chat = SwitchChat(intent_json("change"), STOP, answer_json("Que voulez-vous faire de cette demande ?"))
    chat.ask(NOT_A_REQUEST)

    assert chat.focus().skill is None and chat.skill_events() == []
    assert next(e for e in chat.events if e["type"] == "intent")["action"] == "unclear"


def test_an_action_whose_objects_do_not_fit_is_kept_as_unclear_and_loads_nothing() -> None:
    """« supprime FB-101 »: a request's deletion read on a feedback; code drops it to `unclear`."""
    chat = SwitchChat(intent_json("change", action="delete_request"), STOP, answer_json("Je ne peux pas."))
    chat.ask("supprime FB-101")

    assert chat.focus().skill is None and chat.skill_events() == []
    assert next(e for e in chat.events if e["type"] == "intent")["action"] == "unclear"


def test_a_base_action_loads_nothing() -> None:
    """« range le besoin de FB-101 dans REQ-11 »: a need placed, no skill's own (`unclear`)."""
    chat = SwitchChat(intent_json("change", action="unclear"), STOP, answer_json("Je peux vous le proposer."))
    chat.ask("range le besoin de FB-101 dans REQ-11")

    assert chat.focus().skill is None and chat.skill_events() == []


def test_a_skill_that_ships_nowhere_loads_on_its_own_action() -> None:
    with shipped(unshipped_skill(extra="loads_on: [rename]\n")):
        chat = SwitchChat(
            intent_json("change", action="rename"),
            tool_call("propose_rename", ref="REQ-11", title="Export PDF et PNG"),
            STOP,
            announcing("Je propose de renommer [la demande](REQ-11) : à vous de décider.", "proposition"),
        )
        chat.ask(RENAME)

        assert chat.focus().skill == "story"
        assert chat.skill_events()[0]["name"] == "story" and "line" not in chat.skill_events()[0]
        assert chat.offered()[0] == ["get_items", *WRITE_TOOLS]  # its list, then the base proposals
    assert len(chat.store.tables.proposals) == 1  # the base action ran in it


def test_rene_switches_from_the_skill_the_po_started_and_names_the_one_he_left() -> None:
    chat = SwitchChat(intent_json("change", action="delete_request"), STOP, answer_json("Je regarde REQ-11."))
    chat.start_in("point")
    chat.ask(NOT_A_REQUEST)

    assert chat.focus().skill == "organiser"
    [event] = chat.skill_events()
    assert (event["name"], event["left"]) == ("organiser", "point")
    assert chat.skill_entries()[0]["left"] == "point"  # the thread keeps it for a reload


def test_the_po_s_command_starts_a_skill_with_no_line() -> None:
    chat = SwitchChat(STOP, STOP, answer_json("Voici le point."))  # a bare command: code reads a question
    chat.start_in("organiser")
    chat.ask("/point")

    assert chat.focus().skill == "point"
    assert chat.skill_events() == [
        {"type": "skill", "name": "point", "by": "po", "reason": "start", "left": None}
    ]


# ── No skill fences an ask (owner, 2026-12-14): a need corrected, a bug decided ─────────────────────────────


class WorldChat(SwitchChat):
    """The proposals' world (`support/proposing.py`): REQ-14 a bug, FB-102 a feedback with two needs."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        self.store = change_world()
        self.proposals = ChatProposals(
            ChangesContext(changes=Changes(self.store), checkpointer=InMemorySaver())
        )

    def proposed(self) -> list[str]:
        """The operations of the proposals the turn wrote, each waiting for the PO's card."""
        return [row.operation for row in self.store.tables.proposals.values()]


def test_a_bug_s_status_asked_loads_the_organiser_and_rene_proposes_it_on_a_card() -> None:
    """Before read_intent v10 « on ne le corrigera pas » was `unclear`: no skill loaded and
    `propose_bug_change` (the organiser's) was out of reach."""
    chat = WorldChat(
        intent_json("change", action="change_bug"),
        tool_call(
            "propose_bug_change", request="REQ-14", op="status", status="wont_fix", note="Limite connue"
        ),
        STOP,
        announcing("Je propose de classer [le bug](REQ-14) en « ne sera pas corrigé ».", "proposition"),
    )
    chat.ask("REQ-14 on ne le corrigera pas, c'est une limite connue")

    assert chat.focus().skill == "organiser"
    assert chat.skill_events()[0]["reason"] == "auto"
    assert "propose_bug_change" in chat.offered()[0]
    assert chat.proposed() == ["bug_status"]
    tool = next(e for e in chat.events if e["type"] == "tool_result" and e["name"] == "propose_bug_change")
    assert tool["proposal_id"] is not None and not tool.get("error")  # the card the PO decides


def test_a_need_corrected_with_no_skill_loads_the_organiser_and_rene_proposes_it() -> None:
    chat = WorldChat(
        intent_json("change", action="correct_need"),
        tool_call("propose_need_change", feedback="FB-102", op="delete", besoin=2),
        STOP,
        announcing("Je propose de supprimer ce besoin de [FB-102](FB-102).", "proposition"),
    )
    chat.ask("dans FB-102 le deuxième besoin n'existe pas")

    assert chat.focus().skill == "organiser"
    assert "propose_need_change" in chat.offered()[0]
    assert chat.proposed() == ["delete_need"]


def test_a_need_corrected_during_the_analysis_keeps_the_analysis() -> None:
    """« Analyser les retours » corrects needs itself (its list holds `propose_need_change`): it stays."""
    chat = WorldChat(
        intent_json("change", action="correct_need"),
        tool_call("propose_need_change", feedback="FB-102", op="delete", besoin=2),
        STOP,
        announcing("Je propose de supprimer ce besoin de [FB-102](FB-102).", "proposition"),
    )
    chat.start_in("analyser")
    chat.ask("dans FB-102 le deuxième besoin n'existe pas")

    assert chat.focus().skill == "analyser" and chat.skill_events() == []
    assert "propose_need_change" in chat.offered()[0]
    assert chat.proposed() == ["delete_need"]
