"""The bench's records as the API shows them, and the small rules that read them. Pure: no I/O.

A **session** is one model asked a question set (ADR-120): `provider` and `model` fixed at creation, with the
mode (alone, or one conversation), a generated `name` the PO may change and a free `description`. A
`recorded` session holds a real thread's answers (a thread set, TC.31): no run, never asked.

An **answer** is one row per question and attempt: a relaunch is a new row, so a question's history stays
stays. The row keeps its own copy of the question sent and of the answer, the typed keys it cited, the tool
calls, time and tokens, and points at its run (SET NULL) and its thread (as text). `run_stats`: the run row's
`stats`, read joined and never served: the target reads its own facts there (`BenchTarget.variant`, its
checker, its trace). A turn that ends with no answer says why (`error_kind`, ADR-096): only the target's own
failure (`rene`) is a fail; the others are « not answered », the model never had its chance.

The PO writes per question (`Notes`: the text as edited, the answer they expect, an observation), per answer
(`Grading`: a grade from 1 to 5 and a comment, `grade.py`).
"""

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.bench.grade import GradeValue
from app.db.models import BenchErrorKind, BenchMode, BenchStatus

Pending = Literal["queued", "running"]  # what this process does with a (session, question) now
SessionState = Literal["running", "done", "stopped"]

QUESTION_CHARS = 2000  # a question the PO edits, as long as a chat message may be
NOTE_CHARS = 4000
DESCRIPTION_CHARS = 2000
STOPPED = "stopped by the PO"
INTERRUPTED = "interrupted: the API stopped during the turn"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ── Rows, as the API shows them ─────────────────────────────────────────────────────────────────────


class SessionView(BaseModel):
    id: int
    set_id: str
    name: str
    description: str | None
    provider: str
    model: str
    mode: BenchMode
    recorded: bool
    created_at: datetime
    updated_at: datetime
    answers: int = 0  # every attempt


class AnswerView(BaseModel):
    """One answer, as stored (`bench_answer`)."""

    id: int
    session_id: int
    question_id: str
    provider: str
    model: str
    question: str  # the text sent, its own copy
    thread_id: str | None
    turn: int  # its place in its thread: 1 when asked alone (or refused before it reached one)
    run_id: int | None
    status: BenchStatus
    answer: str | None
    refs: list[str]
    tools: list[dict[str, Any]]
    seconds: float | None
    input_tokens: int | None
    output_tokens: int | None
    error: str | None
    error_kind: BenchErrorKind | None = None  # why a failed or stopped turn has no answer (ADR-096)
    grade: int | None = None
    comment: str | None = None
    asked_at: datetime
    variant: str | None = None  # what the target says it ran with beyond the model (`BenchTarget.variant`)
    run_stats: dict[str, Any] = Field(default_factory=dict, exclude=True)  # the target's to read

    @computed_field  # type: ignore[prop-decorator]
    @property
    def tool_count(self) -> int:
        """The tool calls the turn made, as the chat view counts them."""
        return len(self.tools)


class NewSession(BaseModel):
    """A session about to be written: every check has passed."""

    set_id: str
    name: str
    description: str | None
    provider: str
    model: str
    mode: BenchMode
    recorded: bool = False


class NewAnswer(BaseModel):
    """The row the runner opens when a turn starts (running), or writes at once when the turn was refused."""

    session_id: int
    question_id: str
    provider: str
    model: str
    question: str
    thread_id: str | None = None
    turn: int = 1
    run_id: int | None = None
    status: BenchStatus = BenchStatus.RUNNING
    error: str | None = None
    error_kind: BenchErrorKind | None = None


class KeptAnswer(NewAnswer):
    """A row written whole at once: a recorded answer of a thread set (TC.31). Never a turn of the bench."""

    answer: str | None = None
    refs: list[str] = Field(default_factory=list)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class SessionActivity(BaseModel):
    """A session with turns queued or running in this process: the console's dots read it."""

    session_id: int
    set_id: str
    queued: int = 0
    running: int = 0


# ── What the PO writes ──────────────────────────────────────────────────────────────────────────────


class Notes(_Strict):
    """What the PO writes about a question. `text`: the question as edited, None for the set's own."""

    text: str | None = Field(default=None, max_length=QUESTION_CHARS)
    expected: str | None = Field(default=None, max_length=NOTE_CHARS)
    observation: str | None = Field(default=None, max_length=NOTE_CHARS)


class NoteView(Notes):
    question_id: str
    updated_at: datetime


class Grading(_Strict):
    """The PO's grade of one answer (1 to 5) and why; both replaced at once (null clears)."""

    grade: GradeValue | None = None
    comment: str | None = Field(default=None, max_length=NOTE_CHARS)


# ── Reading them ────────────────────────────────────────────────────────────────────────────────────


def clean(value: str | None) -> str | None:
    """A field the PO typed: trimmed; empty is no value."""
    return (value or "").strip() or None


def edited_text(typed: str | None, set_text: str) -> str | None:
    """The question as the PO edited it; None when it is the set's own (nothing to keep)."""
    text = clean(typed)
    return None if text is None or text == set_text.strip() else text


def text_to_send(set_text: str, note: NoteView | None) -> str:
    """What a launch sends: the PO's edit of the question, else the set's own text."""
    return note.text if note is not None and note.text is not None else set_text


def in_order(answers: Iterable[AnswerView]) -> list[AnswerView]:
    return sorted(answers, key=lambda a: (a.asked_at, a.id))


def by_question(answers: Iterable[AnswerView]) -> dict[str, list[AnswerView]]:
    """Each question's attempts, oldest first."""
    out: dict[str, list[AnswerView]] = {}
    for a in in_order(answers):
        out.setdefault(a.question_id, []).append(a)
    return out


def latest(answers: Iterable[AnswerView]) -> dict[str, AnswerView]:
    """Each question's latest attempt: what code checks and the PO grades."""
    return {qid: rows[-1] for qid, rows in by_question(answers).items()}


def threads_of(answers: Iterable[AnswerView], mode: BenchMode) -> list[str]:
    """A conversation session's threads in the order they started (its first answer); none when alone."""
    if mode != BenchMode.CONVERSATION:
        return []
    return list(dict.fromkeys(a.thread_id for a in in_order(answers) if a.thread_id is not None))


def session_state(pending: Sequence[Pending], answers: Iterable[AnswerView]) -> SessionState:
    """`running` while a turn is queued or running here; `stopped` when the PO's stop ended its latest turn;
    else `done`."""
    if pending:
        return "running"
    rows = in_order(answers)
    return "stopped" if rows and rows[-1].error_kind == BenchErrorKind.STOPPED else "done"
