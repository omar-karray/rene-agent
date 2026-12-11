"""The skill's switch by code (rev 2 L6, `app/assistant/skills/switch.py`), pure: which skill a clear action
loads, the pin that stops the switch, the end event that unloads, the PO's own start, René's lines, and the
triggers each skill declares in its own `SKILL.md`. The mechanism is generic: a skill that ships nowhere
(`support/skills.py`) proves it beside the shipped ones."""

import pytest

from app.assistant.memory.focus import Focus
from app.assistant.skills.model import SkillError, parse_skill
from app.assistant.skills.registry import SKILLS
from app.assistant.skills.switch import (
    END_LINE,
    STAY_LINE,
    SWITCH_LINE,
    SkillChange,
    end_skill,
    load_skill,
    skill_to_load,
    start_skill,
)
from tests.assistant.support.skills import FRONT, unshipped_skill

ANALYSER, ORGANISER, POINT = SKILLS["analyser"], SKILLS["organiser"], SKILLS["point"]


# ── Each skill declares its own triggers ───────────────────────────────────────────────────────────


def test_the_shipped_skills_declare_their_triggers_and_ends_in_their_own_files() -> None:
    assert ANALYSER.mode == "Analyse" and ANALYSER.ends_on == ("analysis_done", "analysis_stopped")
    assert [(t.kind, t.objects) for t in ANALYSER.loads_on] == [("change", frozenset({"feedback"}))]
    # Organiser and Point: started and left by the PO only (their actions read as the base ones today)
    assert (ORGANISER.mode, ORGANISER.loads_on, ORGANISER.ends_on) == ("Organisation", (), ())
    assert (POINT.mode, POINT.loads_on, POINT.ends_on) == ("Point du jour", (), ())


@pytest.mark.parametrize(
    "extra",
    [
        "loads_on:\n  - {kind: question, objects: [feedback]}\n",  # a question never loads a skill
        "loads_on:\n  - {kind: change, objects: []}\n",  # an action on nothing named loads nothing
        "loads_on:\n  - {kind: change, objects: [planete]}\n",  # not an object René knows
        "ends_on: [story_vanished]\n",  # not an event code sends
    ],
)
def test_a_trigger_or_an_end_code_cannot_read_is_refused_at_load(extra: str) -> None:
    with pytest.raises(SkillError):
        unshipped_skill(extra=extra)


def test_a_skill_without_a_mode_says_its_title() -> None:
    bare = parse_skill(FRONT.format(name="nue") + "tools: [get_items]\n---\nLa méthode.")
    assert bare.mode == "Rédiger une story" and bare.loads_on == () and bare.ends_on == ()


# ── Auto-load: the router's read and the objects named, never a word list ─────────────────────────


@pytest.mark.parametrize(
    ("kind", "holds", "named", "loaded"),
    [
        ("change", True, ["feedback"], "analyser"),  # « analyse FB-12 »
        ("change", True, ["feedback", "feedback"], "analyser"),  # « analyse FB-931 et FB-933 »
        ("change", True, ["story"], "story"),  # the test-only skill, on its own trigger
        ("change", True, ["request", "story"], "story"),
        ("change", True, ["feedback", "request"], None),  # « range le besoin de FB-912 dans REQ-405 »: base
        ("change", True, [], None),  # nothing named: unclear what it acts on
        ("question", True, ["feedback"], None),  # « que dit FB-948 ? »: a question loads nothing
        ("what_if", True, ["request"], None),
        ("change", False, ["feedback"], None),  # a read that does not hold (low, refused): nothing loads
    ],
)
def test_a_clear_action_loads_the_one_skill_whose_trigger_matches(
    kind: str, holds: bool, named: list[str], loaded: str | None
) -> None:
    found = skill_to_load(kind, holds, named, [*SKILLS.values(), unshipped_skill()])  # type: ignore[arg-type]
    assert (None if found is None else found.name) == loaded


def test_two_skills_on_the_same_action_load_neither() -> None:
    rival = unshipped_skill("rival", "loads_on:\n  - {kind: change, objects: [feedback]}\n")
    assert skill_to_load("change", True, ["feedback"], [ANALYSER, rival]) is None


# ── The switch, the pin, the end: René's lines ─────────────────────────────────────────────────────


def test_rene_switches_with_his_line_and_a_new_skill_starts_unpinned() -> None:
    focus, change = load_skill(Focus(skill="organiser"), ANALYSER)
    assert (focus.skill, focus.pinned) == ("analyser", False)
    assert change == SkillChange(
        name="analyser", pinned=False, by="rene", reason="auto", line="Je passe en mode Analyse."
    )
    assert load_skill(focus, ANALYSER) == (focus, None)  # already there: no change, no line
    assert load_skill(focus, None) == (focus, None)  # nothing to load: the skill stays (no off-topic rule)


def test_pinned_rene_stays_and_says_so() -> None:
    pinned = Focus(skill="organiser").pinned_to(True)
    focus, change = load_skill(pinned, ANALYSER)
    assert focus == pinned  # no switch
    assert change == SkillChange(
        name="organiser", pinned=True, by="rene", reason="auto", line="Je reste en Organisation (épinglée)."
    )
    assert change.note() is not None and "épinglée par la PO" in change.note()  # type: ignore[operator]


def test_the_end_event_unloads_the_skill_that_declares_it_never_while_pinned() -> None:
    focus, change = end_skill(Focus(skill="analyser"), "analysis_stopped")
    assert focus == Focus() and change == SkillChange(
        name=None, pinned=False, by="rene", reason="end", line="Je quitte le mode Analyse."
    )
    pinned = Focus(skill="analyser").pinned_to(True)
    assert end_skill(pinned, "analysis_done") == (pinned, None)
    assert end_skill(Focus(skill="organiser"), "analysis_done") == (Focus(skill="organiser"), None)
    assert end_skill(Focus(), "analysis_done") == (Focus(), None)


def test_the_po_s_own_start_has_no_line_and_no_pin_stops_it() -> None:
    pinned = Focus(skill="organiser").pinned_to(True)
    focus, change = start_skill(pinned, "analyser")
    assert (focus.skill, focus.pinned) == ("analyser", False)
    assert change == SkillChange(name="analyser", pinned=False, by="po", reason="start", line=None)
    assert change.note() is None  # the caller says it (« la PO a lancé … »)
    assert start_skill(focus, "analyser") == (focus, None)


def test_the_lines_are_code_s_french_words_and_the_change_carries_what_the_chat_needs() -> None:
    """The transcript's lines (French); the chat writes French or English from the same data."""
    assert SWITCH_LINE.format(mode="Story") == "Je passe en mode Story."
    assert STAY_LINE.format(mode="Analyse") == "Je reste en Analyse (épinglée)."
    assert END_LINE.format(mode="Analyse") == "Je quitte le mode Analyse."
    change = SkillChange(
        name="analyser", pinned=False, by="rene", reason="auto", line="Je passe en mode Analyse."
    )
    assert change.event() == {
        "type": "skill",
        "name": "analyser",
        "pinned": False,
        "by": "rene",
        "reason": "auto",
        "line": "Je passe en mode Analyse.",
    }
    assert change.entry(3, "2026-12-04T09:00:00+00:00") == {
        "kind": "skill",
        "turn": 3,
        "at": "2026-12-04T09:00:00+00:00",
        **{k: v for k, v in change.event().items() if k != "type"},
    }
