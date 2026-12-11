"""The tools a turn binds follow the router's read (rev 2 layer 3, ADR-112 amended, `graph/binding.py`).

Offline, through the real graph on the scripted chat model, with the router on, writes on and the real
proposals on an in-memory store: a question's agent calls carry the read tools only, a change's the write
tools too, a read that does not hold both; the run records what was bound; a question's `tools` block weighs
less; and a change the router misread as a question changes nothing and is answered honestly.
"""

import json
from dataclasses import replace
from typing import Any, cast

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.answers.fallback import NOTHING_CHANGED
from app.assistant.answers.promises import UNBACKED
from app.assistant.graph.binding import bound_tools
from app.assistant.graph.read_intent import CHANGE_NOTE, QUESTION_NOTE
from app.assistant.graph.state import AssistantContext
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS, tool_tokens
from app.assistant.tools.sets.v2 import V2
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from app.domain.changes import Naming, Target
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

WRITES = frozenset({*WRITE_TOOLS, *SKILL_TOOLS})
RENAME = "Renomme la demande 34 en « Export PDF et PNG »"  # invented: never the seed's
QUESTION = "Combien de retours parlent de la demande 34 ?"
OFFER = (
    "Je n'ai encore rien changé : je peux vous proposer de renommer [la demande](REQ-34), dites-moi de le "
    "faire."
)
CLAIM = "C'est fait : j'ai renommé [la demande](REQ-34)."


def intent_json(kind: str, confidence: str = "high", action: str | None = None) -> AIMessage:
    """The router's structured answer, as the provider's json_schema output sends it; `action`: a change's
    (rev 2 L6.2)."""
    body = {"kind": kind, "confidence": confidence, "simulation": None, "about": None, "action": action}
    return AIMessage(json.dumps(body))


def announcing(text: str, *kinds: str) -> AIMessage:
    """A scripted answer that announces `kinds` (`changes_announced`)."""
    body = {"reponse": text, "refs": [], "changes_announced": list(kinds)}
    return AIMessage(json.dumps(body, ensure_ascii=False))


class RoutedChat(Chat):
    """René as the product runs him with writes on: the router (`ASSISTANT_INTENT`), the proposals
    (`ASSISTANT_WRITES`) on the real service over an in-memory store."""

    def __init__(self, *script: Any) -> None:
        super().__init__(*script)
        named = {Target("request", 34): Naming("Export PDF du Gantt")}
        self.store = MemoryChangeStore(named, threads=[THREAD])
        changes = ChangesContext(changes=Changes(self.store), checkpointer=InMemorySaver())
        self.proposals = ChatProposals(changes)

    def context(self) -> AssistantContext:
        tools = ToolEnv(data=self.data, drafts=self.drafts, changes=self.proposals)
        return replace(super().context(), intent=True, writes=True, tools=tools)

    def offered(self) -> list[list[str]]:
        """The tools each agent call bound, in order."""
        return [[t["function"]["name"] for t in tools] for tools in self.model.tools]

    def stats(self, run_id: int) -> dict[str, Any]:
        return cast(dict[str, Any], self.runs.runs[run_id]["stats"])

    def agent_tools_block(self, run_id: int) -> int:
        """The budget's `tools` block of the turn's first agent call (ADR-061)."""
        first = next(c for c in self.stats(run_id)["context"] if c["call"] == "agent")
        return int(first["blocks"]["tools"])


# ── What each read binds ──────────────────────────────────────────────────────────────────────────────


def test_a_question_s_agent_call_carries_no_write_tool_and_the_run_says_so() -> None:
    chat = RoutedChat(intent_json("question"), STOP, answer_json("Deux retours en parlent."))  # 34 prefetched
    outcome = chat.ask(QUESTION)

    assert all(tools == list(V2.reads) for tools in chat.offered())
    assert chat.stats(outcome.run_id)["bound"] == {"scope": "reads", "tools": list(V2.reads)}
    assert QUESTION_NOTE in chat.screen_seen(1)  # writes on, none bound: René may still offer one


def test_a_change_s_agent_call_carries_the_base_proposals_and_proposes() -> None:
    chat = RoutedChat(
        intent_json("change"),
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,
        announcing("Je propose de renommer [la demande](REQ-34) : à vous de décider.", "proposition"),
    )
    outcome = chat.ask(RENAME)

    assert chat.offered()[0] == [*V2.reads, *WRITE_TOOLS]
    bound = {"scope": "reads+writes", "tools": [*V2.reads, *WRITE_TOOLS]}
    assert chat.stats(outcome.run_id)["bound"] == bound
    assert CHANGE_NOTE.format(outils=", ".join(WRITE_TOOLS)) in chat.screen_seen(1)
    assert QUESTION_NOTE not in chat.screen_seen(1)
    assert len(chat.store.tables.proposals) == 1  # the card is written, waiting for the PO


