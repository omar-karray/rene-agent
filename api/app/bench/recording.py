"""A real conversation of René's as a bench case (TC.31, ADR-093): read by code, no model call. Pure: the
route reads the thread (`ThreadReader`), these functions write the set and the rows.

The PO tests René in the app, then pastes the thread's id in the workbench (« From a conversation »).
`thread_set` reads the thread's entries (what the PO saw, from its checkpoint) and its runs, and writes a
question set of provider `thread` whose `from_thread` names the thread:

- **the questions** are the PO's messages in order, one per turn (`t01`, `t02`…), each with the screen it was
  sent from (its page and the object selected on it), which the bench sends again as the app sent it; a turn
  after the first follows the one before (`conversation`, `follows`);
- **the recording**: each question keeps René's answer in that turn (`SetQuestion.recorded`), filled by the
  rule that fills a bench answer (`model.filled`): the text and its typed refs, the tool chips, the model and
  time of the turn's run, the tokens the answer reported. A turn that failed keeps its error; one stopped says
  so; one that ended with neither (the API restarted during it) is failed, with why;
- code expects nothing of these questions (no tool, figure or cite): `score` leaves them to the PO's verdict.

A turn where René wrote (a draft story, a proposal) is noted: replayed, it may write again, as in the app (a
draft, or a proposal the PO applies; never Plane without her approval).

Refused (`ThreadRefused`, in short English): an id that names no thread, a thread with no message of the PO, a
thread whose turn still runs (its answer is not written yet).

The texts are the PO's and René's, customer words among them: data, kept as text (the console shows them as
text, the bench sends them as a PO's message, rule 11). An e-mail address in them is masked: a set never holds
one.

`kept_answers` writes the recording as René A's rows of a new session on the set (`RECORDED_SLOT`): the
columns of a bench turn, a conversation whose thread is the source thread, never asked again. A recorded
turn with no answer keeps why (`error_kind`, ADR-096, `recorded_kind`): the set file keeps the error's detail,
which our own code wrote (`failure.UNREACHABLE` then the provider and its exception, `CUT`), so its kind is
read from that shape when the row is written, never when it is scored.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol, get_args

from pydantic import ValidationError

from app.assistant.failure import UNREACHABLE
from app.assistant.graph.state import PageContext
from app.assistant.refs import ObjectRef
from app.assistant.tools.sets.toolset import SKILL_TOOLS, WRITE_TOOLS
from app.bench.model import KeptAnswer, RunRecord, TurnEnd, TurnReason, filled
from app.core.llm import ModelProvider
from app.core.redaction import EMAIL
from app.db.models import BenchErrorKind, BenchMode, BenchSlot, BenchStatus
from app.questiongen.store import (
    THREAD_ID,
    THREAD_PROVIDER,
    TITLE_CHARS,
    Expected,
    QuestionSet,
    RecordedAnswer,
    SetQuestion,
    StateRead,
    ThreadSource,
    Usage,
    clean_title,
)
from app.questiongen.subjects import Layer, SetSettings

RECORDED_SLOT = BenchSlot.A  # the chat that shows the recording in every session on a thread set
LAYER: Layer = "objects"  # code does not classify the PO's words: every question of a thread set in one layer
ANGLE = "thread"  # no golden rule names it
MASKED = "[e-mail masqué]"  # in the product's language, like the texts it sits in
# René's tools that write (a draft story, a proposal the PO applies): a replay calls them again
WRITING = frozenset({"draft_story", *WRITE_TOOLS, *SKILL_TOOLS})
UNKNOWN_MODEL = "not recorded"
CUT = "the turn ended without an answer (the API restarted during it?)"
# A provider's call that raised, as `LLMClient` words it: « modèle injoignable : mistral: HTTPStatusError: … »
PROVIDER_CALL = re.compile(rf"^{re.escape(UNREACHABLE)} : [a-z]+: ([A-Za-z_]\w*)(?::|$)")
PROVIDERS: tuple[ModelProvider, ...] = get_args(ModelProvider)
FINISHED: dict[BenchStatus, Literal["done", "failed", "stopped"]] = {
    BenchStatus.DONE: "done",
    BenchStatus.FAILED: "failed",
    BenchStatus.STOPPED: "stopped",
}  # how `filled` ends a turn (never `running`)


class ThreadRun(RunRecord):
    """One `run` row of the thread (graph `assistant`, `stats.thread_id`): a turn's, in the order they
    started."""

    id: int


@dataclass(frozen=True)
class ThreadRead:
    """What the route read of a thread: its entries (empty when it has none), whether this process knows it
    and runs a turn of it, its title in René's history, its runs."""

    thread_id: str
    entries: list[dict[str, Any]]
    known: bool
    running: bool
    title: str | None
    runs: list[ThreadRun]


class ThreadReader(Protocol):
    async def read(self, thread_id: str) -> ThreadRead: ...


