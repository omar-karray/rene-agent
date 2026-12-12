"""Changes the thread's skill by code (rev 2 L6): the PO's start, the load on a clear action, the end on the
skill's own event, the pin that stops both, and the line René says. Pure: no I/O, no model.

    change                                         by     reason  line (French, the transcript's)
    the PO starts one in a message (command, a     po     start   none: they did it themselves
      guided button)
    a clear action loads one (`load_skill`)        rene   auto    « Je passe en mode Analyse. »
    … while another is pinned: no switch           rene   auto    « Je reste en Organisation (épinglée). »
    its end event (`end_skill`)                    rene   end     « Je quitte le mode Analyse. »
    the PO starts, leaves or pins it with the API  po     start, leave, pin: between turns, no stream is open;
                                                                  the route's answer is the change

A change made in a turn is a `skill` event on the turn's stream and an entry in the thread (`SkillChange`):
code's line for the PO, never an AIMessage and never the model's words; the model reads it as a trusted note
(`note`). The chat writes the line in French or English from the change's data (`web/lib/i18n/`); `line` is
the French one, the transcript's.

**Auto-load** (`skill_to_load`, L6.2): from the router's read of the PO's change: the action it names
(`actions.IntentAction`, a closed list in product words) and whether the read holds (code's own, or the
model's at high or medium confidence), checked by code against the types of the objects they named or
pointed at in the message (`actions.fit_action`: « analyse REQ-12 » is no analysis); never from a word list.
Each skill declares the actions that load it (`Skill.loads_on`); exactly one skill must match, else none
loads. `unclear`, a question, a read that does not hold: nothing loads. A base action (rename, a new request,
a feedback out of the analysis or back in) loads nothing either: it is bound in every turn (ADR-112).
**Unload** (`end_skill`, L6.3): on an event the skill declares (`Skill.ends_on`), never while pinned. No
other rule leaves a skill: the PO's « Quitter », or another skill loaded.
**A skill's own lines** (rev 2 layer 4b, map §1.5): on a subject, the skill's `entry_line` (« Je passe en mode
Story, pour REQ-12. »); on an end event, its `end_lines` line (« La story est envoyée (CAD-4) : je quitte le
mode Story. »); the change carries the `subject`, the event (`ended_on`) and its `ref` so the chat writes the
same line in either language.
**Pinned never refuses work** (L6.4): the pin stops the switch only. The turn runs in the pinned skill, whose
binding keeps the base proposals (ADR-112), so a base action still runs; René says he stays.
"""

from collections.abc import Collection, Iterable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.assistant.actions import UNCLEAR, IntentAction, fit_action
from app.assistant.memory.focus import Focus
from app.assistant.skills.model import EndEvent, Skill
from app.assistant.skills.registry import skill_named

By = Literal["po", "rene"]  # who changed the skill: the PO, or René's code
# Why: the PO started it, René's code loaded it on a clear action (or stayed, pinned), its end event, the PO
# left it, the PO pinned or unpinned it. Added, never renamed: a thread's entries keep them.
Reason = Literal["start", "auto", "end", "leave", "pin"]

SWITCH_LINE = "Je passe en mode {mode}."
STAY_LINE = "Je reste en {mode} (épinglée)."
END_LINE = "Je quitte le mode {mode}."
OWN_LINE_FIELDS = ("subject", "ended_on", "ref")  # what a skill's own line adds to a change (rev 2 layer 4b)


