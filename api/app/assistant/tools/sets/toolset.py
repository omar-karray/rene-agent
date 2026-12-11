"""Defines a tool set: the read tools a turn binds, and the set's own words around them (ADR-068, ADR-084).

A set names its tools, its **revision** (it moves when what the set's tools return or say changes, so a
bench answer is before or after a change by its run's `stats.toolset_revision`), and how code reads an
object the PO named before the model's first call (the prefetch, ADR-054): `reader`, the tool, and
`read_args`, its arguments for one key; the system prompt names the same tool (`prompt_slots`). `gists`
says in one line per read tool what it answers: the no-tool reminder lists them (`readers`), so a tool
added to a set without its line fails to build. The proposal tools (`writes/tools.py`) are bound only when
`ASSISTANT_WRITES` is on (D7): the base ones (`WRITE_TOOLS`: rename, priority, place, create) everywhere.
Inside a skill the PO started (`skills/`), a turn binds the skill's own list (the set's tools it chose and the
proposals only a skill carries, `SKILL_TOOLS`), then the base proposals: a skill adds tools, it never takes
the base actions away (ADR-112). `bound` composes a binding; whether a turn's holds the proposals is the
router's read (`graph/binding.py`, its table). What the tools' schemas weigh is the budget's `tools` block
(ADR-061).
"""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from app.assistant.memory.budget import estimate_tokens
from app.assistant.refs import ObjectRef
from app.assistant.tools.sets.names import ToolSetName
from app.assistant.tools.tool import Tool
from app.assistant.tools.writes.tools import SKILL_TOOLS as SKILL_TOOLS
from app.assistant.tools.writes.tools import WRITE_TOOLS as WRITE_TOOLS


@dataclass(frozen=True)
class ToolSet:
    """One named set of read tools, its revision, its prefetch reader and its words for the prompts."""

    name: ToolSetName
    revision: str  # « v2.2 »: what a run records beside the set's name (`stats.toolset_revision`)
    reads: Mapping[str, Tool]
    reader: str  # the tool code reads a named object with (the prefetch)
    read_args: Callable[[ObjectRef], dict[str, Any]]  # its arguments for one object
    # The system prompt's words for that tool (`assistant_system`): its name, its argument, what it holds;
    # and the call that searches René's docs (how the app and the console work).
    prompt_slots: Mapping[str, str]
    gists: Mapping[str, str]  # per read tool, what it answers: the no-tool reminder's lines (`readers`)

    def __post_init__(self) -> None:
        """Refuses a set whose gists do not name exactly its read tools."""
        if set(self.gists) != set(self.reads):
            raise ValueError(f"{self.name}: one gist per read tool, got {sorted(self.gists)}")

    def bound(self, writes: bool, skill: Sequence[str] | None = None) -> Mapping[str, Tool]:
        """The tools a turn binds: the read tools always, the base proposals when writes are on (D7). Inside a
        skill (`skills/`, its `tools` list): the skill's tools in its order (those of the set and the
        skill-only proposals, a proposal only when writes are on), then the base proposals."""
        base = WRITE_TOOLS if writes else {}
        if skill is None:
            return {**self.reads, **base}
        known = {**self.reads, **(SKILL_TOOLS if writes else {}), **base}
        return {**{name: known[name] for name in skill if name in known}, **base}

    def readers(self, bound: Mapping[str, Tool] | None = None) -> str:
        """The read tools and what each one answers, one line each, in the set's order (the reminder); only
        those `bound` holds when given (a skill's)."""
        names = [n for n in self.reads if bound is None or n in bound]
        return "\n".join(f"- `{name}` : {self.gists[name]}" for name in names)

    @property
    def read_tool(self) -> Tool:
        """The tool the prefetch reads a named object with."""
        return self.reads[self.reader]

    def tokens(self, writes: bool, skill: Sequence[str] | None = None) -> int:
        """The tool specs as the model server receives them, estimated: the budget's `tools`."""
        if skill is not None:
            return tool_tokens(self.bound(writes, skill))
        return self._tokens[writes]

    @cached_property
    def _tokens(self) -> dict[bool, int]:
        """The estimate for both bindings, computed once per set."""
        return {writes: tool_tokens(self.bound(writes)) for writes in (False, True)}


def tool_tokens(tools: Mapping[str, Tool]) -> int:
    """Bound tools' specs, estimated as the budget does (4 characters per token)."""
    return estimate_tokens(json.dumps([t.spec.schema() for t in tools.values()]))


# What the two sets share: René's own readers and the story.
RENE_GISTS = {
    "get_method": (
        "comment René analyse et classe (regroupement, RICE, MoSCoW, tri des bugs) : règles, formules, "
        "seuils du code"
    ),
    "get_activity": "l'activité de René (un traitement, une période), quand la question porte sur elle",
    "draft_story": "la user story d'une demande, seulement quand la PO en demande une",
}
