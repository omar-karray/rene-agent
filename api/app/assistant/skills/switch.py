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

**Auto-load** (`skill_to_load`, L6.2): from the router's read of the PO's message (its kind, and whether it
holds: code's own, or the model's at high or medium confidence) and the types of the objects they named or
pointed at in it; never from a word list. Each skill declares its triggers (`Skill.loads_on`); exactly one
skill must match, else none loads (two: the action is unclear). A question loads nothing.
**Unload** (`end_skill`, L6.3): on an event the skill declares (`Skill.ends_on`), never while pinned. No
other rule leaves a skill: the PO's « Quitter », or another skill loaded.
**Pinned never refuses work** (L6.4): the pin stops the switch only. The turn runs in the pinned skill, whose
binding keeps the base proposals (ADR-112), so a base action still runs; René says he stays.
"""

from collections.abc import Collection, Iterable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.assistant.memory.focus import Focus
from app.assistant.refs import ObjectType
from app.assistant.skills.model import EndEvent, Skill
from app.assistant.skills.registry import skill_named

By = Literal["po", "rene"]  # who changed the skill: the PO, or René's code
# Why: the PO started it, René's code loaded it on a clear action (or stayed, pinned), its end event, the PO
# left it, the PO pinned or unpinned it. Added, never renamed: a thread's entries keep them.
Reason = Literal["start", "auto", "end", "leave", "pin"]

SWITCH_LINE = "Je passe en mode {mode}."
STAY_LINE = "Je reste en {mode} (épinglée)."
END_LINE = "Je quitte le mode {mode}."


class SkillChange(BaseModel):
    """One change of the thread's skill, as the stream sends it and the thread keeps it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None  # the skill active after the change; None: none
    pinned: bool  # whether that skill is pinned
    by: By
    reason: Reason
    line: str | None  # René's line, in French; None for a change the PO made

    def event(self) -> dict[str, Any]:
        """The live event (`type: skill`); the hub adds its `seq` and `run_id`."""
        return {"type": "skill", **self.model_dump()}

    def entry(self, turn: int, at: str) -> dict[str, Any]:
        """The thread's entry, at its place among the turn's messages, for a reload."""
        return {"kind": "skill", "turn": turn, "at": at, **self.model_dump()}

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
    kind: str, holds: bool, named: Collection[ObjectType], skills: Iterable[Skill]
) -> Skill | None:
    """The skill the PO's action loads by itself: the one whose trigger matches the router's read (`kind`,
    `holds`) and the types of what they `named` or pointed at in the message; None when the read does not
    hold, nothing is named, or no skill or several match."""
    if not holds or not named:
        return None
    types = frozenset(named)
    found = [s for s in skills if any(t.kind == kind and types <= t.objects for t in s.loads_on)]
    return found[0] if len(found) == 1 else None


def load_skill(focus: Focus, wanted: Skill | None) -> tuple[Focus, SkillChange | None]:
    """René's switch to the skill the action loads (`skill_to_load`): the focus in it and his line; pinned in
    another, no switch and his line says he stays; nothing to load, or the skill already active: no change."""
    if wanted is None or wanted.name == focus.skill:
        return focus, None
    current = skill_named(focus.skill)
    if focus.pinned and current is not None:
        line = STAY_LINE.format(mode=current.mode)
        return focus, SkillChange(name=current.name, pinned=True, by="rene", reason="auto", line=line)
    line = SWITCH_LINE.format(mode=wanted.mode)
    return focus.in_skill(wanted.name), SkillChange(
        name=wanted.name, pinned=False, by="rene", reason="auto", line=line
    )


def end_skill(focus: Focus, event: EndEvent) -> tuple[Focus, SkillChange | None]:
    """The active skill left on one of its own end events, with René's line; pinned, or an event it does not
    declare: no change."""
    skill = skill_named(focus.skill)
    if skill is None or event not in skill.ends_on or focus.pinned:
        return focus, None
    line = END_LINE.format(mode=skill.mode)
    return focus.in_skill(None), SkillChange(name=None, pinned=False, by="rene", reason="end", line=line)
