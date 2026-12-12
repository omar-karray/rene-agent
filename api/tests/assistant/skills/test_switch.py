"""The skill's switch by code (rev 2 L6, `app/assistant/skills/switch.py`), pure: which skill a clear action
loads, the pin that stops the switch, the end event that unloads, the PO's own start, René's lines, and the
triggers each skill declares in its own `SKILL.md`. The mechanism is generic: a skill that ships nowhere
(`support/skills.py`) proves it beside the shipped ones."""

import pytest

from app.assistant.actions import (
    ACTION_OBJECTS,
    GUIDED_ACTIONS,
    INTENT_ACTIONS,
    STORY_ACTIONS,
    IntentAction,
    fit_action,
)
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
STORY = SKILLS["story"]


# ── Each skill declares its own triggers ───────────────────────────────────────────────────────────


def test_the_shipped_skills_declare_their_actions_and_ends_in_their_own_files() -> None:
    assert ANALYSER.mode == "Analyse" and ANALYSER.ends_on == ("analysis_done", "analysis_stopped")
    assert ANALYSER.loads_on == ("analyse", "reanalyse")
    organise = ("merge", "move", "delete_request", "cleanup", "create_theme", "merge_theme", "delete_theme")
    assert (ORGANISER.mode, ORGANISER.loads_on, ORGANISER.ends_on) == ("Organisation", organise, ())
    # Point: started and left by the PO only (a question loads nothing; `/point` is the way in)
    assert (POINT.mode, POINT.loads_on, POINT.ends_on) == ("Point du jour", (), ())
    # Story (rev 2 layer 4b): its four actions; a story or a bug's sheet sent, rejected or deleted ends it
    assert (STORY.mode, set(STORY.loads_on)) == ("Story", STORY_ACTIONS)
    assert STORY.ends_on == (
        "story_pushed",
        "story_rejected",
        "story_deleted",
        "bug_pushed",
        "bug_rejected",
        "bug_deleted",
    )


def test_an_action_loads_one_shipped_skill_at_most() -> None:
    declared = [a for s in SKILLS.values() for a in s.loads_on]
    assert len(declared) == len(set(declared))
    assert set(declared) >= STORY_ACTIONS


