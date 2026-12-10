"""Merge, move and delete (`app/assistant/tools/writes/organise.py`): proposals the PO decides, bound
inside « Organiser les demandes » only, the changes service's rules holding (ADR-091)."""

from dataclasses import replace

from app.assistant.tools.env import ToolEnv
from app.changes.graph import ChangesContext
from app.changes.service import Changes
from app.domain.changes import Naming, Target
from tests.assistant.support.chat import THREAD
from tests.assistant.support.turn_tools import refusal, run
from tests.assistant.support.world import FakeData, FakeDrafts
from tests.changes.support.fakes import MemoryChangeStore


# ── Merge, move and delete, inside « Organiser les demandes » only ───────────────────────────────────
def organise_env(skill: str | None = "organiser", **namings: Naming) -> tuple[ToolEnv, MemoryChangeStore]:
    store = MemoryChangeStore(
        {
            Target("request", 11): Naming("Export Gantt PDF"),
            Target("request", 12): Naming("Export du planning en PDF"),
            Target("theme", 1): Naming("Exports"),
            Target("theme", 2): Naming("Notifications"),
        },
        threads=[THREAD],
    )
    from langgraph.checkpoint.memory import InMemorySaver

    from app.assistant.tools.live import ChatProposals

    port = ChatProposals(ChangesContext(changes=Changes(store), checkpointer=InMemorySaver()))
    tool_env = ToolEnv(
        data=FakeData(),
        drafts=FakeDrafts(),
        changes=port,
        thread_id=THREAD,
        skill=skill,
        writable={"request": frozenset({11, 12}), "theme": frozenset({1, 2})},
    )
    return tool_env, store


def test_a_merge_a_move_and_a_delete_are_proposals_the_po_decides() -> None:
    for name, args, operation in (
        ("propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}, "fusionner"),
        ("propose_move", {"request": "REQ-12", "theme": "TH-2"}, "déplacer"),
        ("propose_delete", {"request": "REQ-12"}, "pas une demande"),
    ):
        tool_env, store = organise_env()
        result = run(name, args, tool_env)
        assert result.proposal_id is not None and result.data["operation"] == operation
        assert result.data["statut"] == "waiting" and store.entries == []  # nothing applied


def test_outside_the_skill_a_merge_is_refused_and_inside_it_the_service_s_rules_hold() -> None:
    outside, _ = organise_env(skill=None)
    assert "Organiser les demandes" in refusal(
        "propose_merge", {"absorbed": "REQ-12", "into": "REQ-11"}, outside
    )
    inside, store = organise_env()
    assert "même demande" in refusal("propose_merge", {"absorbed": "REQ-12", "into": "REQ-12"}, inside)
    store.tables.stories[12] = 1  # a story was drafted from REQ-12: it never disappears
    assert "story" in refusal("propose_delete", {"request": "REQ-12"}, inside)
    stranger = replace(inside, writable={"request": frozenset({11}), "theme": frozenset()})
    assert "REQ-12" in refusal("propose_delete", {"request": "REQ-12"}, stranger)  # rule 11
