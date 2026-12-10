"""What a turn binds (`app/assistant/graph/binding.py`): the set's tools outside a skill, the skill's
inside."""

import pytest

from app.assistant.graph.binding import bound_tools
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.sets.v2 import V2

# The base proposals rev 2 binds everywhere (plan rule 4): a rename, a priority, a need placed, a new request
BASE_PROPOSALS = frozenset({"propose_rename", "propose_priority", "propose_place", "propose_create"})


# ── Rev 2 layer 0: the beta's failures, expected to fail until their layer (strict: unmark them then) ────
@pytest.mark.xfail(
    strict=True, reason="rev 2 layer 3: L2.3 and L2.4, the base proposals in every skill (ADR-112)"
)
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