class SkillChange(BaseModel):
    """One change of the thread's skill, as the stream sends it and the thread keeps it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None  # the skill active after the change; None: none
    pinned: bool  # whether that skill is pinned
    by: By
    reason: Reason
    line: str | None  # René's line, in French; None for a change the PO made
    # the skill the change leaves: set on an end and on René's switch from another skill, else None (the web
    # names it without guessing: an end's `name` is None)
    left: str | None = None
    subject: str | None = None  # the key the skill loads for (« REQ-12 »), when its own entry line names it
    ended_on: EndEvent | None = None  # the end event, on an end (`reason: end`)
    ref: str | None = None  # the key that end names (a sent story's Plane item, « CAD-4 »)

    def event(self) -> dict[str, Any]:
        """The live event (`type: skill`); the hub adds its `seq` and `run_id`."""
        return {"type": "skill", **self._shown()}

    def entry(self, turn: int, at: str) -> dict[str, Any]:
        """The thread's entry, at its place among the turn's messages, for a reload."""
        return {"kind": "skill", "turn": turn, "at": at, **self._shown()}

    def _shown(self) -> dict[str, Any]:
        """The change as the chat reads it: a skill's own line's fields only when it has them."""
        return self.model_dump(exclude={k for k in OWN_LINE_FIELDS if getattr(self, k) is None})

    def note(self) -> str | None:
        """What the model is told of René's change, as a trusted note of the turn; None for the PO's own (its
        caller says it, « la PO a lancé … »)."""
        skill = skill_named(self.name)
        if self.line is None or skill is None:
            return None
        if self.reason == "auto" and self.pinned:
            return (
                f"la compétence « {skill.title} » est épinglée par la PO : le code n'en change pas, et tu "
                "fais quand même ce qu'elle demande avec les outils que tu as "
                f"(dit à la PO : « {self.line} »)"
            )
        return (
            f"le code a chargé la compétence « {skill.title} » pour ce message "
            f"(dit à la PO : « {self.line} »)"
        )


def start_skill(focus: Focus, name: str) -> tuple[Focus, SkillChange | None]:
    """The PO starts a skill in their message (a command, a guided button): the focus in it, unpinned, and the
    change; the same skill again changes nothing. Their own act: no pin stops it."""
    if focus.skill == name:
        return focus, None
    started = focus.in_skill(name)
    return started, SkillChange(name=name, pinned=False, by="po", reason="start", line=None)


def skill_to_load(
    action: IntentAction | None, holds: bool, named: Collection[str], skills: Iterable[Skill]
) -> Skill | None:
    """The skill the PO's change loads by itself: the one that declares its `action`, once code kept the
    action against the types of what they `named` or pointed at in the message (`fit_action`); None when the
    read does not hold, the action is unclear or none (not a change), or no skill or several declare it."""
    if not holds or action is None:
        return None
    kept = fit_action(action, named)
    if kept == UNCLEAR:
        return None
    found = [s for s in skills if kept in s.loads_on]
    return found[0] if len(found) == 1 else None


def load_skill(
    focus: Focus, wanted: Skill | None, subject: str | None = None
) -> tuple[Focus, SkillChange | None]:
    """René's switch to the skill the action loads (`skill_to_load`): the focus in it and his line (the
    skill's own on its `subject`, a key, when it has one); pinned in another, no switch and his line says he
    stays; nothing to load, or the skill already active: no change."""
    if wanted is None or wanted.name == focus.skill:
        return focus, None
    current = skill_named(focus.skill)
    if focus.pinned and current is not None:
        line = STAY_LINE.format(mode=current.mode)
        return focus, SkillChange(name=current.name, pinned=True, by="rene", reason="auto", line=line)
    on = subject if wanted.entry_line is not None else None
    line = SWITCH_LINE.format(mode=wanted.mode) if on is None else entry_line(wanted, on)
    return focus.in_skill(wanted.name), SkillChange(
        name=wanted.name, pinned=False, by="rene", reason="auto", line=line, left=focus.skill, subject=on
    )


def entry_line(skill: Skill, subject: str) -> str:
    """The skill's own entry line on `subject` (a key); its generic one when it has none."""
    if skill.entry_line is None:
        return SWITCH_LINE.format(mode=skill.mode)
    return skill.entry_line.format(mode=skill.mode, sujet=subject)


def end_skill(focus: Focus, event: EndEvent, ref: str | None = None) -> tuple[Focus, SkillChange | None]:
    """The active skill left on one of its own end events, with René's line (the skill's own for that event,
    naming `ref` when the end names a key); pinned, or an event it does not declare: no change."""
    skill = skill_named(focus.skill)
    if skill is None or event not in skill.ends_on or focus.pinned:
        return focus, None
    own = skill.end_line(event)
    line = END_LINE.format(mode=skill.mode) if own is None else own.format(mode=skill.mode, ref=ref or "")
    return focus.in_skill(None), SkillChange(
        name=None, pinned=False, by="rene", reason="end", line=line, left=skill.name, ended_on=event, ref=ref
    )
