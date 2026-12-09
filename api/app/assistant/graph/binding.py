"""What a turn binds and says about skills (ADR-091): one place for the agent, the tools node and the views.

The active skill is the focus's `skill` slot (`memory/focus.py`), set by code only (a command in the PO's
message, the skill API): inside it, the turn binds the skill's tools alone; outside, the set's tools. Skills
are written in v2's tools (`get_items`, `list_items`…): on the legacy v1 set a started skill is ignored (its
tools would bind nothing), and the set's own tools and instructions stay.
"""

from collections.abc import Mapping
from typing import Any

from app.assistant.memory.focus import focus_of
from app.assistant.skills.model import Skill
from app.assistant.skills.registry import skill_named
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.tool import Tool

SKILL_SETS = frozenset({"v2"})  # the tool sets the skills are written in


def active_skill(state: Mapping[str, Any], toolset: ToolSet) -> Skill | None:
    """The skill the thread is in, read from the focus; None outside one, on a set skills are not written
    in, or for a skill no longer shipped."""
    if toolset.name not in SKILL_SETS:
        return None
    return skill_named(focus_of(state).skill)


def bound_tools(toolset: ToolSet, writes: bool, skill: Skill | None) -> Mapping[str, Tool]:
    """The tools a model call binds: the skill's when one is active, else the set's."""
    return toolset.bound(writes, None if skill is None else skill.tools)
