"""What a turn binds and says about skills (ADR-091, ADR-112): one place for the agent, the tools node and the
views.

The active skill is the focus's `skill` slot (`memory/focus.py`), set by code only (a command in the PO's
message, the skill API). Outside a skill, the turn binds the set's tools and, when writes are on, the base
proposals. Inside one, the skill's own list (the set's tools it chose, the proposals only a skill carries),
**then the base proposals**: a skill adds tools and a method, it never takes the base actions away (plan rule
4). Skills are written in v2's tools (`get_items`, `list_items`…): on a set they are not written in, a started
skill is ignored, and the set's own tools and instructions stay.

Every shipped skill is checked at import against the set it is written in: at most `MAX_TOOLS` tools of its
own (`skills/model.own_tools`), so a skill cannot ship that would bind more than a small model chooses among.
"""

from collections.abc import Mapping
from typing import Any

from app.assistant.memory.focus import focus_of
from app.assistant.skills.model import Skill, check_size
from app.assistant.skills.registry import SKILLS, skill_named
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.sets.v2 import V2
from app.assistant.tools.tool import Tool

SKILL_SETS = frozenset({"v2"})  # the tool sets the skills are written in


def active_skill(state: Mapping[str, Any], toolset: ToolSet) -> Skill | None:
    """The skill the thread is in, read from the focus; None outside one, on a set skills are not written
    in, or for a skill no longer shipped."""
    if toolset.name not in SKILL_SETS:
        return None
    return skill_named(focus_of(state).skill)


def bound_tools(toolset: ToolSet, writes: bool, skill: Skill | None) -> Mapping[str, Tool]:
    """The tools a model call binds: the skill's and the base proposals when one is active, else the set's."""
    return toolset.bound(writes, None if skill is None else skill.tools)


for _skill in SKILLS.values():  # what the set binds outside a skill, writes on, is not a skill's own
    check_size(_skill, V2.bound(True))
