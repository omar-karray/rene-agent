"""What a turn binds and says about skills (ADR-091, ADR-112): one place for the agent, the tools node, the
router and the views.

**The router decides the write tools** (rev 2 layer 3, ADR-112 amended): a turn binds the tools its intent
needs, read from `read_intent`'s typed answer (`state["intent"]`), never from the PO's words. One table,
`SCOPE_BY_KIND`, gives each intent kind its scope; a read that does not hold binds everything:

    reading (kind, confidence)              binds
    question, acknowledge, code/high/medium the read tools (inside a skill: the read tools of its list)
    change, what_if, docs, idem             the read tools and the write tools (inside a skill: its list)
    low confidence, refused, or no read     the read tools and the write tools: never strand the PO

A what-if and René's docs take code's own path (`read_intent`); when theirs falls back to the agent loop, the
loop binds as before. `ASSISTANT_WRITES` off (D7) still means no write tool at all: the table applies under
it. A small model chooses better among fewer tools, and a question's prompt drops the write tools' schemas
(the budget's `tools` block, ADR-061). A change misread as a question gets no write tool: René says he can
propose it if the PO asks (`read_intent.QUESTION_NOTE`), and the answer's check refuses any change announced
that no tool made (`answers/promises.py`).

**Skills.** The active skill is the focus's `skill` slot (`memory/focus.py`), set by code only (a command in
the PO's message, the skill API, a clear action: `skills/switch.py`). Inside one, the turn binds the skill's
own list (the set's tools it chose, the proposals only a skill carries), **then the base proposals**, both
under the table: a skill adds tools and a method, it never takes the base actions away (plan rule 4) when
the PO asks for a change. Skills are written in v2's tools (`get_items`, `list_items`…): on a set they are
not written in, a started skill is ignored, and the set's own tools and instructions stay.

Every shipped skill is checked at import against the set it is written in: at most `MAX_TOOLS` tools of its
own (`skills/model.own_tools`), so a skill cannot ship that would bind more than a small model chooses among.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final, Literal

from app.assistant.intent import Confidence, IntentKind, Source, read_holds
from app.assistant.memory.focus import focus_of
from app.assistant.skills.model import Skill, check_size
from app.assistant.skills.registry import SKILLS, skill_named
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v2 import V2
from app.assistant.tools.tool import Tool

SKILL_SETS = frozenset({"v2"})  # the tool sets the skills are written in

# What a turn binds of its set: the read tools alone, or with the write tools (the proposals). The label a
# run records (`stats.bound`).
Scope = Literal["reads", "reads+writes"]

# The table: per intent kind, for a read that holds (`scope_of`), what the turn binds.
SCOPE_BY_KIND: Final[Mapping[IntentKind, Scope]] = MappingProxyType(
    {
        "question": "reads",  # nothing to change: no write tool is needed
        "change": "reads+writes",  # the base proposals, and inside a skill its own
        "what_if": "reads+writes",  # code's own path; when it falls back to the loop, the loop as before
        "docs": "reads+writes",  # idem
        "acknowledge": "reads",  # « ok », « merci »: nothing to change (René logic 1)
    }
)
# A read that does not hold (low confidence, refused twice) or no read (the router off, a set it does not
# serve, a skill with writes off, `prepare` before the read): everything, as before the table.
UNSURE: Final[Scope] = "reads+writes"


def scope_of(kind: IntentKind, source: Source, confidence: Confidence | None) -> Scope:
    """The table's row for a read: its kind's when the read holds (code's own, or the model's at high or
    medium confidence), else `UNSURE` (low, or a read refused twice: no confidence)."""
    return SCOPE_BY_KIND[kind] if read_holds(source, confidence) else UNSURE


def turn_scope(state: Mapping[str, Any]) -> Scope:
    """The scope of this turn's read, as `read_intent` left it in the state (`intent.intent_record`); not read
    (`intent` None): `UNSURE`."""
    intent = state.get("intent")
    if intent is None:
        return UNSURE
    return scope_of(intent["kind"], intent["source"], intent.get("confidence"))


def active_skill(state: Mapping[str, Any], toolset: ToolSet) -> Skill | None:
    """The skill the thread is in, read from the focus; None outside one, on a set skills are not written
    in, or for a skill no longer shipped."""
    if toolset.name not in SKILL_SETS:
        return None
    return skill_named(focus_of(state).skill)


def bound_tools(toolset: ToolSet, writes: bool, skill: Skill | None, scope: Scope) -> Mapping[str, Tool]:
    """The tools a model call binds, by the table's `scope` and under `writes` (D7): the skill's list and the
    base proposals when one is active, else the set's; the write tools only when both allow them."""
    return toolset.bound(writes and scope == "reads+writes", None if skill is None else skill.tools)


def bound_scope(toolset: ToolSet, bound: Mapping[str, Tool]) -> Scope:
    """What a binding holds, as a run records it: `reads` when every tool is one of the set's read tools."""
    return "reads" if all(name in toolset.reads for name in bound) else "reads+writes"


for _skill in SKILLS.values():  # what the set binds outside a skill, writes on, is not a skill's own
    check_size(_skill, V2.bound(True))
