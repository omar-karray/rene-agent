"""Defines a tool set: the read tools a turn binds, and the set's own words around them (ADR-068, ADR-084).

A set names its tools, its **revision** (it moves when what the set's tools return or say changes, so a
bench answer is before or after a change by its run's `stats.toolset_revision`), and how code reads an
object the PO named before the model's first call (the prefetch, ADR-054): `reader`, the tool, and
`read_args`, its arguments for one key; the system prompt names the same tool (`prompt_slots`). `gists`
says in one line per read tool what it answers: the no-tool reminder lists them (`readers`), so a tool
added to a set without its line fails to build. The write tools (`propose_rename`, `propose_priority`) are
the same in both sets, bound only when `ASSISTANT_WRITES` is on (D7). Inside a skill the PO started
(`skills/`), a turn binds only the skill's tools, among them the proposals no base set carries
(`SKILL_TOOLS`: merge, move, delete; ADR-091). What the tools' schemas weigh is the budget's `tools` block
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
from app.assistant.tools.writes.organise import (
    ProposeDeleteArgs,
    ProposeMergeArgs,
    ProposeMoveArgs,
    propose_delete,
    propose_merge,
    propose_move,
)
from app.assistant.tools.writes.priority import ProposePriorityArgs, propose_priority
from app.assistant.tools.writes.rename import ProposeRenameArgs, propose_rename
from app.core.llm import ToolSpec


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
        """The tools a turn binds: the read tools always; the write tools only when writes are on (D7). Inside
        a skill (`skills/`, its `tools` list), only the skill's tools, in its order: those of the set, the
        write tools and the skill-only proposals (`SKILL_TOOLS`), a write one only when writes are on."""
        if skill is None:
            return {**self.reads, **WRITE_TOOLS} if writes else self.reads
        known = {**self.reads, **WRITE_TOOLS, **SKILL_TOOLS}
        return {
            name: known[name]
            for name in skill
            if name in known and (writes or (name not in WRITE_TOOLS and name not in SKILL_TOOLS))
        }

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


# The write tool (ADR-063), bound only when `ASSISTANT_WRITES` is on (D7): it writes a proposal, not a change.
WRITE_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "propose_rename",
                "Propose à la PO de renommer une demande (REQ-<n>) ou un thème (TH-<n>) : la proposition "
                "s'affiche avec Appliquer, Modifier, Ignorer, et rien ne change sans sa décision. Seulement "
                "si la PO demande un renommage dans son message, pour un objet qu'elle a nommé.",
                ProposeRenameArgs,
            ),
            propose_rename,
            returns="target",  # the request or theme the proposal renames
        ),
        Tool(
            ToolSpec(
                "propose_priority",
                "Propose à la PO de changer la priorité d'une demande REQ-<n> : un autre niveau d'Impact, un "
                "autre Effort en points, un autre plafond MoSCoW, ou une épingle sur le prochain sprint "
                "(sprint), avec la raison (note). Le code calcule ce "
                "que le changement déplacerait dans le plan ; la proposition s'affiche avec Appliquer et "
                "Ignorer, et rien ne change sans sa décision. Seulement si la PO demande un changement de "
                "priorité dans son message (« passe REQ-<n> en Should »), jamais pour un bug ; pour « et si "
                "… ? », simulate_ranking.",
                ProposePriorityArgs,
            ),
            propose_priority,
            returns=None,  # acted on, by keys other than `ref`: the focus does not move
        ),
    )
}

# The proposals bound only inside the skill « Organiser les demandes » (`skills/organiser/SKILL.md`), when
# writes are on: the base set never carries them (the tool budget, ADR-091).
SKILL_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "propose_merge",
                "Propose à la PO de fusionner deux demandes : absorbed (REQ-<n>) disparaît, ses besoins "
                "rejoignent into (REQ-<m>). Rien ne change sans sa décision. Une demande qui porte une story "
                "ou une priorité fixée par la PO ne disparaît jamais.",
                ProposeMergeArgs,
            ),
            propose_merge,
            returns=None,  # acted on: the focus does not move
        ),
        Tool(
            ToolSpec(
                "propose_move",
                "Propose à la PO de déplacer une demande REQ-<n> vers un autre thème TH-<m>. Rien ne change "
                "sans sa décision.",
                ProposeMoveArgs,
            ),
            propose_move,
            returns=None,
        ),
        Tool(
            ToolSpec(
                "propose_delete",
                "Propose à la PO de retirer une demande REQ-<n> qui n'en est pas une (« Pas une demande ») : "
                "elle disparaît, ses besoins sont mis de côté. Rien ne change sans sa décision.",
                ProposeDeleteArgs,
            ),
            propose_delete,
            returns=None,
        ),
    )
}
