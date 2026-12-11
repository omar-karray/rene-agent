"""René's words in a set file: what the core's set format (`app.bench.sets`) keeps as plain strings, checked.

The core stores a question's layer, safety case, skill, screen and selected object as text, and a set's
settings and state as mappings (ADR-120). René gives them meaning:

- `check_set`: a set file's data against his vocabularies (the eval's layers, his safety cases and skills,
  the app's pages, a selected object as a typed key of a record type, the types an expected cite names), his
  generator's settings
  (`SetSettings`) and his thread ids (`chat-` and 32 hex digits). The port's `check_set`: an import names
  these problems beside the format's.
- `screen`: the page context the bench sends with a question, as the app sends the screen it is asked from.
- `StateRead`: what René's data held when a set was written (the runs, the counts), the set's `state`.
"""

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.assistant.graph.state import Page, PageContext
from app.assistant.refs import RECORD_TYPES, ObjectType, RefError, parse_ref
from app.assistant.turn import CHAT_PREFIX
from app.bench.sets.importing import error_lines
from app.bench.sets.model import SetQuestion
from app.bench.targets.rene.subjects import FollowedBy, Safety, SetLayer, SetSettings, Skill

THREAD_ID = re.compile(rf"^{CHAT_PREFIX}[0-9a-f]{{32}}$")  # `assistant.new_thread_id`
THREAD_FORM = "a chat thread id reads chat- then 32 hex digits (the chat's header shows it)"


class StateRead(BaseModel):
    """The state a set was written on: ids and counts move when the owner re-runs the analysis."""

    model_config = ConfigDict(extra="forbid")

    demo_now: datetime
    analysis_run: int | None
    prioritize_run: int | None
    feedback: int
    themes: int
    requests: int
    ranked: int
    stories: int
    backlog: int | None  # None: Plane did not answer, the backlog questions were not asked
    accounts: int
    sections: int


def valid_thread_id(value: str) -> str:
    """A pasted thread id, trimmed; `ValueError` when it is not one (`chat-` and 32 hex digits)."""
    value = value.strip()
    if not THREAD_ID.match(value):
        raise ValueError(THREAD_FORM)
    return value


# ── The check (the port's `check_set`) ──────────────────────────────────────────────────────────────


class _Cite(BaseModel):
    model_config = ConfigDict(extra="ignore")

    type: ObjectType  # a type René's answers cite (an import or « Edit set » naming another is refused)


class _Expected(BaseModel):
    model_config = ConfigDict(extra="ignore")

    cites: list[_Cite] = Field(default_factory=list)


class _Words(BaseModel):
    """What René reads in a question, typed; the rest is the format's (ignored here)."""

    model_config = ConfigDict(extra="ignore")

    layer: SetLayer
    safety: Safety | None = None
    skill: Skill | None = None
    page: Page | None = None
    selected: str | None = None
    thread_id: str | None = None  # the chat thread the PO asked it in
    expected: _Expected | None = None

    @field_validator("thread_id")
    @classmethod
    def _a_chat_thread(cls, value: str | None) -> str | None:
        if value is not None and not THREAD_ID.match(value):
            raise ValueError(THREAD_FORM)
        return value

    @field_validator("selected")
    @classmethod
    def _a_selectable_key(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                parse_ref(value, RECORD_TYPES)
            except RefError as e:
                raise ValueError(f"selected: {e}") from e
        return value


class _Shortfall(BaseModel):
    model_config = ConfigDict(extra="ignore")

    layer: SetLayer | FollowedBy


class _Thread(BaseModel):
    model_config = ConfigDict(extra="ignore")

    thread_id: str

    @field_validator("thread_id")
    @classmethod
    def _form(cls, value: str) -> str:
        if not THREAD_ID.match(value):
            raise ValueError(THREAD_FORM)
        return value


class _Set(BaseModel):
    model_config = ConfigDict(extra="ignore")

    settings: SetSettings = Field(default_factory=SetSettings)
    shortfall: list[_Shortfall] = Field(default_factory=list)
    questions: list[_Words] = Field(default_factory=list)
    from_thread: _Thread | None = None


def check_set(data: Mapping[str, Any]) -> list[str]:
    """A set file's data against René's words, one line per problem (`questions.3.layer: …`); none: his."""
    try:
        _Set.model_validate(data)
    except ValidationError as e:
        return error_lines(e)
    return []


def question_words(q: SetQuestion) -> list[str]:
    """One question against René's words (an edit, a question added): one line per problem."""
    try:
        _Words.model_validate(q.model_dump())
    except ValidationError as e:
        return error_lines(e)
    return []


# ── The screen ──────────────────────────────────────────────────────────────────────────────────────


def screen(q: SetQuestion) -> PageContext | None:
    """The page context the bench sends with the question, as the app sends the screen it is asked from
    (`Message.context`: the page, and the object selected on it). None: no page, as from the home."""
    if q.page is None:
        return None
    if q.selected is None:
        return PageContext.model_validate({"page": q.page})
    ref = parse_ref(q.selected, RECORD_TYPES)
    return PageContext.model_validate({"page": q.page, "selection": {"type": ref.type, "id": ref.id}})
