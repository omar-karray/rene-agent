"""René logic 1 (the owner's picks of 2026-12-12), offline: thread 30b9bd48 replayed as a scenario.

Turn 1, the PO asks for a rename: René proposes it with `propose_rename`; code writes the proposal's sentence
first (sent live as a `line` event before the model streams), the model only says why, the card follows. The
PO applies the card between two turns. Turn 2, « ok c'est fait »: the intent reader reads an acknowledgment of
the card just decided; code confirms it from the change log, no tool, no model answer. Turn 3: the focus card
of the renamed theme is read again, so René reads the title it has now. A model text that denies the card or
offers it again is refused, then dropped: the PO reads code's sentence alone. An « ok » with no card decided
goes the normal way.

The proposals are the real service and graph on the in-memory store (`tests/assistant/tools/writes/
test_rename.py`); the readers' world shows the theme's title as that store holds it, so a rename applied there
is what a read returns.
"""

import asyncio
import json
from dataclasses import replace
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.answers.promises import DENIED
from app.assistant.graph.answer import LINE_NOTE
from app.assistant.graph.state import AssistantContext
from app.assistant.tools.live import ChatProposals
from app.changes.graph import ChangesContext
from app.changes.service import Changes, Decision
from app.domain.changes import Naming, Target
from app.screens.catalog import ThemeView
from tests.assistant.support.chat import STOP, THREAD
from tests.assistant.support.world import FakeData
from tests.assistant.tools.writes.test_rename import REQ, Proposals, WritingChat
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

THEME = Target("theme", 1)
BEFORE = "Export Gantt en PDF"  # theme 1's label in the readers' world (`tests/assistant/support/world.py`)
AFTER = "Exports du planning"
ASKED = f"Renomme le thème TH-1 en « {AFTER} »"
LINE = f"Je vous propose de renommer le thème TH-1 « {BEFORE} » en « {AFTER} »."
WHY = "Ce nom dit ce que ses demandes traitent : l'export de tout le planning."
DENYING = "Je n'ai encore rien changé. Souhaitez-vous que je vous le propose ?"
NOTED = f"C'est noté : le thème TH-1 s'appelle bien « {AFTER} »."


def read(kind: str, action: str | None = None) -> AIMessage:
    """The intent reader's structured answer, as the provider's json_schema output sends it."""
    body = {"kind": kind, "confidence": "high", "simulation": None, "about": None, "action": action}
    return AIMessage(json.dumps(body))


class Renamed(FakeData):
    """The readers' world, theme 1's title as the changes store shows it now."""

    def __init__(self, store: MemoryChangeStore) -> None:
        super().__init__()
        self.store = store

    async def themes(self) -> list[ThemeView]:
        shown = self.store.naming(THEME).shown
        return [
            t.model_copy(update={"label": shown}) if t.id == THEME.id else t for t in await super().themes()
        ]


class Proposing(Proposals):
    """The proposals of `test_rename.py`, theme 1 titled as the readers' world shows it."""

    def __init__(self) -> None:
        self.store = MemoryChangeStore(
            {REQ: Naming("Export PDF du Gantt"), THEME: Naming(BEFORE)}, threads=[THREAD]
        )
        self.changes = Changes(self.store)
        self.port = ChatProposals(ChangesContext(changes=self.changes, checkpointer=InMemorySaver()))


class ProposingChat(WritingChat):
    """René as the product runs him: writes on, the intent reader on (`ASSISTANT_INTENT=true`)."""

    def __init__(self, *script: Any) -> None:
        proposals = Proposing()
        super().__init__(*script, proposals=proposals)
        self.data = Renamed(proposals.store)

    def context(self) -> AssistantContext:
        return replace(super().context(), intent=True)

    def apply(self, proposal_id: int) -> None:
        """The PO's « Appliquer » on the card, between two turns."""
        view = asyncio.run(self.proposals.port.decide(proposal_id, Decision(action="apply")))
        assert view.status == "applied"

    def calls(self) -> list[str]:
        """The tool calls the model made (not code's prefetch of an object she named)."""
        return [e["name"] for e in self.events if e["type"] == "tool_call" and not e.get("auto")]


