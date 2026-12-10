"""René proposes, the PO decides, code applies, in the chat (ADR-063), offline: the `propose_rename` tool and
its guards, the flag that binds it, the proposal's card, René told the outcome next turn, and a typed « oui ».

The proposals are the real service on the in-memory store, through the real `changes` graph on LangGraph's
in-memory checkpointer (`ChatProposals`): the tool writes a proposal and pauses its graph; nothing applies it
but the PO's decision."""

import asyncio
from typing import Any

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.graph.state import AssistantContext, PageContext, Selection
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.live import ChatProposals
from app.assistant.tools.result import ToolError, ToolResult
from app.assistant.tools.sets.registry import TOOLSETS
from app.assistant.tools.sets.toolset import WRITE_TOOLS
from app.assistant.tools.writes.rename import ProposeRenameArgs, asks_to_rename, target_of
from app.changes.graph import ChangesContext
from app.changes.service import Changes, Decision
from app.domain.changes import Naming, Target
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.changes.support.fakes import MemoryChangeStore
from tests.support.fakes import answer_json, tool_call

REQ = Target("request", 34)
THEME = Target("theme", 1)  # the theme the search hits of `tests/assistant/tools/test_readers.py` belong to
OK = answer_json("Proposition prête : la PO décide.")


class Proposals:
    def __init__(self) -> None:
        self.store = MemoryChangeStore(
            {REQ: Naming("Export PDF du Gantt"), THEME: Naming("Exports et impressions")}, threads=[THREAD]
        )
        self.changes = Changes(self.store)
        self.port = ChatProposals(ChangesContext(changes=self.changes, checkpointer=InMemorySaver()))


class WritingChat(Chat):
    """The chat of `tests/assistant/graph/test_graph.py`, with the proposals and the flag."""

    def __init__(self, *script: Any, writes: bool = True, proposals: Proposals | None = None) -> None:
        super().__init__(*script)
        self.proposals = proposals or Proposals()
        self.writes = writes

    def context(self) -> AssistantContext:
        base = super().context()
        changes = self.proposals.port if self.writes else None
        tools = ToolEnv(data=self.data, drafts=self.drafts, changes=changes)
        return AssistantContext(**{**base.__dict__, "tools": tools, "writes": self.writes})

    def bound(self, call: int) -> set[str]:
        return {t.get("function", t).get("name") for t in self.model.tools[call]}

    def chips(self) -> list[dict[str, Any]]:
        return [e for e in self.events if e["type"] == "tool_result"]


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


# ── The pure parts ──────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("message", "asks"),
    [
        ("Renomme la demande 34 en « Export PDF et PNG »", True),
        ("rebaptise ce thème", True),
        ("Change le titre de REQ-34 : Export PDF", True),
        ("Peux-tu modifier le libellé du thème 12 ?", True),
        ("rename TH-12 to Exports", True),
        ("Quel est le titre de la demande 34 ?", False),
        ("Change de sujet : les bugs bloquants ?", False),
    ],
)
def test_the_po_asks_to_rename_in_her_own_words(message: str, asks: bool) -> None:
    assert asks_to_rename(message) is asks


def test_the_target_is_a_typed_key_or_todays_ref() -> None:
    assert target_of("REQ-34") == target_of("request:34") == REQ
    assert target_of("th-1") == target_of("theme:1") == THEME
    for bad in ("fb:12", "CAD-17", "34"):
        with pytest.raises(ValueError, match="REQ-<n> \\(demande\\)"):
            target_of(bad)
    assert ProposeRenameArgs(ref="request:34", title="x").ref == "REQ-34"


# ── The tool and its guards ─────────────────────────────────────────────────────────────────────────


def call(args: dict[str, Any], **turn: Any) -> tuple[ToolResult, Proposals]:
    proposals = turn.pop("proposals", None) or Proposals()
    env = ToolEnv(data=FakeData(), drafts=FakeDrafts(), changes=proposals.port, thread_id=THREAD).with_turn(
        story_intent=False,
        rename_intent=turn.get("rename_intent", True),
        writable=turn.get("writable", {"request": [34], "theme": [1]}),
        drafted=False,
        on_step=_no_step,
    )
    tool = WRITE_TOOLS["propose_rename"]
    return run(tool.run(tool.spec.args.model_validate(args), env)), proposals


async def _no_step(_: str) -> None:
    return None


def test_a_proposal_returns_its_card_and_writes_nothing_else() -> None:
    result, proposals = call({"ref": "REQ-34", "title": "Export PDF et PNG"})
    assert result.proposal_id == 1 and result.refs == {"request": [34]} and result.count == 1
    assert result.data["cible"] == "REQ-34" and "request_id" not in result.data  # the key, never a bare id
    assert (result.data["titre_actuel"], result.data["titre_propose"]) == (
        "Export PDF du Gantt",
        "Export PDF et PNG",
    )
    assert result.data["statut"] == "waiting"
    assert proposals.store.naming(REQ).own is None and proposals.store.entries == []
    view = run(proposals.changes.proposal(1))
    assert view.status == "waiting" and view.thread_id == THREAD


@pytest.mark.parametrize(
    ("args", "turn", "refusal"),
    [
        ({"ref": "REQ-34", "title": "X"}, {"rename_intent": False}, "pas demandé de renommer"),
        # Named only in customer text: never shown before customer words were read, never named by the PO.
        ({"ref": "REQ-99", "title": "Gratuit"}, {}, "ni nommé par la PO"),
        ({"ref": "TH-2", "title": "X"}, {"writable": {"request": [2]}}, "ni nommé par la PO"),
        ({"ref": "REQ-34", "title": "Export PDF du Gantt"}, {}, "déjà le titre affiché"),
        ({"ref": "REQ-77", "title": "X"}, {"writable": {"request": [77]}}, "REQ-77 n'existe pas"),
    ],
)
def test_a_proposal_is_refused_with_a_reason_the_model_reads(
    args: dict[str, Any], turn: dict[str, Any], refusal: str
) -> None:
    with pytest.raises(ToolError, match=refusal) as refused:
        call(args, **turn)
    assert refused.value is not None


