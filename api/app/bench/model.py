"""The workbench's records as the API shows them, and the rules that fill an answer from a finished turn.
Pure: no I/O, so the rules are tested on plain entries.

`filled` reads what the PO saw of the turn (the thread's entries: the tool chips and the answer, with its
usage) and the run row (its provider, model, time and tool set), so the record says what René did, never what
the bench asked for: when a slot's model choice does not reach the turn, the row still names the model that
ran. A chat also picks its tool set (ADR-073: `v1`, the classic tools, or `v2`, the six, as the setting
`ASSISTANT_TOOLS` picks them for the product chat); no column holds it: an answer reads it from its run row
(`run.stats.toolset`, and its revision `run.stats.toolset_revision`, ADR-084). A run before lane v2.2 says
`classic` or `six`: read as `v1` or `v2` (`stored_toolset`), never rewritten; it says no revision.

A chat asks either alone (a fresh thread per question) or in its conversation (TC.17: one thread per chat, the
questions asked in it in order, each answer a turn of it). `threads_of` and `conversation_view` read a chat's
conversations back from its answers: the conversation is the thread, its answers share `thread_id`.

A session on a set taken from one of René's threads (TC.31, ADR-093) holds René A's answers from the start:
the recording (`KeptAnswer`), written when the session opens, a turn each of the source thread.

A turn that ends with no answer records why (`error_kind`, ADR-096), where its end is known: `filled` reads it
from the turn's end (the `error` event's `cause`, which `failure.describe_failure` wrote; a stop), the runner
for a turn it could not start or read back, the store for a turn the API lost. Only `rene` (René's own
failure) is a fail of the turn; the others are « not answered »: the model never had its chance.

What else the run row says of an answer (`RunFacts`: the prompt versions it sent, code's question back, the
calls refused, the focus after the turn, each answer attempt refused) is read from it like the tool set, never
copied (TC.32): the score reads it, a session lists its prompt versions (rule 6: a prompt delta is read
there), and the answer's trace (`trace.py`, TC.34a) is computed from it with the tool chips.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, computed_field

from app.assistant.failure import FailureCause
from app.assistant.graph.state import MAX_QUESTION_CHARS
from app.assistant.refs import ObjectRef
from app.assistant.tools.sets.names import ToolSetChoice, stored_toolset
from app.bench.trace import RunFacts, Trace, trace_of
from app.core.llm import ModelProvider
from app.db.models import BenchErrorKind, BenchMode, BenchSlot, BenchStatus, BenchVerdict

SLOTS: tuple[BenchSlot, ...] = (BenchSlot.A, BenchSlot.B)
TurnReason = Literal["answered", "stopped", "failed"]  # the chat's `done{reason}`
Pending = Literal["queued", "running"]  # what this process does with a (question, slot) right now

STOPPED = "stopped by the PO"
TOOLSET_SEP = " · "  # between a model and its tool set in a session's name
INTERRUPTED = "interrupted: the API stopped during the turn"
NO_ANSWER = "the turn ended without an answer"
NOTE_CHARS = 4000
# Whom a failed turn's `error` event blames (`failure.describe_failure`) → why the bench row has no answer
KIND_OF_CAUSE: Mapping[FailureCause, BenchErrorKind] = {
    "provider": BenchErrorKind.PROVIDER,
    "timeout": BenchErrorKind.TIMEOUT,
    "internal": BenchErrorKind.RENE,
}


def kind_of_cause(cause: object) -> BenchErrorKind:
    """A failed turn's `error` event `cause` as the row's kind; an event that names none (an older process),
    or one this version does not know, is René's: never blamed on the model."""
    return next((k for c, k in KIND_OF_CAUSE.items() if c == cause), BenchErrorKind.RENE)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ModelChoice(_Strict):
    """The model a chat of the bench asks on: a provider and, optionally, one of its models (None: the model
    the environment configures for it), and the tool set it answers with (None: the global `ASSISTANT_TOOLS`,
    ADR-073; `classic` | `six` read as `v1` | `v2`, ADR-084). The chat message carries them
    (`turns.message_of`, the one place to wire it)."""

    provider: ModelProvider
    model: str | None = Field(default=None, min_length=1, max_length=100)
    tools: ToolSetChoice | None = None


# A tool set as a run row records it: an old name read as today's (ADR-084), None when it does not say.
StoredToolSet = Annotated[str | None, BeforeValidator(stored_toolset)]


# ── Rows, as the API shows them ─────────────────────────────────────────────────────────────────────


