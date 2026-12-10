"""A skill as code reads it from its `SKILL.md` (ADR-091). Pure: parsing and checks, no I/O.

The file is a YAML front matter between two `---` lines, then the body:

    ---
    name: organiser               # the command (`/organiser`) and the focus's `skill` value
    title: Organiser les demandes # French, shown in the chat's banner and listed in the system prompt
    description: …                # one line, French, listed in the system prompt
    version: 1                    # moves with any change to the body or the tools (rule 6's spirit)
    tools: [get_items, …]         # the tools bound while it is active, at most `MAX_TOOLS`
    ---
    The method, in French, step by step, with its rules and invented examples.

The body is instructions written by the team (trusted, like a prompt file): it goes in the system part, never
customer text.
"""

import re
from dataclasses import dataclass

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.yaml_io import safe_load

MAX_TOOLS = 7  # the tools one skill may bind: a small model chooses well among few
_FRONT = re.compile(r"\A---\n(?P<front>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")


class SkillError(ValueError):
    """A `SKILL.md` that does not hold a valid skill: the registry refuses to load."""


class FrontMatter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    title: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=10, max_length=200)
    version: int = Field(ge=1)
    tools: list[str] = Field(min_length=1, max_length=MAX_TOOLS)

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
    )