def turn_one(chat: ProposingChat) -> dict[str, Any]:
    chat.ask(ASKED)
    assert chat.calls() == ["propose_rename"]
    (answer,) = chat.answers()
    return answer


def test_the_thread_replayed_code_proposes_the_po_decides_ok_is_confirmed_and_the_title_is_fresh() -> None:
    chat = ProposingChat(
        read("change", "rename"),
        tool_call("propose_rename", ref="TH-1", title=AFTER),
        STOP,
        answer_json(WHY),
        read("acknowledge"),  # turn 2: « ok c'est fait »; nothing else is called
        read("question"),  # turn 3
        STOP,
        STOP,
        answer_json("Le thème est à jour."),
    )

    # Turn 1: code's sentence first, live before the model's tokens; the model's why under it.
    answer = turn_one(chat)
    kinds = chat.kinds()
    assert kinds.index("tool_result") < kinds.index("line") < kinds.index("token")
    (line,) = [e["text"] for e in chat.events if e["type"] == "line"]
    assert line == LINE
    assert answer["text"] == f"{LINE}\n\n{WHY}" and answer["proposed_line"] == LINE
    assert answer["model"] is not None and answer["fallback"] is False
    assert {"type": "theme", "id": 1} in answer["refs"]
    # The answer call was told code's sentence, so the model says only why.
    assert LINE_NOTE.format(line=LINE).split(" : ")[0] in chat.screen_seen(len(chat.model.seen) - 1)

    # Between turns: the PO applies the card.
    chat.apply(1)
    chat.events.clear()
    seen = len(chat.model.seen)

    # Turn 2: « ok c'est fait »: the reader read the decided card; code confirms it, no tool, no model answer.
    chat.ask("ok c'est fait")
    assert len(chat.model.seen) == seen + 1  # the intent read alone
    reading = str(chat.model.seen[seen][-1].content)
    decided = reading[reading.index("<cartes_decidees>") : reading.index("</cartes_decidees>")]
    assert "proposition 1 sur TH-1 : appliquée" in decided and AFTER not in decided  # keys and outcome only
    assert chat.calls() == [] and [e for e in chat.events if e["type"] == "tool_call"] == []
    (noted,) = chat.answers()
    assert noted["text"] == NOTED and noted["noted"] is True
    assert noted["model"] is None and noted["provider"] is None and noted["fallback"] is False
    assert not any(e["type"] == "token" for e in chat.events)

    # Turn 3: the focus card of the renamed theme was read again: René reads its title now, not the old one.
    chat.events.clear()
    chat.ask("Et maintenant, on en est où ?")
    focus = chat.block_seen(len(chat.model.seen) - 1, "focus")
    assert AFTER in focus and BEFORE not in focus
    # read again silently: no chip for it
    assert [e for e in chat.events if e["type"] == "tool_call"] == []


def test_a_model_text_that_denies_the_card_is_refused_then_dropped_for_codes_sentence() -> None:
    chat = ProposingChat(
        read("change", "rename"),
        tool_call("propose_rename", ref="TH-1", title=AFTER),
        STOP,
        answer_json(DENYING),
        answer_json(DENYING),  # the one retry, still denying
    )
    answer = turn_one(chat)
    assert answer["text"] == LINE and answer["proposed_line"] == LINE
    assert answer["model"] is None and answer["fallback"] is False  # code's sentence alone, no question
    assert any(DENIED in r for r in answer["refused"])
    assert {"type": "reset", "reason": "fallback"} in chat.events
    # the retry was fed the reason
    assert DENIED in str(chat.model.seen[-1][-1].content)