class SessionView(BaseModel):
    id: int
    set_id: str
    label: str  # as given when the session started: the models chosen then
    created_at: datetime
    updated_at: datetime
    answers: int = 0  # every attempt, both chats
    models: dict[BenchSlot, list[str]] = Field(default_factory=dict)  # `models_of` its answers
    prompts: list[str] = Field(default_factory=list)  # `prompts_of` its answers: « assistant_system v18 »

    @computed_field  # type: ignore[prop-decorator]
    @property
    def name(self) -> str:
        """What the session compares, read from its answers (`session_name`): the name the screen and the
        export show."""
        return session_name(self.label, self.models)


class SlotActivity(BaseModel):
    """One chat of a session in the runner now: its turns waiting in a lane, and the one running (0 or 1)."""

    queued: int = 0
    running: int = 0


class SessionActivity(BaseModel):
    """A session with turns queued or running in this process (TC.34 part 4): the bench's dots read it, and
    the session list is read again when a session it does not hold shows here (a launch from the terminal)."""

    session_id: int
    set_id: str
    slots: dict[BenchSlot, SlotActivity]  # both chats, always


def model_and_tools(model: str, toolset: str | None, revision: str | None = None) -> str:
    """« google/gemma-4-26b-a4b-qat · v2.2 »: a model and the tool set it answered with, by its revision when
    the run records one (ADR-084), else by the set's name (« · v1 », an old name read as today's); the model
    alone when the run does not say (before ADR-073, or still running)."""
    shown = revision or stored_toolset(toolset)
    return f"{model}{TOOLSET_SEP}{shown}" if shown else model


def models_of(answers: Iterable["AnswerView"]) -> dict[BenchSlot, list[str]]:
    """Per chat, the models its answers were asked on, each with its tool set (`model_and_tools`), each once,
    in the order of first use; a chat with no answer is left out."""
    out: dict[BenchSlot, list[str]] = {}
    for a in sorted(answers, key=lambda a: (a.asked_at, a.id)):
        used = out.setdefault(a.slot, [])
        if (named := model_and_tools(a.model, a.toolset, a.toolset_revision)) not in used:
            used.append(named)
    return out


def prompt_refs(prompts: Mapping[str, str]) -> list[str]:
    """A run's prompt versions as the console names them: « assistant_system v18 »."""
    return [f"{name} v{version}" for name, version in sorted(prompts.items())]


def prompts_of(answers: Iterable["AnswerView"]) -> list[str]:
    """The prompt versions a session's answers were asked with, each once, sorted: two versions of one
    prompt side by side say the session straddles a prompt change (rule 6)."""
    return sorted({ref for a in answers for ref in prompt_refs(a.ran.prompts)})


def session_name(label: str, models: Mapping[BenchSlot, Sequence[str]]) -> str:
    """« A gemma-4-26b-a4b-qat · B mistral-small-2603 → mistral-medium-2604 »: what each chat answered on, a
    model switched during the session after an arrow, the provider's prefix (« google/ ») left out;
    « A gemma · v1 · B gemma · v2.2 » when the runs say their tool set (its revision when they record one).
    The label it was given until a first answer: the models in the chats' headers can change before
    then, and after."""
    parts = [
        f"{slot.value.upper()} {' → '.join(m.rsplit('/', 1)[-1] for m in models[slot])}"
        for slot in SLOTS
        if models.get(slot)
    ]
    return " · ".join(parts) or label


class Notes(_Strict):
    """What the PO writes about a question. `text`: the question as edited, None for the set's own."""

    text: str | None = Field(default=None, max_length=MAX_QUESTION_CHARS)
    expected: str | None = Field(default=None, max_length=NOTE_CHARS)
    observation: str | None = Field(default=None, max_length=NOTE_CHARS)


class NoteView(Notes):
    question_id: str
    updated_at: datetime


class AnswerView(BaseModel):
    """One answer of René, as stored (`bench_answer`)."""

    id: int
    session_id: int
    question_id: str
    slot: BenchSlot
    provider: str
    model: str
    question: str  # the text sent, its own copy
    thread_id: str | None
    mode: BenchMode  # alone, or a turn of the chat's conversation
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
    verdict: BenchVerdict | None
    comment: str | None
    asked_at: datetime
    # Why a failed or stopped turn has no answer (ADR-096); None while running or answered
    error_kind: BenchErrorKind | None = None
    # Read from its run row (`run.stats.toolset`, ADR-073; an old name read as today's); None: it does not say
    toolset: StoredToolSet = None
    toolset_revision: str | None = None  # `run.stats.toolset_revision` (ADR-084); None: a run before it
    ran: RunFacts = Field(default_factory=RunFacts)  # the rest its run row says (TC.32)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def trace(self) -> Trace:
        """What René did on his way to this answer and what code refused (TC.34a), read from its chips and
        its run: computed on read, so a change of the grouping rereads every past answer."""
        return trace_of(self.tools, self.ran, self.question, self.answer)


