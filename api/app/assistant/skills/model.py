"""A skill as code reads it from its `SKILL.md` (ADR-091). Pure: parsing and checks, no I/O.

The file is a YAML front matter between two `---` lines, then the body:

    ---
    name: organiser               # the command (`/organiser`) and the focus's `skill` value
    title: Organiser les demandes # French, shown in the chat's banner and listed in the system prompt
    description: …                # one line, French, listed in the system prompt
    version: 1                    # moves with any change to the body or the tools (rule 6's spirit)
    tools: [get_items, …]         # its tools: the set's it uses and those it adds (at most `MAX_TOOLS` added)
    mode: Organisation            # optional: the short name René's switch line says (« Je passe en mode … »)
    loads_on: [merge, move]       # optional: the actions that load it by itself (rev 2 L6.2, `actions.py`)
    ends_on: [analysis_done]      # optional: the events that end it by itself (rev 2 L6.3)
    entry_line: "Je passe en mode {mode}, pour {sujet}."   # optional: its own entry line on a subject
    end_lines: {story_pushed: "La story est envoyée ({ref}) : je quitte le mode {mode}."}  # optional
    ---
    The method, in French, step by step, with its rules and invented examples.

The body is instructions written by the team (trusted, like a prompt file): it goes in the system part, never
customer text.

A skill adds tools and a method; it never takes the base actions away (ADR-112): while it is active, a turn
binds its list and the base proposals (`tools/sets/toolset.py`), the proposals when the router reads a
change (`graph/binding.py`). `MAX_TOOLS` counts what it adds, its own tools (`own_tools`): those of its list
the set does not bind outside a skill.

**Loaded and ended by itself** (rev 2 L6.2, L6.3, `skills/switch.py`). A skill declares its own triggers,
never a word list: `loads_on`, the actions that load it (`actions.IntentAction`: the router names the action
of the PO's change, and code checks it against the types of the objects they named or pointed at,
`actions.fit_action`); `ends_on`, the events that end it (`EndEvent`). An action loads one skill at most; a
skill that declares none is started and left by the PO only.

**Its own lines** (rev 2 layer 4b, conversation map §1.5): a skill may say its entry on the object it loads
for (`entry_line`, with `{mode}` and `{sujet}`, a key: « Je passe en mode Story, pour REQ-12. ») and its exit
on each end event (`end_lines`, with `{mode}` and `{ref}`, the key the end names: « La story est envoyée
(CAD-4) : je quitte le mode Story. »). Without them, `skills/switch.py`'s generic lines. French, the
transcript's; the chat writes each skill's in French or English from the change's data
(`web/lib/i18n/skill-switch-*.ts`).
"""

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.assistant.actions import UNCLEAR, IntentAction
from app.core.yaml_io import safe_load

MAX_TOOLS = 7  # the tools one skill may add to the base set: a small model chooses well among few
MAX_LISTED = 16  # the tools one skill may list, the set's it uses included
_FRONT = re.compile(r"\A---\n(?P<front>.*?)\n---\n(?P<body>.*)\Z", re.DOTALL)
NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")


class SkillError(ValueError):
    """A `SKILL.md` that does not hold a valid skill: the registry refuses to load."""


# The events that end a skill by itself (rev 2 L6.3), each sent by the code that sees it happen: the guided
# analysis's queue gone through, or its « Arrêter »; the story sent, rejected or deleted (rev 2 layer 4b,
# `skills/story/ends.py`), and a bug's sheet the same (ADR-123). Added, never renamed (a thread's entries keep
# them).
EndEvent = Literal[
    "analysis_done",
    "analysis_stopped",
    "story_pushed",
    "story_rejected",
    "story_deleted",
    "bug_pushed",
    "bug_rejected",
    "bug_deleted",
]
LINE_FIELDS = frozenset(
    {"mode", "sujet", "ref"}
)  # what a skill's own line may name (`entry_line`, `end_lines`)
_FIELD = re.compile(r"{(\w*)}")


class FrontMatter(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    title: str = Field(min_length=3, max_length=60)
    description: str = Field(min_length=10, max_length=200)
    version: int = Field(ge=1)
    tools: list[str] = Field(min_length=1, max_length=MAX_LISTED)
    mode: str | None = Field(default=None, min_length=2, max_length=30)
    loads_on: list[IntentAction] = Field(default_factory=list)
    ends_on: list[EndEvent] = Field(default_factory=list)
    entry_line: str | None = Field(default=None, min_length=10, max_length=120)
    end_lines: dict[EndEvent, str] = Field(default_factory=dict)
    holds_subject: bool = False

    @field_validator("entry_line")
    @classmethod
    def _entry(cls, value: str | None) -> str | None:
        return None if value is None else _line(value, required={"sujet"})

    @field_validator("end_lines")
    @classmethod
    def _ends(cls, value: dict[EndEvent, str]) -> dict[EndEvent, str]:
        return {event: _line(line, required=set()) for event, line in value.items()}

    @model_validator(mode="after")
    def _lines_end_declared_events(self) -> "FrontMatter":
        if undeclared := set(self.end_lines) - set(self.ends_on):
            raise ValueError(f"an end line for an event the skill does not end on: {sorted(undeclared)}")
        return self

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

    @field_validator("loads_on")
    @classmethod
    def _actions(cls, value: list[IntentAction]) -> list[IntentAction]:
        if UNCLEAR in value:
            raise ValueError("an unclear action loads nothing")
        if len(set(value)) != len(value):
            raise ValueError("an action is listed once")
        return value


def _line(text: str, required: set[str]) -> str:
    """A skill's own line: one line, naming only `LINE_FIELDS`, `required` among them."""
    if "\n" in text.strip():
        raise ValueError("a skill's line is one line")
    named = set(_FIELD.findall(text))
    if unknown := named - LINE_FIELDS:
        raise ValueError(f"a skill's line names only {sorted(LINE_FIELDS)}: {sorted(unknown)}")
    if missing := required - named:
        raise ValueError(f"this line names {sorted(missing)}")
    return text.strip()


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
    loads_on: tuple[IntentAction, ...] = ()
    ends_on: tuple[EndEvent, ...] = ()
    entry_line: str | None = None  # its entry on a subject (`{mode}`, `{sujet}`); None: the generic one
    end_lines: tuple[tuple[EndEvent, str], ...] = ()  # its exit per end event (`{mode}`, `{ref}`)
    # The subject is the skill's work (the feedback analysed, the request whose story is drafted): the PO's
    # chips cannot change it while the skill runs (owner, 2026-12-12); leaving the skill frees it.
    holds_subject: bool = False

    def end_line(self, event: EndEvent) -> str | None:
        """Its own exit line for `event`, unformatted; None: the generic one."""
        return dict(self.end_lines).get(event)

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
        entry_line=front.entry_line,
        end_lines=tuple(front.end_lines.items()),
        holds_subject=front.holds_subject,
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