class ThreadRefused(Exception):
    """A thread the workbench cannot take, with the HTTP status that says why."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def refusal(read: ThreadRead) -> ThreadRefused | None:
    """Why the thread cannot become a set; None when it can."""
    if not read.entries and not read.known:
        return ThreadRefused(404, f"unknown thread {read.thread_id}: no conversation of René has this id")
    if read.running:
        return ThreadRefused(
            409,
            f"{read.thread_id} is still running a turn: wait for René's answer (or stop it), then try again",
        )
    if not any(e.get("kind") == "user" for e in read.entries):
        return ThreadRefused(422, f"{read.thread_id} holds no message of the PO: nothing to ask")
    return None


def valid_thread_id(value: str) -> str:
    """A pasted thread id, trimmed; `ValueError` when it is not one (`chat-` and 32 hex digits)."""
    value = value.strip()
    if not THREAD_ID.match(value):
        raise ValueError("a chat thread id reads chat- then 32 hex digits (the chat's header shows it)")
    return value


# ── The thread's turns ──────────────────────────────────────────────────────────────────────────────


def runs_by_turn(turns: Sequence[int], runs: Sequence[ThreadRun]) -> dict[int, ThreadRun]:
    """Each turn's run. A turn that answered records its number in its run (`stats.turn`); a failed or stopped
    one does not, so when every turn has its run (as many runs as turns, in the same order, agreeing with the
    recorded numbers) they pair in order; else only the recorded numbers pair."""
    recorded = {r.stats["turn"]: r for r in runs if isinstance(r.stats.get("turn"), int)}
    in_order = dict(zip(sorted(turns), sorted(runs, key=lambda r: r.id), strict=False))
    if len(runs) == len(turns) and all(in_order[t].id == r.id for t, r in recorded.items() if t in in_order):
        return in_order
    return {t: r for t, r in recorded.items() if t in turns}


def _mask(value: Any) -> tuple[Any, int]:
    """`value` with every e-mail address masked, in its strings at any depth; and how many were."""
    if isinstance(value, str):
        return EMAIL.subn(MASKED, value)
    if isinstance(value, list):
        pairs = [_mask(v) for v in value]
        return [v for v, _ in pairs], sum(n for _, n in pairs)
    if isinstance(value, dict):
        items = {k: _mask(v) for k, v in value.items()}
        return {k: v for k, (v, _) in items.items()}, sum(n for _, n in items.values())
    return value, 0


def _end(entries: Sequence[Mapping[str, Any]], run: ThreadRun | None) -> tuple[TurnReason, str | None]:
    """How a recorded turn ended, from its own entries and its run."""
    if any(e.get("kind") == "answer" for e in entries):
        return "answered", None
    if failure := next((e for e in entries if e.get("kind") == "error"), None):
        return "failed", str(failure.get("detail") or failure.get("summary") or "") or None
    if run is not None and run.stats.get("stopped"):
        return "stopped", None
    return "failed", CUT


def _recorded(
    turn: int, entries: list[dict[str, Any]], run: ThreadRun | None, at: datetime | None
) -> RecordedAnswer:
    reason, error = _end(entries, run)
    fill = filled(TurnEnd(reason=reason, error=error, entries=entries, run=run), turn)
    answer: Mapping[str, Any] = next((e for e in reversed(entries) if e.get("kind") == "answer"), {})
    return RecordedAnswer(
        turn=turn,
        status=FINISHED[fill.status],
        provider=fill.provider or answer.get("provider"),
        model=fill.model or answer.get("model"),
        answer=fill.answer,
        refs=fill.refs,
        tools=fill.tools,
        seconds=fill.seconds,
        input_tokens=fill.input_tokens,
        output_tokens=fill.output_tokens,
        error=fill.error,
        run_id=run.id if run is not None else None,
        asked_at=at,
    )


def _screen(context: Any) -> PageContext | None:
    """The screen a message was sent from, as the thread kept it; None when it kept none (or one this version
    cannot read: a page renamed since)."""
    if context is None:
        return None
    try:
        return PageContext.model_validate(context)
    except ValidationError:
        return None


def _at(entry: Mapping[str, Any]) -> datetime | None:
    try:
        return datetime.fromisoformat(str(entry["at"]))
    except (KeyError, ValueError):
        return None


def question_id(turn: int) -> str:
    return f"t{turn:02d}"


def _question(
    turn: int,
    message: Mapping[str, Any],
    entries: list[dict[str, Any]],
    run: ThreadRun | None,
    before: str | None,
) -> tuple[SetQuestion, list[str]]:
    """The question a turn's message makes, with René's recorded answer; and what was changed on the way."""
    qid = question_id(turn)
    notes: list[str] = []
    text, masked = _mask(str(message.get("text", "")))
    recorded = _recorded(turn, entries, run, _at(message))
    kept, masked_too = _mask(recorded.model_dump())
    if masked + masked_too:
        notes.append(f"{qid}: {masked + masked_too} e-mail address(es) masked")
    if wrote := sorted({str(t["name"]) for t in recorded.tools if t.get("name") in WRITING}):
        notes.append(
            f"{qid}: René called {', '.join(wrote)} there; a replay may write again"
            " (a draft or a proposal: Plane only on the PO's approval)"
        )
    screen = _screen(message.get("context"))
    if message.get("context") is not None and screen is None:
        notes.append(f"{qid}: its screen could not be read; asked as from the home screen")
    selected = (
        str(ObjectRef(screen.selection.type, screen.selection.id))
        if screen is not None and screen.selection
        else None
    )
    question = SetQuestion(
        id=qid,
        layer=LAYER,
        question=text,
        bind={},
        tools=[],
        angle=ANGLE,
        text=text,
        expected=Expected(),
        refs=[f"{screen.selection.type}:{screen.selection.id}"] if screen and screen.selection else [],
        targets=[selected] if selected else [],
        conversation=before is not None,
        follows=before,
        page=screen.page if screen else None,
        selected=selected,
        recorded=RecordedAnswer.model_validate(kept),
    )
    return question, notes


def _messages(entries: Iterable[Mapping[str, Any]]) -> dict[int, Mapping[str, Any]]:
    """The PO's message of each turn, in turn order (the first when a failure wrote it again)."""
    out: dict[int, Mapping[str, Any]] = {}
    for e in entries:
        if e.get("kind") == "user" and isinstance(e.get("turn"), int):
            out.setdefault(e["turn"], e)
    return dict(sorted(out.items()))