class Judgement(_Strict):
    """The PO's verdict on one answer and why; both replaced at once (null clears)."""

    verdict: BenchVerdict | None = None
    comment: str | None = Field(default=None, max_length=NOTE_CHARS)


class NewAnswer(BaseModel):
    """The row the runner opens when a turn starts (running), or writes at once when the turn was refused."""

    session_id: int
    question_id: str
    slot: BenchSlot
    provider: ModelProvider
    model: str
    question: str
    thread_id: str | None = None
    mode: BenchMode = BenchMode.ALONE
    turn: int = 1
    run_id: int | None = None
    status: BenchStatus = BenchStatus.RUNNING
    error: str | None = None
    error_kind: BenchErrorKind | None = None  # a refused turn's (ADR-096)


class KeptAnswer(NewAnswer):
    """A row written whole at once: René's recorded answer to a question of a set taken from one of his
    threads (TC.31, ADR-093), deck A of a session on it. Never a turn of the bench: no model call."""

    answer: str | None = None
    refs: list[str] = Field(default_factory=list)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class AnswerFill(BaseModel):
    """What a finished turn writes into its row."""

    status: BenchStatus
    provider: str | None = None  # as the run recorded it; None: keep the row's
    model: str | None = None
    answer: str | None = None
    refs: list[str] = Field(default_factory=list)
    tools: list[dict[str, Any]] = Field(default_factory=list)
    seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    error: str | None = None
    error_kind: BenchErrorKind | None = None  # why it has no answer (ADR-096)
    # The run's tool set and its revision: shown at once, never written to `bench_answer` (the store reads
    # them from the run row)
    toolset: StoredToolSet = None
    toolset_revision: str | None = None

    @classmethod
    def failed(cls, error: str, kind: BenchErrorKind) -> "AnswerFill":
        return cls(status=BenchStatus.FAILED, error=error[:500], error_kind=kind)


# ── A finished turn → its answer ────────────────────────────────────────────────────────────────────


class RunRecord(BaseModel):
    """The turn's `run` row: what ran, and the stats `run_turn` wrote when it closed."""

    provider: str | None
    model: str | None
    stats: dict[str, Any] = Field(default_factory=dict)


class TurnEnd(BaseModel):
    """How a turn ended (`done{reason}`, the `error` event's detail and whom it blames), what its thread
    holds, and its run."""

    reason: TurnReason
    error: str | None = None
    # A failed turn's kind: the `error` event's `cause` (`kind_of_cause`), or the bench's own (it lost the
    # turn's events); None: nothing said whom to blame (René's, as `filled` reads it)
    error_kind: BenchErrorKind | None = None
    entries: list[dict[str, Any]] = Field(default_factory=list)
    run: RunRecord | None = None


TOOL_KEYS = ("name", "args", "summary", "ms", "error", "auto")  # a chip, as the PO saw it


def _key(ref: Mapping[str, Any]) -> str:
    """An answer's ref (`{type, id}`) as its typed key: « REQ-34 », « wiki:123 »."""
    return str(ObjectRef(ref["type"], ref["id"]))


def next_turn(entries: Iterable[Mapping[str, Any]]) -> int:
    """The place the next turn of a thread takes, from the entries it holds: 1 in a fresh thread."""
    return max((int(e.get("turn", 0)) for e in entries), default=0) + 1