def test_a_low_confidence_read_binds_everything_as_before() -> None:
    """Never strand the PO: a read that does not hold leaves every tool there."""
    chat = RoutedChat(intent_json("question", "low"), STOP, answer_json("Deux retours en parlent."))
    outcome = chat.ask(QUESTION)

    assert chat.offered()[0] == [*V2.reads, *WRITE_TOOLS]
    assert chat.stats(outcome.run_id)["bound"]["scope"] == "reads+writes"
    assert QUESTION_NOTE not in chat.screen_seen(1)


def test_a_read_refused_twice_binds_everything_as_before() -> None:
    chat = RoutedChat(AIMessage("pas du JSON"), AIMessage("toujours pas"), STOP, answer_json("Voilà."))
    outcome = chat.ask(QUESTION)

    assert chat.stats(outcome.run_id)["intent"]["fallback"] == "the read was refused twice"
    assert chat.offered()[0] == [*V2.reads, *WRITE_TOOLS]


def test_inside_a_skill_a_question_binds_the_skill_s_read_tools_only() -> None:
    organiser = SKILLS["organiser"]
    chat = RoutedChat(intent_json("question"), STOP, STOP, answer_json("Voici les demandes proches."))
    outcome = chat.ask("/organiser quelles demandes se ressemblent ?")

    reads = [t for t in organiser.tools if t in V2.reads]
    assert chat.offered()[0] == reads and not set(chat.offered()[0]) & WRITES
    assert chat.stats(outcome.run_id)["bound"] == {"scope": "reads", "tools": reads}


def test_a_question_turn_s_tools_block_is_smaller_than_a_change_turn_s() -> None:
    """The budget (ADR-061): a question no longer sends the write tools' schemas."""
    asked = RoutedChat(intent_json("question"), STOP, answer_json("Deux retours en parlent."))
    question = asked.agent_tools_block(asked.ask(QUESTION).run_id)
    changed = RoutedChat(intent_json("change"), STOP, answer_json(OFFER))
    change = changed.agent_tools_block(changed.ask(RENAME).run_id)

    assert question == tool_tokens(bound_tools(V2, True, None, "reads")) == V2.tokens(False)
    assert change == V2.tokens(True)
    assert question < change


# ── A change the router misread as a question ─────────────────────────────────────────────────────────


def test_a_misread_change_writes_nothing_and_rene_offers_it_honestly() -> None:
    """The model reaches for the rename it does not have: code refuses the unknown tool, nothing is written,
    and René says what is true, with the offer (« dites-moi de le faire »)."""
    chat = RoutedChat(
        intent_json("question"),
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,  # the request she named is prefetched: no reminder
        announcing(OFFER),
    )
    outcome = chat.ask(RENAME)

    assert all(not set(tools) & WRITES for tools in chat.offered())
    (refused,) = chat.stats(outcome.run_id)["refused_calls"]
    assert refused["name"] == "propose_rename" and refused["error"].startswith("outil inconnu")
    assert [e["name"] for e in chat.events if e["type"] == "tool_call"] == ["get_items"]  # the prefetch alone
    assert chat.store.tables.proposals == {}
    assert QUESTION_NOTE in chat.screen_seen(-1)  # the answer call reads it too
    (said,) = chat.answers()
    assert (said["text"], said["fallback"]) == (OFFER, False)


def test_a_misread_change_never_ends_on_c_est_fait() -> None:
    """The answer announces a change no tool made: refused, retried, then code's own line, the offer."""
    chat = RoutedChat(
        intent_json("question"), STOP, announcing(CLAIM, "proposition"), announcing(CLAIM, "proposition")
    )
    chat.ask(RENAME)

    (said,) = chat.answers()
    assert (said["text"], said["fallback"]) == (NOTHING_CHANGED, True)
    assert said["refused"][0] == UNBACKED["proposition"]
    assert chat.store.tables.proposals == {}


def test_her_go_after_the_offer_is_read_as_the_change_and_binds_the_proposals() -> None:
    chat = RoutedChat(
        intent_json("question"),
        STOP,
        announcing(OFFER),
        intent_json("change"),
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,
        announcing("Je propose de renommer [la demande](REQ-34) : à vous de décider.", "proposition"),
    )
    chat.ask(RENAME)
    outcome = chat.ask("Oui, fais-le.")

    assert chat.stats(outcome.run_id)["bound"]["scope"] == "reads+writes"
    assert len(chat.store.tables.proposals) == 1
