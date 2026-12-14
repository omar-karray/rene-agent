"""« Rédiger les stories » (rev 2 layer 4b, L5.5): its cards' lines (map §5.1, L4.6) and when it ends by
itself.
Pure: no graph, no model. The chat writes the same lines in English from the same data (web tests)."""

from typing import Any

import pytest

from app.assistant.memory.focus import Focus
from app.assistant.skills.model import MAX_TOOLS, own_tools
from app.assistant.skills.registry import SKILLS
from app.assistant.skills.story.ends import outcome_of, sheets_watched_after, story_end, watched_after
from app.assistant.skills.story.lines import cited_line, proposed_line, story_line_text
from app.assistant.skills.switch import end_skill, load_skill
from app.assistant.tools.sets.v2 import V2
from tests.assistant.support.world import card
from tests.bugs.support import card as sheet_card

STORY = SKILLS["story"]


def line(code: str) -> dict[str, Any]:
    return {"line": code, "story_id": 21, "request_id": 12, "story": "US-21", "request": "REQ-12"}


# ── The lines ───────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("code", "said"),
    [
        ("drafted", "La story US-21 est prête : elle attend votre validation."),
        ("another", "La story US-21 est prête : elle attend votre validation."),
        (
            "waiting",
            "Une story attend déjà votre validation pour REQ-12 : la voici. Souhaitez-vous plutôt que j'en "
            "rédige une autre ?",
        ),
    ],
)
def test_a_story_card_s_line(code: str, said: str) -> None:
    assert story_line_text(line(code)) == said


def test_an_edit_card_names_what_it_changes_in_the_story_s_order() -> None:
    said = proposed_line("edit", "US-21", ("title", "acceptance_criteria"))
    assert said == "En attente de votre décision : modifier la story US-21 (le titre, les critères)."


@pytest.mark.parametrize(
    ("ref", "said"),
    [
        (None, "La story US-21 de REQ-12 s'appuyait sur ce besoin : souhaitez-vous que je la régénère ?"),
        (
            "CAD-4",
            "La story US-21 est déjà dans Plane (CAD-4) : elle garde les preuves avec lesquelles elle a "
            "été envoyée.",
        ),
    ],
)
def test_l4_6_a_story_citing_a_moved_need(ref: str | None, said: str) -> None:
    assert cited_line("US-21", "REQ-12", ref) == said


# ── The skill: its tools, its load and its end, no line (ADR-127) ────────────────────────────────────────
def test_the_story_skill_fits_the_tool_budget_and_never_binds_a_send() -> None:
    own = own_tools(STORY, V2.bound(False))
    assert own == ("propose_story_edit", "propose_story_set_aside", "propose_story_delete", "draft_bug_sheet")
    assert len(own) <= MAX_TOOLS
    assert not any("push" in t or "send" in t or "approve" in t for t in STORY.tools)


@pytest.mark.parametrize(
    "event",
    ["story_pushed", "story_set_aside", "story_deleted", "bug_pushed", "bug_set_aside", "bug_deleted"],
)
def test_it_ends_on_each_outcome_silently(event: Any) -> None:
    """No exit line (ADR-127 (1)): the change tells the chip, the thread says nothing."""
    left, change = end_skill(Focus(skill="story"), event)
    assert left.skill is None and change is not None and change.ended_on == event
    assert "line" not in change.event()


def test_it_loads_with_no_entry_line() -> None:
    _, change = load_skill(Focus(), STORY)
    assert change is not None and "line" not in change.event() and "subject" not in change.event()


# ── When it ends ────────────────────────────────────────────────────────────────────────────────────────
def test_a_story_s_outcome_from_its_card() -> None:
    assert outcome_of(None) == "deleted"
    assert outcome_of(card(waiting=True)) == "open"
    assert outcome_of(card().model_copy(update={"status": "approved", "waiting": False})) == "open"
    assert outcome_of(card().model_copy(update={"status": "pushed"})) == "pushed"
    assert outcome_of(card().model_copy(update={"status": "set_aside"})) == "set_aside"


def test_a_sheet_s_outcome_from_its_card() -> None:
    assert outcome_of(sheet_card()) == "open"
    assert outcome_of(sheet_card(status="approved", waiting=False)) == "open"  # its send to retry
    assert outcome_of(sheet_card(status="pushed", waiting=False)) == "pushed"
    assert outcome_of(sheet_card(status="set_aside", waiting=False)) == "set_aside"


def test_the_skill_ends_only_when_no_watched_story_still_waits() -> None:
    assert story_end([], {}) is None
    assert story_end([7, 21], {7: "open", 21: "pushed"}) is None  # « une autre »: one still waits
    assert story_end([7, 21], {7: "set_aside", 21: "pushed"}) == ("story_pushed", 21)  # the newest names it


def test_a_sheet_ends_the_skill_with_its_own_events() -> None:
    for outcome, event in [
        ("pushed", "bug_pushed"),
        ("set_aside", "bug_set_aside"),
        ("deleted", "bug_deleted"),
    ]:
        assert story_end([101], {101: outcome}, sheets={101}) == (event, 101)
    assert story_end([7, 101], {7: "open", 101: "pushed"}, sheets={101}) is None  # a story still waits
    # one table, one id space: the newest row names the end, a story or a sheet
    assert story_end([7, 101], {7: "set_aside", 101: "pushed"}, sheets={101}) == ("bug_pushed", 101)
    assert story_end([101, 120], {101: "pushed", 120: "deleted"}, sheets={101}) == ("story_deleted", 120)


def test_the_watched_stories_are_those_waiting_and_those_the_last_turn_showed() -> None:
    entries = [
        {"kind": "tool", "turn": 2, "story_id": 21},
        {"kind": "tool", "turn": 2, "story_proposal": {"story_id": 9}},
        {"kind": "tool", "turn": 2, "story_id": 30, "error": "refusé"},
        {"kind": "tool", "turn": 1, "story_id": 5},
    ]
    assert watched_after([7], entries, 3) == [7, 9, 21]


def test_the_watched_sheets_are_those_waiting_and_those_the_last_turn_drafted() -> None:
    entries = [
        {"kind": "tool", "turn": 2, "bug_sheet_id": 101},
        {"kind": "tool", "turn": 2, "story_id": 21},  # a story is watched as a story
        {"kind": "tool", "turn": 2, "bug_sheet_id": 130, "error": "refusé"},
        {"kind": "tool", "turn": 1, "bug_sheet_id": 90},
    ]
    assert sheets_watched_after([95], entries, 3) == [95, 101]
    assert watched_after([], entries, 3) == [21]
