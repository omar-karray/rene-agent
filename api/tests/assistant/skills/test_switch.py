"""The skill's switch by code (rev 2 L6, `app/assistant/skills/switch.py`), pure: which skill a clear action
loads, the end event that unloads (kept when the message names the skill's own objects), the PO's own
start, no line and no pin (ADR-127, René logic 2), and the triggers each skill declares in its own
`SKILL.md`. The mechanism is generic: a skill that ships nowhere (`support/skills.py`) proves it beside the
shipped ones."""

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
    SkillChange,
    acts_on,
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
    assert ANALYSER.ends_on == ("analysis_done", "analysis_stopped")
    assert ANALYSER.loads_on == ("analyse", "reanalyse")
    organise = ("merge", "move", "delete_request", "cleanup", "create_theme", "merge_theme", "delete_theme")
    assert (ORGANISER.loads_on, ORGANISER.ends_on) == (organise, ())
    # Point: started and left by the PO only (a question loads nothing; `/point` is the way in)
    assert (POINT.loads_on, POINT.ends_on) == ((), ())
    # Story (rev 2 layer 4b): its four actions; a story or a bug's sheet sent, set aside or deleted ends it
    assert set(STORY.loads_on) == STORY_ACTIONS
    assert STORY.ends_on == (
        "story_pushed",
        "story_set_aside",
        "story_deleted",
        "bug_pushed",
        "bug_set_aside",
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


def test_a_skill_with_no_trigger_is_started_and_left_by_the_po_only() -> None:
    bare = parse_skill(FRONT.format(name="nue") + "tools: [get_items]\n---\nLa méthode.")
    assert bare.loads_on == () and bare.ends_on == ()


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
        ("set_aside_story", True, ["story"], "story"),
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


# ── The switch and the end: no line, no pin (ADR-127) ──────────────────────────────────────────────────


def test_rene_switches_by_a_change_the_chip_follows_with_no_line() -> None:
    focus, change = load_skill(Focus(skill="organiser"), ANALYSER)
    assert focus.skill == "analyser"
    # the skill the switch left: the web names it without guessing
    assert change == SkillChange(name="analyser", by="rene", reason="auto", left="organiser")
    assert load_skill(Focus(), ANALYSER)[1].left is None  # type: ignore[union-attr]  # none was active
    assert load_skill(focus, ANALYSER) == (focus, None)  # already there: no change
    assert load_skill(focus, None) == (focus, None)  # nothing to load: the skill stays (no off-topic rule)
    assert change.note() == "le code a chargé la compétence « Analyser les retours » pour ce message"


def test_the_end_event_unloads_the_skill_that_declares_it() -> None:
    focus, change = end_skill(Focus(skill="analyser"), "analysis_stopped")
    assert focus == Focus() and change == SkillChange(
        name=None, by="rene", reason="end", left="analyser", ended_on="analysis_stopped"
    )
    assert change.note() is None
    assert end_skill(Focus(skill="organiser"), "analysis_done") == (Focus(skill="organiser"), None)
    assert end_skill(Focus(), "analysis_done") == (Focus(), None)


@pytest.mark.parametrize("event", ["story_pushed", "story_set_aside", "story_deleted", "bug_pushed"])
def test_the_story_skill_ends_on_its_outcome_unless_the_message_names_its_work(event: str) -> None:
    """« story REQ-295 » after a story was sent: a request, `draft_story`'s object: the skill goes on (the
    owner's thread: it left and came back in one turn). A question naming nothing, or a theme: it ends."""
    story = Focus(skill="story")
    assert end_skill(story, event, ["request"]) == (story, None)  # type: ignore[arg-type]
    assert end_skill(story, event, ["story"]) == (story, None)  # type: ignore[arg-type]
    for named in ([], ["theme"]):
        focus, change = end_skill(story, event, named)  # type: ignore[arg-type]
        assert focus == Focus() and change is not None and change.ended_on == event


def test_a_skill_acts_on_what_its_actions_take() -> None:
    assert acts_on(STORY, ["request"]) and acts_on(STORY, ["story"]) and not acts_on(STORY, [])
    assert not acts_on(STORY, ["request", "theme"]) and not acts_on(POINT, ["request"])
    assert acts_on(ANALYSER, ["feedback"]) and not acts_on(ANALYSER, ["request"])


def test_the_po_s_own_start_is_said_by_no_one() -> None:
    focus, change = start_skill(Focus(skill="organiser"), "analyser")
    assert focus.skill == "analyser"
    assert change == SkillChange(name="analyser", by="po", reason="start")
    assert change.left is None
    assert change.note() is None  # the caller says it (« la PO a lancé … »)
    assert start_skill(focus, "analyser") == (focus, None)


def test_the_change_carries_what_the_chip_needs_and_no_line() -> None:
    change = SkillChange(name="analyser", by="rene", reason="auto")
    assert change.event() == {
        "type": "skill",
        "name": "analyser",
        "by": "rene",
        "reason": "auto",
        "left": None,
    }
    assert change.entry(3, "2026-12-04T09:00:00+00:00") == {
        "kind": "skill",
        "turn": 3,
        "at": "2026-12-04T09:00:00+00:00",
        **{k: v for k, v in change.event().items() if k != "type"},
    }
    end = SkillChange(name=None, by="rene", reason="end", left="story", ended_on="story_pushed")
    assert end.event()["ended_on"] == "story_pushed"


@pytest.mark.parametrize(
    "extra",
    [
        'entry_line: "Je passe en mode {mode}, pour {sujet}."\n',  # the lines are gone (ADR-127)
        'end_lines: {analysis_done: "Fini."}\n',
        "holds_subject: true\n",  # no skill holds the subject
        "mode: Analyse\n",
    ],
)
def test_a_line_a_lock_or_a_mode_in_a_skill_file_is_refused_at_load(extra: str) -> None:
    with pytest.raises(SkillError):
        unshipped_skill(extra=extra)