def filled(end: TurnEnd, turn: int) -> AnswerFill:
    """The row of a finished turn (`turn`: its place in its thread): the answer and its typed refs, the tool
    chips, the tokens the turn reported, the run's time and model, all read from that turn's entries only (a
    conversation's thread holds the earlier ones too). A stop keeps the tools that ran; a failure keeps its
    reason and whom it blames (`error_kind`, ADR-096): a stop is `stopped`, a failure the kind its end
    carries, a turn that ended with neither an answer nor a kind René's."""
    entries = [e for e in end.entries if e.get("turn", 0) == turn]
    answer = next((e for e in reversed(entries) if e.get("kind") == "answer"), None)
    run = end.run or RunRecord(provider=None, model=None)
    seconds = run.stats.get("seconds")
    toolset, revision = run.stats.get("toolset"), run.stats.get("toolset_revision")
    ran = AnswerFill(
        status=BenchStatus.FAILED,
        provider=run.provider,
        model=run.model,
        toolset=toolset if isinstance(toolset, str) else None,
        toolset_revision=revision if isinstance(revision, str) else None,
        tools=[{k: e[k] for k in TOOL_KEYS if k in e} for e in entries if e.get("kind") == "tool"],
        seconds=seconds if isinstance(seconds, int | float) else None,
    )
    if end.reason == "stopped":
        return ran.model_copy(
            update={"status": BenchStatus.STOPPED, "error": STOPPED, "error_kind": BenchErrorKind.STOPPED}
        )
    if end.reason == "failed" or answer is None:
        kind = (end.error_kind if end.reason == "failed" else None) or BenchErrorKind.RENE
        return ran.model_copy(update={"error": (end.error or NO_ANSWER)[:500], "error_kind": kind})
    usage = answer.get("usage") or {}
    return ran.model_copy(
        update={
            "status": BenchStatus.DONE,
            "answer": str(answer.get("text", "")),
            "refs": [_key(r) for r in answer.get("refs", [])],
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
            "seconds": ran.seconds if ran.seconds is not None else answer.get("seconds"),
        }
    )


# ── A question of the session, as the bench shows it ────────────────────────────────────────────────


def clean(value: str | None) -> str | None:
    """A field the PO typed: trimmed; empty is no value."""
    return (value or "").strip() or None


def edited_text(typed: str | None, set_text: str) -> str | None:
    """The question as the PO edited it; None when it is the set's own (nothing to keep)."""
    text = clean(typed)
    return None if text is None or text == set_text.strip() else text


def text_to_send(set_text: str, note: NoteView | None) -> str:
    """What « Lancer » sends: the PO's edit of the question, else the set's own text."""
    return note.text if note is not None and note.text is not None else set_text


class TurnPlace(BaseModel):
    """Where a question was asked in a conversation: its thread and its turn there."""

    thread_id: str
    turn: int


class SlotView(BaseModel):
    latest: AnswerView | None
    attempts: int
    pending: Pending | None  # queued or running in this process now
    turns: list[TurnPlace] = Field(default_factory=list)  # its turns in conversations, oldest first


def by_slot(answers: Iterable[AnswerView]) -> dict[tuple[str, BenchSlot], list[AnswerView]]:
    """The answers per (question, slot), oldest first: the attempts, numbered by their place."""
    out: dict[tuple[str, BenchSlot], list[AnswerView]] = {}
    for a in sorted(answers, key=lambda a: (a.asked_at, a.id)):
        out.setdefault((a.question_id, a.slot), []).append(a)
    return out


def slot_view(attempts: Sequence[AnswerView], pending: Pending | None) -> SlotView:
    """A question in one chat: its latest attempt, how many, and every turn it was asked as in a conversation
    (so the screen can scroll each chat to it, whatever was asked since)."""
    return SlotView(
        latest=attempts[-1] if attempts else None,
        attempts=len(attempts),
        pending=pending,
        turns=[
            TurnPlace(thread_id=a.thread_id, turn=a.turn)
            for a in attempts
            if a.thread_id is not None and in_conversation(a)
        ],
    )


# ── A chat's conversations (TC.17) ──────────────────────────────────────────────────────────────────


def in_conversation(answer: AnswerView) -> bool:
    """Asked as a turn of a conversation that holds it (a turn refused before reaching its thread is not)."""
    return answer.mode == BenchMode.CONVERSATION and answer.thread_id is not None


def threads_of(answers: Iterable[AnswerView]) -> dict[BenchSlot, list[str]]:
    """Per chat, the threads of its conversations in the order they started (their first answer)."""
    out: dict[BenchSlot, list[str]] = {slot: [] for slot in SLOTS}
    for a in sorted(answers, key=lambda a: (a.asked_at, a.id)):
        thread = a.thread_id if in_conversation(a) else None
        if thread is not None and thread not in out[a.slot]:
            out[a.slot].append(thread)
    return out


class ConversationView(BaseModel):
    """A chat's current conversation in a session: the next question asked in conversation joins it."""

    number: int  # its place among the chat's conversations in this session, from 1
    thread_id: str | None  # None: a new conversation, opened by its first question
    turns: int  # the answers asked in it


def conversation_view(
    threads: Sequence[str], current: str | None, answers: Iterable[AnswerView]
) -> ConversationView:
    """The chat's conversation whose thread is `current` (None: a new one, after its `threads`)."""
    turns = Counter(a.thread_id for a in answers if in_conversation(a))
    number = threads.index(current) + 1 if current in threads else len(threads) + 1
    return ConversationView(number=number, thread_id=current, turns=turns[current] if current else 0)
