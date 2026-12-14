"""Changes the thread's skill by code (rev 2 L6): the PO's start, the load on a clear action, the end on the
skill's own event. Pure: no I/O, no model.

    change                                         by     reason
    the PO starts one in a message (command, a     po     start
      guided button)
    a clear action loads one (`load_skill`)        rene   auto
    its end event (`end_skill`)                    rene   end
    the PO starts or leaves it with the API        po     start, leave: between turns, no stream is open;
                                                          the route's answer is the change

**Said by no line** (ADR-127 (1), René logic 2): a change made in a turn is a `skill` event on the turn's
stream, so the composer's chip follows it at once, and an entry in the thread (`SkillChange`) for its
record; the chat writes nothing for it. The skill shows as the chip, never as « Je passe en mode … ». The
model reads René's own change as a trusted note (`note`).

**Auto-load** (`skill_to_load`, L6.2): from the router's read of the PO's change: the action it names
(`actions.IntentAction`, a closed list in product words) and whether the read holds (code's own, or the
model's at high or medium confidence), checked by code against the types of the objects they named or pointed
at in the message (`actions.fit_action`: « analyse REQ-12 » is no analysis); never from a word list. Each
skill declares the actions that load it (`Skill.loads_on`); exactly one skill must match, else none loads. An
active skill that makes the change itself (its list holds the action's tool, `actions.PROPOSED_WITH`) stays: a
need corrected inside « Analyser les retours » never leaves the analysis. `unclear`, a question, a read that
does not hold: nothing loads. A base action (rename, a new request, a feedback out of the analysis or back in)
loads nothing either: it is bound in every turn (ADR-112).
**Unload** (`end_skill`, L6.3): on an event the skill declares (`Skill.ends_on`), unless the PO's message
names an object the skill acts on (`acts_on`: « story REQ-295 » after a story was sent keeps « Rédiger les
stories »). No other rule leaves a skill: the PO's « Quitter », or another skill loaded.

The pin (rev 2 L6.4) is gone with the lines (ADR-127 (2), René logic 2): René switches on a clear action, the
PO leaves with « Quitter ». A thread's entries written before keep their `pinned` and `line`: the chat
ignores them.
"""

from collections.abc import Collection, Iterable
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.assistant.actions import PROPOSED_WITH, UNCLEAR, IntentAction, fit_action
from app.assistant.memory.focus import Focus
from app.assistant.skills.model import EndEvent, Skill
from app.assistant.skills.registry import skill_named

By = Literal["po", "rene"]  # who changed the skill: the PO, or René's code
# Why: the PO started it, René's code loaded it on a clear action, its end event, the PO left it.
Reason = Literal["start", "auto", "end", "leave"]


class SkillChange(BaseModel):
    """One change of the thread's skill, as the stream sends it and the thread keeps it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str | None  # the skill active after the change; None: none
    by: By
    reason: Reason
    # the skill the change leaves: set on an end and on René's switch from another skill, else None (the web
    # names it without guessing: an end's `name` is None)
    left: str | None = None
    ended_on: EndEvent | None = None  # the end event, on an end (`reason: end`)

    def event(self) -> dict[str, Any]:
        """The live event (`type: skill`); the hub adds its `seq` and `run_id`."""
        return {"type": "skill", **self._shown()}

    def entry(self, turn: int, at: str) -> dict[str, Any]:
        """The thread's entry, at its place among the turn's messages, for its record (none is drawn)."""
        return {"kind": "skill", "turn": turn, "at": at, **self._shown()}

    def _shown(self) -> dict[str, Any]:
        """The change as the chat reads it: its end event only on an end."""
        return self.model_dump(exclude=set() if self.ended_on is not None else {"ended_on"})

    def note(self) -> str | None:
        """What the model is told of René's load, as a trusted note of the turn; None for any other change
        (the PO's own: its caller says it, « la PO a lancé … »; an end: the skill's tools are gone)."""
        skill = skill_named(self.name)
        if self.by != "rene" or self.reason != "auto" or skill is None:
            return None
        return f"le code a chargé la compétence « {skill.title} » pour ce message"


def start_skill(focus: Focus, name: str) -> tuple[Focus, SkillChange | None]:
    """The PO starts a skill in their message (a command, a guided button): the focus in it, and the change;
    the same skill again changes nothing."""
    if focus.skill == name:
        return focus, None
    return focus.in_skill(name), SkillChange(name=name, by="po", reason="start")


def skill_to_load(
    action: IntentAction | None,
    holds: bool,
    named: Collection[str],
    skills: Iterable[Skill],
    active: Skill | None = None,
) -> Skill | None:
    """The skill the PO's change loads by itself: the one that declares its `action`, once code kept the
    action against the types of what they `named` or pointed at in the message (`fit_action`); None when the
    read does not hold, the action is unclear or none (not a change), the `active` skill makes the change
    itself (its tools hold the action's, `PROPOSED_WITH`), or no skill or several declare it."""
    if not holds or action is None:
        return None
    kept = fit_action(action, named)
    if kept == UNCLEAR:
        return None
    if active is not None and PROPOSED_WITH.get(kept) in active.tools:
        return None
    found = [s for s in skills if kept in s.loads_on]
    return found[0] if len(found) == 1 else None


def load_skill(focus: Focus, wanted: Skill | None) -> tuple[Focus, SkillChange | None]:
    """René's switch to the skill the action loads (`skill_to_load`): the focus in it and the change; nothing
    to load, or the skill already active: no change."""
    if wanted is None or wanted.name == focus.skill:
        return focus, None
    change = SkillChange(name=wanted.name, by="rene", reason="auto", left=focus.skill)
    return focus.in_skill(wanted.name), change


def acts_on(skill: Skill, named: Collection[str]) -> bool:
    """Whether the PO's message names an object the skill works on: one of its actions fits the types they
    named (`fit_action`), and they named one: « story REQ-295 » names a request, `draft_story`'s object."""
    return bool(named) and any(fit_action(action, named) == action for action in skill.loads_on)


def end_skill(focus: Focus, event: EndEvent, named: Collection[str] = ()) -> tuple[Focus, SkillChange | None]:
    """The active skill left on one of its own end events; an event it does not declare, or a message that
    names an object it acts on (`acts_on`, the types the PO named): no change, the skill goes on."""
    skill = skill_named(focus.skill)
    if skill is None or event not in skill.ends_on or acts_on(skill, named):
        return focus, None
    change = SkillChange(name=None, by="rene", reason="end", left=skill.name, ended_on=event)
    return focus.in_skill(None), change
