"""What a turn binds (`app/assistant/graph/binding.py`): the set's tools outside a skill, the skill's
inside."""

from dataclasses import replace

import pytest

from app.assistant.graph.binding import bound_tools
from app.assistant.skills.model import MAX_TOOLS, SkillError, check_size, own_tools
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.sets.v2 import V2

# The base proposals rev 2 binds everywhere (plan rule 4): a rename, a priority, a need placed, a new request
BASE_PROPOSALS = frozenset({"propose_rename", "propose_priority", "propose_place", "propose_create"})


# ── Rev 2 layer 3: the base proposals in every skill (L2.3, L2.4, ADR-112) ──────────────────────────────
def test_the_base_proposals_are_bound_outside_a_skill_and_in_every_skill() -> None:
    """Thread 70a702dd (turns 2, 8, 15): René had no tool to move a need into a request or to create a request
    from it, and inside `/analyser` a skill binds its own tools alone (read tools only), so he told the PO to
    change it in Plane. Rev 2: `propose_place` and `propose_create` exist, and a skill adds tools, never takes
    the base proposals away."""
    missing = {
        name: sorted(BASE_PROPOSALS - set(bound_tools(V2, True, skill)))
        for name, skill in {"(none)": None, **SKILLS}.items()
    }
    assert missing == {name: [] for name in missing}


def test_with_writes_off_no_proposal_is_bound_anywhere() -> None:
    for skill in (None, *SKILLS.values()):
        assert not [name for name in bound_tools(V2, False, skill) if name.startswith("propose_")]


def test_a_skill_counts_its_own_tools_only_and_its_listed_ones_come_first() -> None:
    """`MAX_TOOLS` counts what a skill adds, not the base the set binds anyway (ADR-112 point 6)."""
    base = V2.bound(True)
    for skill in SKILLS.values():
        own = own_tools(skill, base)
        assert len(own) <= MAX_TOOLS and not set(own) & BASE_PROPOSALS
        assert list(bound_tools(V2, True, skill))[: len(skill.tools)] == list(skill.tools)
    organiser = SKILLS["organiser"]
    assert set(own_tools(organiser, base)) >= {"propose_merge", "propose_theme", "propose_need_change"}
    too_many = replace(organiser, tools=(*organiser.tools, *(f"propose_extra_{n}" for n in range(MAX_TOOLS))))
    with pytest.raises(SkillError):
        check_size(too_many, base)