def test_a_denial_corrected_on_the_retry_keeps_the_models_why() -> None:
    chat = ProposingChat(
        read("change", "rename"),
        tool_call("propose_rename", ref="TH-1", title=AFTER),
        STOP,
        answer_json(DENYING),
        answer_json(WHY),
    )
    answer = turn_one(chat)
    assert answer["text"] == f"{LINE}\n\n{WHY}" and answer["model"] is not None


def test_a_change_asked_without_its_words_is_told_to_propose_at_once() -> None:
    """Point 7 (thread 30b9bd48): « propose un nom plus descriptif » named no title; the agent held back.
    The change note and the tool's description now say the words are René's to write, in this message."""
    chat = ProposingChat(
        read("change", "rename"),
        tool_call("propose_rename", ref="TH-1", title=AFTER),
        STOP,
        answer_json(WHY),
    )
    chat.ask("tu peux proposer un nom plus descriptif pour TH-1 ?")
    agent_call = chat.model.seen[1]
    note = chat.screen_seen(1)
    assert "même si elle ne donne pas les mots" in note and "ne lui demande pas avant" in note
    bound = {t["function"]["name"]: t["function"]["description"] for t in chat.model.tools[0]}
    assert "le tien, écrit d'après les données" in bound["propose_rename"]
    assert agent_call is not None and chat.calls() == ["propose_rename"]


def test_an_ok_with_no_card_decided_goes_the_normal_way() -> None:
    chat = ProposingChat(
        read("acknowledge"),
        STOP,
        STOP,
        answer_json("Avec plaisir."),
    )
    chat.ask("merci")
    (answer,) = chat.answers()
    assert answer["text"] == "Avec plaisir." and answer.get("noted") is None and answer["model"] is not None


SECOND = "Export PDF et PNG du Gantt"  # the second rename, of REQ-34 (`test_rename.REQ`)


def test_a_typed_oui_is_confirmed_by_code_and_a_second_rename_still_proposes() -> None:
    """Bench session 230 (set C16B, q10 to q13): a rename, then « oui »; the model answered that « oui » with
    « Je n'ai encore rien changé… » (the card it decided was not among the cards an acknowledgment confirms),
    and the next rename imitated it with no tool. The typed « oui » is code's: it decides the card, reads the
    acknowledgment and confirms it from the change log, no model call; the next rename proposes as the
    first."""
    chat = ProposingChat(
        read("change", "rename"),
        tool_call("propose_rename", ref="TH-1", title=AFTER),
        STOP,
        answer_json(WHY),
        # turn 2, « oui »: nothing scripted, no model call
        read("change", "rename"),  # turn 3
        tool_call("propose_rename", ref="REQ-34", title=SECOND),
        STOP,
        answer_json("Ce titre dit ce que les clients demandent."),
    )
    turn_one(chat)
    chat.events.clear()
    seen = len(chat.model.seen)

    chat.ask("oui")
    assert len(chat.model.seen) == seen  # code read it, decided the card, confirmed it: no model call
    (decide,) = [e for e in chat.events if e["type"] == "tool_call"]
    assert decide["name"] == "decide_proposal" and decide["auto"] is True
    (noted,) = chat.answers()
    assert noted["text"] == NOTED and noted["noted"] is True and noted["model"] is None
    intent = next(e for e in chat.events if e["type"] == "intent")
    assert (intent["kind"], intent["source"], intent["route"]) == ("acknowledge", "code", "noted")

    chat.events.clear()
    chat.ask(f"Renomme REQ-34 en « {SECOND} »")
    assert chat.calls() == ["propose_rename"]
    history = "\n".join(str(m.content) for m in chat.model.seen[seen + 1])  # the agent's first call
    assert NOTED in history and "rien changé" not in history
    (answer,) = chat.answers()
    assert answer["proposed_line"].startswith("Je vous propose de renommer la demande REQ-34")