def thread_set(
    read: ThreadRead, set_id: str, created_at: datetime, state: StateRead
) -> tuple[QuestionSet, list[str]]:
    """The thread as a question set, written at `created_at` on `state`; and what was changed on the way, in
    short English. Raises the thread's `refusal` when it has one."""
    if (refused := refusal(read)) is not None:
        raise refused
    messages = _messages(read.entries)
    runs = runs_by_turn(list(messages), read.runs)
    questions: list[SetQuestion] = []
    notes: list[str] = []
    before: str | None = None
    for turn, message in messages.items():
        entries = [e for e in read.entries if e.get("turn") == turn]
        question, changed = _question(turn, message, entries, runs.get(turn), before)
        questions.append(question)
        notes += changed
        before = question.id
    if missing := [q.id for q in questions if q.recorded is not None and q.recorded.run_id is None]:
        notes.append(f"no run found for {', '.join(missing)}: their tool set and model calls are not linked")
    title = clean_title(read.title)
    models = [q.recorded.model for q in questions if q.recorded is not None and q.recorded.model]
    qs = QuestionSet(
        set=set_id,
        title=(title or f"Conversation {read.thread_id}")[:TITLE_CHARS],
        title_edited=True,  # code's words (the history's title), not a generator's
        created_at=created_at,
        settings=SetSettings(),  # not generated: the generator's defaults, unused
        provider=THREAD_PROVIDER,
        model=models[0] if models else UNKNOWN_MODEL,
        prompts={},
        usage=Usage(),
        seconds=0.0,
        state=state,
        questions=questions,
        from_thread=ThreadSource(thread_id=read.thread_id, title=title),
    )
    return qs, notes


# ── A session on the set ────────────────────────────────────────────────────────────────────────────


def is_recording(qs: QuestionSet) -> bool:
    """A set taken from a thread: René A of its sessions is the recording, never asked again."""
    return qs.from_thread is not None


def recorded_kind(status: str, error: str | None) -> BenchErrorKind | None:
    """Why a recorded turn has no answer (ADR-096), from the detail our own code wrote: a stop; a turn the API
    lost (`CUT`); a provider's call that raised (its exception named after the provider: a timeout when its
    type says so, as `failure._timed_out` reads it); anything else René's. None for an answer."""
    if status == "stopped":
        return BenchErrorKind.STOPPED
    if status != "failed":
        return None
    if error == CUT:
        return BenchErrorKind.INTERRUPTED
    if (call := PROVIDER_CALL.match(error or "")) is not None:
        return BenchErrorKind.TIMEOUT if "Timeout" in call.group(1) else BenchErrorKind.PROVIDER
    return BenchErrorKind.RENE


def kept_answers(qs: QuestionSet, session_id: int) -> list[KeptAnswer]:
    """René A's rows of a new session on a thread set: each question's recorded answer, a turn of the source
    thread. A recording that names no provider we run (none, or an old one) is filed under `local`, its model
    as recorded."""
    if qs.from_thread is None:
        return []
    rows = []
    for q in qs.questions:
        if (r := q.recorded) is None:
            continue
        provider = r.provider if r.provider in PROVIDERS else "local"
        rows.append(
            KeptAnswer(
                session_id=session_id,
                question_id=q.id,
                slot=RECORDED_SLOT,
                provider=provider,
                model=r.model or UNKNOWN_MODEL,
                question=q.text,
                thread_id=qs.from_thread.thread_id,
                mode=BenchMode.CONVERSATION,
                turn=r.turn,
                run_id=r.run_id,
                status=BenchStatus(r.status),
                error=r.error,
                error_kind=recorded_kind(r.status, r.error),
                answer=r.answer,
                refs=r.refs,
                tools=r.tools,
                seconds=r.seconds,
                input_tokens=r.input_tokens,
                output_tokens=r.output_tokens,
            )
        )
    return rows
