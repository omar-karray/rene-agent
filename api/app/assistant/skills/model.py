"""A skill as code reads it from its `SKILL.md` (ADR-091). Pure: parsing and checks, no I/O.

The file is a YAML front matter between two `---` lines, then the body:

    ---
    name: organiser               # the command (`/organiser`) and the focus's `skill` value
    title: Organiser les demandes # French, shown in the chat's banner and listed in the system prompt
    description: …                # one line, French, listed in the system prompt
    version: 1                    # moves with any change to the body or the tools (rule 6's spirit)
    tools: [get_items, …]         # its tools: the set's it uses and those it adds (at most `MAX_TOOLS` added)
    mode: Organisation            # optional: the short name René's switch line says (« Je passe en mode … »)
    loads_on:                     # optional: the actions that load it by itself (rev 2 L6.2)
      - {kind: change, objects: [request, theme]}
    ends_on: [analysis_done]      # optional: the events that end it by itself (rev 2 L6.3)
    ---
    The method, in French, step by step, with its rules and invented examples.

The body is instructions written by the team (trusted, like a prompt file): it goes in the system part, never
customer text.

A skill adds tools and a method; it never takes the base actions away (ADR-112): while it is active, a turn
binds its list and the base proposals (`tools/sets/toolset.py`), the proposals when the router reads a
change (`graph/binding.py`). `MAX_TOOLS` counts what it adds, its own tools (`own_tools`): those of its list
the set does not bind outside a skill.

**Loaded and ended by itself** (rev 2 L6.2, L6.3, `skills/switch.py`). A skill declares its own triggers,
never a word list: `loads_on`, the actions that load it (the router's read of the PO's message, and the types
of the objects they named or pointed at); `ends_on`, the events that end it (`EndEvent`). A skill that
declares none is started and left by the PO only.
"""

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.assistant.refs import ObjectType
from app.core.yaml_io import safe_load

MAX_TOOLS = 7  # the tools one skill may add to the base set: a small model chooses well among few
MAX_LISTED = 16  # the tools one skill may list, the set's it uses included
_FRONT = re.compile(r"\A---\n(?P<front>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")


class SkillError(ValueError):
    """A `SKILL.md` that does not hold a valid skill: the registry refuses to load."""


# The events that end a skill by itself (rev 2 L6.3), each sent by the code that sees it happen: the guided
# analysis's queue gone through, or its « Arrêter ». Added, never renamed (a thread's entries keep them).
EndEvent = Literal["analysis_done", "analysis_stopped"]


class LoadTrigger(BaseModel):
    """An action that loads the skill by itself (rev 2 L6.2): the router reads the PO's message as `kind` (a
    change: a question never loads a skill), and every object they named or pointed at in it is of one of
    `objects` (at least one named). « analyse FB-12 »: a change on a feedback."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["change"]
    objects: frozenset[ObjectType] = Field(min_length=1)


class FrontMatter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    title: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=10, max_length=200)
    version: int = Field(ge=1)
    tools: list[str] = Field(min_length=1, max_length=MAX_LISTED)
    mode: str | None = Field(default=None, min_length=2, max_length=30)
    loads_on: list[LoadTrigger] = Field(default_factory=list)
    ends_on: list[EndEvent] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        if not NAME.match(value):
            raise ValueError(f"a skill's name is a lower-case word: {value!r}")
        return value

    @field_validator("description")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if "\n" in value.strip():
            raise ValueError("a skill's description is one line")
        return value.strip()

    @field_validator("tools")
    @classmethod
    def _unique(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("a tool is listed once")
        return value


@dataclass(frozen=True)
class Skill:
    """One skill: what the system prompt lists (title, description), what binds (tools), the method (body)."""

    name: str
    title: str
    description: str
    version: int
    tools: tuple[str, ...]
    body: str
    mode: str  # the short name René's switch line says: « Analyse » (its title when the file names none)
    loads_on: tuple[LoadTrigger, ...] = ()
    ends_on: tuple[EndEvent, ...] = ()

    @property
    def command(self) -> str:
        """How the PO starts it in the chat: « /organiser »."""
        return f"/{self.name}"

    @property
    def ref(self) -> str:
        """« organiser v1 »: how a run's stats name it."""
        return f"{self.name} v{self.version}"


def parse_skill(text: str) -> Skill:
    """A `SKILL.md` read into a `Skill`; `SkillError` with the reason when it is not one."""
    match = _FRONT.match(text.replace("\r\n", "\n"))
    if match is None:
        raise SkillError("a SKILL.md starts with a front matter between two --- lines")
    try:
        front = FrontMatter.model_validate(safe_load(match.group("front")))
    except (yaml.YAMLError, ValueError) as e:
        raise SkillError(f"invalid front matter: {e}") from e
    body = match.group("body").strip()
    if not body:
        raise SkillError(f"{front.name}: the body holds the method")
    return Skill(
        name=front.name,
        title=front.title,
        description=front.description,
        version=front.version,
        tools=tuple(front.tools),
        body=body,
        mode=front.mode or front.title,
        loads_on=tuple(front.loads_on),
        ends_on=tuple(dict.fromkeys(front.ends_on)),
    )


def own_tools(skill: Skill, base: Collection[str]) -> tuple[str, ...]:
    """The tools a skill adds: those of its list the set does not bind outside a skill (`base`: the set's
    read tools and the base proposals). What `MAX_TOOLS` counts."""
    return tuple(name for name in skill.tools if name not in base)


def check_size(skill: Skill, base: Collection[str]) -> None:
    """Refuses a skill that adds more than `MAX_TOOLS` tools to `base` (`SkillError`)."""
    added = own_tools(skill, base)
    if len(added) > MAX_TOOLS:
        raise SkillError(f"{skill.name}: {len(added)} tools of its own, at most {MAX_TOOLS}: {added}")
