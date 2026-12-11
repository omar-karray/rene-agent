"""What a turn binds (`app/assistant/graph/binding.py`): the table that reads the router's typed answer (rev 2
layer 3), the set's tools outside a skill, the skill's inside, and `ASSISTANT_WRITES` above both."""

from dataclasses import replace
from typing import Any

import pytest

from app.assistant.graph.binding import (
    SCOPE_BY_KIND,
    UNSURE,
    Scope,
    bound_scope,
    bound_tools,
    scope_of,
    turn_scope,
)
from app.assistant.intent import INTENT_KINDS, Confidence, IntentKind, Reading, Source, intent_record
from app.assistant.skills.model import MAX_TOOLS, SkillError, check_size, own_tools
from app.assistant.skills.registry import SKILLS
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS, tool_tokens
from app.assistant.tools.sets.v2 import V2

# The base proposals rev 2 binds everywhere (plan rule 4): a rename, a priority, a need placed, a new request
BASE_PROPOSALS = frozenset({"propose_rename", "propose_priority", "propose_place", "propose_create"})
WRITES = frozenset({*WRITE_TOOLS, *SKILL_TOOLS})
EVERY_SKILL = {"(none)": None, **SKILLS}


# ── The table: the router's reading → what the turn binds (rev 2 layer 3) ─────────────────────────────


def test_every_intent_kind_has_its_row() -> None:
    assert set(SCOPE_BY_KIND) == set(INTENT_KINDS)


@pytest.mark.parametrize(
    ("kind", "source", "confidence", "scope"),
    [
        ("question", "model", "high", "reads"),
        ("question", "model", "medium", "reads"),
        ("question", "code", None, "reads"),  # a computation code read: sure, no model call
        ("change", "model", "high", "reads+writes"),
        ("change", "model", "medium", "reads+writes"),
        ("what_if", "model", "high", "reads+writes"),  # code's own path; in the loop, as before
        ("what_if", "code", None, "reads+writes"),
        ("docs", "code", None, "reads+writes"),
        # a read that does not hold: everything, never strand the PO
        ("question", "model", "low", "reads+writes"),
        ("change", "model", "low", "reads+writes"),
        ("question", "model", None, "reads+writes"),  # refused twice: the record has no confidence
    ],
)
def test_the_table_reads_the_kind_when_the_read_holds_and_binds_everything_when_it_does_not(
    kind: IntentKind, source: Source, confidence: Confidence | None, scope: Scope
) -> None:
    assert scope_of(kind, source, confidence) == scope


def test_the_turn_s_scope_is_read_from_the_state_s_record_and_no_read_binds_everything() -> None:
    refused = Reading("question", "model", attempts=2, refused="both attempts invalid")

    def state(reading: Reading) -> dict[str, Any]:
        return {"intent": intent_record(reading, "agent", None)}

    assert turn_scope({}) == turn_scope({"intent": None}) == UNSURE  # the router off, a skill with writes off
    assert turn_scope(state(Reading("question", "model", confidence="high"))) == "reads"
    assert turn_scope(state(Reading("change", "model", confidence="high"))) == "reads+writes"
    assert turn_scope(state(refused)) == UNSURE


def test_outside_a_skill_a_question_binds_the_read_tools_and_a_change_adds_the_base_proposals() -> None:
    question = bound_tools(V2, True, None, "reads")
    change = bound_tools(V2, True, None, "reads+writes")

    assert list(question) == list(V2.reads)
    assert list(change) == [*V2.reads, *WRITE_TOOLS]
    assert bound_tools(V2, True, None, UNSURE) == change  # low confidence, no read: as before the table
    assert (bound_scope(V2, question), bound_scope(V2, change)) == ("reads", "reads+writes")


@pytest.mark.parametrize("name", list(SKILLS))
def test_inside_a_skill_a_question_keeps_its_reads_and_a_change_its_list_and_the_base(name: str) -> None:
    """ADR-112 (6), amended: a skill never loses an action the PO asks for. A change binds the skill's list
    and the base proposals as before; a question needs no write tool, so its list's proposals wait."""
    skill = SKILLS[name]
    question = bound_tools(V2, True, skill, "reads")
    change = bound_tools(V2, True, skill, "reads+writes")

    assert list(question) == [t for t in skill.tools if t in V2.reads]
    assert list(change) == [*skill.tools, *(t for t in WRITE_TOOLS if t not in skill.tools)]
    assert not set(question) & WRITES
    assert set(change) >= BASE_PROPOSALS
    assert bound_tools(V2, True, skill, UNSURE) == change


@pytest.mark.parametrize("scope", ["reads", "reads+writes"])
def test_with_writes_off_no_row_binds_a_write_tool(scope: Scope) -> None:
    """`ASSISTANT_WRITES` off (D7): the table applies under it, every row reads only."""
    for skill in EVERY_SKILL.values():
        bound = bound_tools(V2, False, skill, scope)
        assert not set(bound) & WRITES
        assert bound == bound_tools(V2, True, skill, "reads")


def test_a_question_s_tools_weigh_less_than_a_change_s_everywhere() -> None:
    """The budget's `tools` block (ADR-061): what a question turn no longer sends."""
    for name, skill in EVERY_SKILL.items():
        question = tool_tokens(bound_tools(V2, True, skill, "reads"))
        change = tool_tokens(bound_tools(V2, True, skill, "reads+writes"))
        assert question < change, name


# ── Rev 2 layer 3: the base proposals in every skill (L2.3, L2.4, ADR-112) ──────────────────────────────
def test_the_base_proposals_are_bound_outside_a_skill_and_in_every_skill_for_a_change() -> None:
    """Thread 70a702dd (turns 2, 8, 15): René had no tool to move a need into a request or to create a request
    from it, and inside `/analyser` a skill binds its own tools alone (read tools only), so he told the PO to
    change it in Plane. Rev 2: `propose_place` and `propose_create` exist, and a skill adds tools, never takes
    the base proposals away."""
    missing = {
        name: sorted(BASE_PROPOSALS - set(bound_tools(V2, True, skill, "reads+writes")))
        for name, skill in EVERY_SKILL.items()
    }
    assert missing == {name: [] for name in missing}


def test_a_skill_counts_its_own_tools_only_and_its_listed_ones_come_first() -> None:
    """`MAX_TOOLS` counts what a skill adds, not the base the set binds anyway (ADR-112 point 6)."""
    base = V2.bound(True)
    for skill in SKILLS.values():
        own = own_tools(skill, base)
        assert len(own) <= MAX_TOOLS and not set(own) & BASE_PROPOSALS
        assert list(bound_tools(V2, True, skill, "reads+writes"))[: len(skill.tools)] == list(skill.tools)
    organiser = SKILLS["organiser"]
    assert set(own_tools(organiser, base)) >= {"propose_merge", "propose_theme", "propose_need_change"}
    too_many = replace(organiser, tools=(*organiser.tools, *(f"propose_extra_{n}" for n in range(MAX_TOOLS))))
    with pytest.raises(SkillError):
        check_size(too_many, base)