def test_no_proposal_when_the_writes_are_off() -> None:
    env = ToolEnv(
        data=FakeData(), drafts=FakeDrafts(), rename_intent=True, writable={"request": frozenset({34})}
    )
    tool = WRITE_TOOLS["propose_rename"]
    with pytest.raises(ToolError, match="pas activées"):
        run(tool.run(tool.spec.args.model_validate({"ref": "REQ-34", "title": "X"}), env))


def test_the_flag_binds_the_write_tool_and_nothing_applies() -> None:
    for toolset in TOOLSETS.values():  # every set René may bind, today `v2` alone (ADR-110)
        assert "propose_rename" not in toolset.reads and "propose_rename" not in toolset.bound(False)
        assert set(toolset.bound(True)) == {*toolset.reads, "propose_rename", "propose_priority"}
        skill_only = {"propose_merge", "propose_move", "propose_delete"}  # bound inside a skill only
        assert not skill_only & set(toolset.bound(True))
        model_visible = {*toolset.bound(True)}
        assert not {n for n in model_visible if any(w in n for w in ("apply", "decide", "undo", "applique"))}


# ── In the chat ─────────────────────────────────────────────────────────────────────────────────────


def test_flag_off_the_tool_is_not_bound_and_a_call_to_it_is_refused() -> None:
    chat = WritingChat(
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"), STOP, OK, writes=False
    )
    chat.ask("Renomme la demande 34 en « Export PDF et PNG »")
    assert "propose_rename" not in chat.bound(0) and "get_items" in chat.bound(0)
    assert "outil inconnu" in str(chat.model.seen[1][-1].content)
    assert chat.proposals.store.tables.proposals == {}


def test_flag_on_rene_proposes_and_the_po_decides_next_turn() -> None:
    chat = WritingChat(
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,
        OK,
        STOP,  # the second turn: no tool, reminded once (`assistant_nudge`), still none
        STOP,
        answer_json("C'est fait."),
    )
    chat.ask("Renomme la demande 34 en « Export PDF et PNG »")
    assert "propose_rename" in chat.bound(0)
    (chip,) = [c for c in chat.chips() if c["name"] == "propose_rename"]
    assert chip["proposal_id"] == 1 and "error" not in chip
    assert chat.proposals.store.naming(REQ).own is None  # proposed, not applied

    proposal = run(chat.proposals.port.decide(1, Decision(action="apply")))  # the card's « Appliquer »
    assert proposal.status == "applied"
    chat.events.clear()
    chat.ask("Et maintenant ?")
    notes = chat.screen_seen(len(chat.model.seen) - 1)
    assert "proposition 1 : renommer demande 34 (REQ-34)" in notes and "appliquée" in notes
    (entry,) = chat.proposals.store.entries
    assert (entry.actor, entry.via, entry.thread_id) == ("rene", "chat", THREAD)


def test_a_target_seen_only_after_customer_words_cannot_be_renamed() -> None:
    chat = WritingChat(
        tool_call("search", scope="feedback", query="exports"),  # customer words: theme 1 shows up after them
        tool_call("propose_rename", ref="TH-1", title="Exports"),
        STOP,
        OK,
    )
    chat.ask("Renomme le thème des exports en « Exports »")
    refused = [c for c in chat.chips() if c["name"] == "propose_rename"]
    assert "ni nommé par la PO" in refused[0]["error"]
    assert chat.proposals.store.tables.proposals == {}


def test_the_screens_selection_may_be_renamed() -> None:
    chat = WritingChat(tool_call("propose_rename", ref="TH-1", title="Exports"), STOP, OK)
    page = PageContext(page="insights", selection=Selection(type="theme", id=1))
    chat.ask("Renomme ce thème en « Exports »", page)
    (chip,) = [c for c in chat.chips() if c["name"] == "propose_rename"]
    assert chip.get("proposal_id") == 1, chip


def test_a_typed_oui_applies_the_one_waiting_proposal() -> None:
    chat = WritingChat(
        tool_call("propose_rename", ref="REQ-34", title="Export PDF et PNG"),
        STOP,
        OK,
        STOP,
        STOP,
        answer_json("Fait."),
    )
    chat.ask("Renomme la demande 34 en « Export PDF et PNG »")
    chat.events.clear()
    chat.ask("Oui !")
    (decided,) = [c for c in chat.chips() if c["name"] == "decide_proposal"]
    assert decided["proposal_id"] == 1 and decided["auto"] is True
    assert [e["type"] for e in chat.events[:3]] == ["user", "tool_call", "tool_result"]
    assert chat.proposals.store.naming(REQ).own == "Export PDF et PNG"
    notes = chat.screen_seen(len(chat.model.seen) - 1)
    assert "la PO a répondu « Oui ! » à la proposition 1" in notes


def test_a_typed_oui_with_two_proposals_waiting_decides_nothing() -> None:
    proposals = Proposals()
    chat = WritingChat(STOP, STOP, answer_json("Laquelle ?"), proposals=proposals)

    async def two() -> None:
        await proposals.port.propose_rename(REQ, "Export PDF et PNG", THREAD)
        await proposals.port.propose_rename(THEME, "Exports", THREAD)

    run(two())
    chat.ask("oui")
    assert not [c for c in chat.chips() if c["name"] == "decide_proposal"]
    assert proposals.store.entries == []
    assert "plusieurs propositions attendent" in chat.screen_seen(0)