@pytest.mark.parametrize(
    "extra",
    [
        "loads_on: [unclear]\n",  # an unclear action loads nothing
        "loads_on: [ranger_la_planete]\n",  # not an action the router names
        "loads_on: [merge, merge]\n",
        "loads_on:\n  - {kind: change, objects: [feedback]}\n",  # layer 5's trigger: the action names it now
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
    ("action", "holds", "named", "loaded"),
    [
        ("analyse", True, [], "analyser"),  # « lance l'analyse »: the session's own queue
        ("analyse", True, ["feedback", "feedback"], "analyser"),  # « analyse FB-931 et FB-933 »
        ("reanalyse", True, ["feedback"], "analyser"),  # « re analyse FB-937 »
        ("reanalyse", True, [], None),  # a reread of nothing named: unclear
        ("analyse", True, ["request"], None),  # « analyse REQ-12 »: René reads feedback, not requests
        ("merge", True, ["request", "request"], "organiser"),
        ("move", True, ["request", "theme"], "organiser"),
        ("delete_request", True, ["request"], "organiser"),
        ("delete_request", True, ["theme"], None),  # a theme is no request: unclear
        ("cleanup", True, [], "organiser"),  # « fais le ménage »: the whole backlog
        ("create_theme", True, ["request", "request"], "organiser"),
        ("merge_theme", True, ["theme", "theme"], "organiser"),
        ("delete_theme", True, ["theme"], "organiser"),
        ("rename", True, ["request"], None),  # a base proposal: bound in every turn
        ("create_request", True, ["feedback"], None),
        ("exclude", True, ["feedback"], None),  # « sors FB-939 de l'analyse »: base (owner 2026-12-11)
        ("include", True, ["feedback"], None),
        # « Rédiger les stories » (layer 4b): a story drafted, edited, rejected or deleted
        ("draft_story", True, ["request"], "story"),
        ("draft_story", True, [], "story"),  # « une story pour la demande à l'écran »: the selection fits
        ("edit_story", True, ["story"], "story"),
        ("reject_story", True, ["story"], "story"),
        ("delete_story", True, ["story"], "story"),
        ("edit_story", True, ["request"], None),  # « modifie REQ-12 »: a request is no story
        ("unclear", True, ["request"], None),  # a priority, a need placed: no skill
        (None, True, ["feedback"], None),  # not a change: a question loads nothing
        ("analyse", False, ["feedback"], None),  # a read that does not hold (low, refused): nothing loads
    ],
)
def test_a_clear_action_loads_the_one_skill_that_declares_it(
    action: IntentAction | None, holds: bool, named: list[str], loaded: str | None
) -> None:
    found = skill_to_load(action, holds, named, SKILLS.values())
    assert (None if found is None else found.name) == loaded


def test_two_skills_on_the_same_action_load_neither() -> None:
    rival = unshipped_skill("rival", "loads_on: [analyse]\n")
    assert skill_to_load("analyse", True, ["feedback"], [ANALYSER, rival]) is None


@pytest.mark.parametrize(
    ("action", "named", "kept"),
    [
        ("analyse", [], "analyse"),
        ("analyse", ["feedback"], "analyse"),
        ("analyse", ["feedback", "request"], "unclear"),  # every object named must fit
        ("exclude", [], "unclear"),  # it needs the feedback named
        ("merge", ["request"], "merge"),  # the other one may be the subject
        ("move", ["theme"], "move"),
        ("rename", [], "rename"),
        ("create_request", ["need"], "create_request"),
        ("create_theme", ["theme"], "unclear"),
        ("edit_story", ["story"], "edit_story"),
        ("unclear", [], "unclear"),
    ],
)
def test_code_keeps_an_action_only_when_the_objects_named_fit_it(
    action: IntentAction, named: list[str], kept: IntentAction
) -> None:
    assert fit_action(action, named) == kept


def test_every_action_but_unclear_says_what_it_acts_on() -> None:
    assert set(ACTION_OBJECTS) == set(INTENT_ACTIONS) - {"unclear"}
    assert set(ANALYSER.loads_on) >= GUIDED_ACTIONS


# ── The switch, the pin, the end: René's lines ─────────────────────────────────────────────────────


def test_rene_switches_with_his_line_and_a_new_skill_starts_unpinned() -> None:
    focus, change = load_skill(Focus(skill="organiser"), ANALYSER)
    assert (focus.skill, focus.pinned) == ("analyser", False)
    assert change == SkillChange(
        name="analyser",
        pinned=False,
        by="rene",
        reason="auto",
        line="Je passe en mode Analyse.",
        left="organiser",  # the skill the switch left: the web names it without guessing
    )
    assert load_skill(Focus(), ANALYSER)[1].left is None  # type: ignore[union-attr]  # none was active
    assert load_skill(focus, ANALYSER) == (focus, None)  # already there: no change, no line
    assert load_skill(focus, None) == (focus, None)  # nothing to load: the skill stays (no off-topic rule)


def test_pinned_rene_stays_and_says_so() -> None:
    pinned = Focus(skill="organiser").pinned_to(True)
    focus, change = load_skill(pinned, ANALYSER)
    assert focus == pinned  # no switch
    assert change == SkillChange(
        name="organiser", pinned=True, by="rene", reason="auto", line="Je reste en Organisation (épinglée)."
    )
    assert change.left is None  # it stays: nothing is left
    assert change.note() is not None and "épinglée par la PO" in change.note()  # type: ignore[operator]


def test_the_end_event_unloads_the_skill_that_declares_it_never_while_pinned() -> None:
    focus, change = end_skill(Focus(skill="analyser"), "analysis_stopped")
    assert focus == Focus() and change == SkillChange(
        name=None,
        pinned=False,
        by="rene",
        reason="end",
        line="Je quitte le mode Analyse.",
        left="analyser",
        ended_on="analysis_stopped",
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
    assert change.left is None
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
        "left": None,
    }
    assert change.entry(3, "2026-12-04T09:00:00+00:00") == {
        "kind": "skill",
        "turn": 3,
        "at": "2026-12-04T09:00:00+00:00",
        **{k: v for k, v in change.event().items() if k != "type"},
    }


# ── A skill's own lines (rev 2 layer 4b, map §1.5 and §5.1 F): the story skill's entry and exits ────────────


def test_the_story_skill_enters_on_its_request_with_its_own_line() -> None:
    focus, change = load_skill(Focus(), STORY, subject="REQ-12")
    assert focus.skill == "story" and change is not None
    assert change.line == "Je passe en mode Story, pour REQ-12."
    assert change.event()["subject"] == "REQ-12"  # the chat writes the same line in English from it
    # no subject named: the generic line, and the change carries no subject
    plain = load_skill(Focus(), STORY)[1]
    assert plain is not None and plain.line == "Je passe en mode Story." and "subject" not in plain.event()
    # a skill without its own entry line ignores the subject
    analyse = load_skill(Focus(), ANALYSER, subject="FB-3")[1]
    assert analyse is not None and analyse.line == "Je passe en mode Analyse." and analyse.subject is None


@pytest.mark.parametrize(
    ("event", "ref", "line"),
    [
        ("story_pushed", "CAD-4", "La story est envoyée (CAD-4) : je quitte le mode Story."),
        ("story_rejected", None, "La story est rejetée : je quitte le mode Story."),
        ("story_deleted", None, "La story est supprimée : je quitte le mode Story."),
    ],
)
def test_the_story_skill_ends_on_its_outcome_with_its_own_line(
    event: str, ref: str | None, line: str
) -> None:
    focus, change = end_skill(Focus(skill="story"), event, ref)  # type: ignore[arg-type]
    assert focus == Focus() and change is not None
    assert (change.line, change.ended_on, change.ref, change.left) == (line, event, ref, "story")
    pinned = Focus(skill="story").pinned_to(True)
    assert end_skill(pinned, event, ref) == (pinned, None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "extra",
    [
        'entry_line: "Je passe en mode {mode}."\n',  # an entry line names its subject
        'entry_line: "Je passe en mode {mode}, pour {demande}."\n',  # only mode, sujet, ref
        'end_lines: {analysis_done: "Fini : {mode}."}\n',  # an end the skill does not declare
    ],
)
def test_a_skill_s_own_line_code_cannot_write_is_refused_at_load(extra: str) -> None:
    with pytest.raises(SkillError):
        unshipped_skill(extra=extra)
