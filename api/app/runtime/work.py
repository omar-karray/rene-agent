"""The run work log (R7, ADR-126): what each step of a graph run does to each object, as it does it.

The live trace (`trace.py`) tells a run's steps and numbers, in process, for the console; the screens need,
per object, « what is René doing on it now, and what did he find ». So each step that works on objects tells
a `WorkLog`, at the object level: `start` as it begins on one, `end` (with its `outcome`) or `fail` as it
finishes it. The rows land in `run_work` (`db/models.RunWork`), read by `GET /live/work` and
`GET /live/stream` (`app/live/`), and later by an admin agent going from an object to its run and its calls.

- **The port, `WorkLog`**, is what node code calls, with a target that is an object id (`int`) or, for a
  request or a theme written before it has one, a run-local `draft` key (`str`). `map_draft` is the save's
  row: the draft and the id it became. A graph run without a log (old tests, Studio, a stage invoked bare)
  gets `NULL_WORK` from its context: node code never asks whether anyone listens.
- **The writer, `WorkWriter`**, is one run's log. Its methods only append to a buffer (no I/O, no await), so a
  step's loop pays nothing per object; a background task writes the buffer every `TICK_S` seconds in one
  insert (`WorkSink.write`), and the last rows when the run closes the writer (`async with`). A run of 636
  needs costs a few dozen inserts, not 1 272. An object left open when the run ends (the provider stopped, a
  crash) is closed `fail` `{"reason": "unfinished"}`, so no screen shows René at work on it forever. Writing
  is best-effort, like the call log: a failed insert is logged, never raised into the run.
- **Which call served an object (`call_seq`)**: the writer's `handler` is a callback handler the runner puts
  next to the call log, sharing its `CallNumbers`. While an object is open in a task, a model call started in
  that task is counted as serving it; its `end` or `fail` row carries the number of the last such call (the
  retry's, when there was one), the `llm_call.seq` the console opens. Node code never passes call numbers.

`outcome` is code's: codes, numbers, ids, and René's own words only (a title he wrote). Never the customer's
text, never a prompt (rule 11's spirit: the stream carries keys and numbers, the screens read the words).
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, Protocol, Self, cast
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler, BaseCallbackHandler
from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.model_io import Watch
from app.db.models import RunWork
from app.domain.vocabulary import WorkKind, WorkPhase
from app.runtime.call_numbers import CallNumbers

log = logging.getLogger(__name__)

TICK_S = (
    0.25  # how long the writer gathers rows before one insert: a screen sees a step a quarter second late
)
UNFINISHED = {"reason": "unfinished"}  # an object still open when its run closed the log
INVALID_TWICE = {"reason": "invalid_twice"}  # the model's answer for it failed its check twice
DRAFT_CHARS = 32  # `run_work.draft`

Target = int | str  # an object's id, or the run-local key of a request or theme not saved yet
Outcome = Mapping[str, Any]


@dataclass(frozen=True)
class WorkRow:
    """One row of `run_work`, as the writer hands it to its sink (`id` and `at` are the database's)."""

    run_id: int
    graph: str
    step: str
    kind: WorkKind
    object_id: int | None
    draft: str | None
    phase: WorkPhase
    outcome: dict[str, Any] = field(default_factory=dict)
    call_seq: int | None = None


class WorkLog(Protocol):
    """What a graph step tells about the objects it works on (`target`: an id, or a draft key)."""

    def start(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None: ...

    def end(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None: ...

    def fail(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None: ...

    def map_draft(
        self, step: str, kind: WorkKind, draft: str, object_id: int, outcome: Outcome | None = None
    ) -> None:
        """The draft saved: an `end` row with both keys, so the screens move what they showed of the draft
        onto the object (`outcome` gets `{"draft": draft}`)."""
        ...


class NullWork:
    """The log of a run nobody follows: every call does nothing."""

    def start(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        return None

    def end(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        return None

    def fail(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        return None

    def map_draft(
        self, step: str, kind: WorkKind, draft: str, object_id: int, outcome: Outcome | None = None
    ) -> None:
        return None


NULL_WORK: WorkLog = NullWork()


class WorkSink(Protocol):
    """Where a run's rows go, a batch at a time."""

    async def write(self, rows: Sequence[WorkRow]) -> None: ...


class SqlWorkSink:
    """`run_work` in Postgres: one insert per batch."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def write(self, rows: Sequence[WorkRow]) -> None:
        if not rows:
            return
        async with self._sessions() as session, session.begin():
            await session.execute(insert(RunWork), [row_values(r) for r in rows])


def row_values(row: WorkRow) -> dict[str, Any]:
    """A row as the insert's parameters (the database writes `id` and `at`)."""
    return {
        "run_id": row.run_id,
        "graph": row.graph,
        "step": row.step,
        "kind": row.kind,
        "object_id": row.object_id,
        "draft": row.draft,
        "phase": row.phase,
        "outcome": row.outcome,
        "call_seq": row.call_seq,
    }


# ── Which call served which object ──────────────────────────────────────────────────────────────────

ObjectKey = tuple[str, WorkKind, int | None, str | None]  # (step, kind, object id, draft)

# The objects open in this task, per writer: a model call started here serves them. A tuple, set anew on each
# change: a task started inside the step gets a copy, never a list another task would change under it.
_serving: ContextVar[tuple[tuple[int, ObjectKey], ...]] = ContextVar("work_serving", default=())


class _CallsServing(AsyncCallbackHandler):
    """Numbers each model call as the call log does and counts it as serving the objects open in its task."""

    run_inline = True  # awaited in the caller's task: it sees the task's open objects

    def __init__(self, writer: "WorkWriter", numbers: CallNumbers) -> None:
        super().__init__()
        self._writer = writer
        self._numbers = numbers

    async def on_chat_model_start(
        self, serialized: dict[str, Any] | None, messages: Any, *, run_id: UUID, **kwargs: Any
    ) -> None:
        self._writer.served_by(self._numbers.of(run_id))


# ── One run's writer ────────────────────────────────────────────────────────────────────────────────


class WorkWriter:
    """One run's `WorkLog`: rows buffered as the steps tell them, written by tick. Use it as an async
    context manager around the run: entering starts the ticks, leaving closes what is still open and writes
    the rest."""

    def __init__(
        self,
        run_id: int,
        graph: str,
        sink: WorkSink,
        *,
        numbers: CallNumbers | None = None,
        tick: float = TICK_S,
    ) -> None:
        """`numbers`: the run's call numbering, shared with its call log, so `call_seq` names its rows."""
        self._run_id = run_id
        self._graph = graph
        self._sink = sink
        self._tick = tick
        self._rows: list[WorkRow] = []
        self._open: dict[ObjectKey, None] = {}  # started, not ended: closed `unfinished` at the end
        self._served: dict[ObjectKey, int] = {}  # the last call that served an open object
        self._wake = asyncio.Event()
        self._ticking: asyncio.Task[None] | None = None
        self.handler = _CallsServing(self, numbers if numbers is not None else CallNumbers())

    # The port

    def start(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        key = self._key(step, kind, target)
        self._open[key] = None
        _serving.set((*_serving.get(), (id(self), key)))
        self._add(key, "start", outcome)

    def end(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        self._close(self._key(step, kind, target), "end", outcome)

    def fail(self, step: str, kind: WorkKind, target: Target, outcome: Outcome | None = None) -> None:
        self._close(self._key(step, kind, target), "fail", outcome)

    def map_draft(
        self, step: str, kind: WorkKind, draft: str, object_id: int, outcome: Outcome | None = None
    ) -> None:
        draft = _draft(draft)
        opened: ObjectKey = (step, kind, None, draft)  # the step began on the draft (a story's): it ends here
        self._close((step, kind, object_id, draft), "end", {**(outcome or {}), "draft": draft}, opened)

    # The calls

    def served_by(self, seq: int) -> None:
        """A model call started in this task: it serves this writer's objects open here."""
        for owner, key in _serving.get():
            if owner == id(self) and key in self._open:
                self._served[key] = seq

    # The run

    async def __aenter__(self) -> Self:
        self._ticking = asyncio.create_task(self._tick_loop(), name=f"run work {self._run_id}")
        return self

    async def __aexit__(
        self, kind: type[BaseException] | None, error: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.close()

    async def close(self) -> None:
        """Stop the ticks, close what is still open as `unfinished`, write what is left."""
        if self._ticking is not None:
            self._ticking.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._ticking
            self._ticking = None
        for key in list(self._open):
            self._close(key, "fail", UNFINISHED)
        await self._flush()

    # Inside

    @staticmethod
    def _key(step: str, kind: WorkKind, target: Target) -> ObjectKey:
        if isinstance(target, str):
            return (step, kind, None, _draft(target))
        return (step, kind, target, None)

    def _close(
        self, key: ObjectKey, phase: WorkPhase, outcome: Outcome | None, opened: ObjectKey | None = None
    ) -> None:
        """The row for `key`; `opened`: the key it was started under, when not the same (a draft saved)."""
        opened = key if opened is None else opened
        self._open.pop(opened, None)
        served = _serving.get()
        if any(k == opened for _, k in served):
            _serving.set(tuple(s for s in served if s != (id(self), opened)))
        self._add(key, phase, outcome, self._served.pop(opened, None))

    def _add(
        self, key: ObjectKey, phase: WorkPhase, outcome: Outcome | None, call_seq: int | None = None
    ) -> None:
        step, kind, object_id, draft = key
        self._rows.append(
            WorkRow(
                run_id=self._run_id,
                graph=self._graph,
                step=step,
                kind=kind,
                object_id=object_id,
                draft=draft,
                phase=phase,
                outcome=dict(outcome or {}),
                call_seq=call_seq,
            )
        )
        self._wake.set()

    async def _tick_loop(self) -> None:
        while True:
            await self._wake.wait()
            await asyncio.sleep(self._tick)  # the rows of the tick, in one insert
            self._wake.clear()
            await self._flush()

    async def _flush(self) -> None:
        rows, self._rows = self._rows, []
        if not rows:
            return
        try:
            await self._sink.write(rows)
        except Exception:  # the log is a view of the run, never a reason for it to fail
            log.exception("run %s: %d work rows not written", self._run_id, len(rows))


def watching[K, R](
    work: WorkLog,
    step: str,
    kind: WorkKind,
    outcome: Callable[[R], Outcome],
    target: Callable[[K], Target] | None = None,
) -> Watch[K, R]:
    """A loop's `Watch` told to the log: each item `start`ed as the loop begins on it, `end`ed with
    `outcome(result)` when it has one, `fail`ed `invalid_twice` when it has none. `target`: the item's id or
    draft key; None when the item is one (a feedback id, a request's key)."""

    def key(item: K) -> Target:
        return cast(Target, item) if target is None else target(item)

    def ended(item: K, result: R | None) -> None:
        if result is None:
            work.fail(step, kind, key(item), INVALID_TWICE)
        else:
            work.end(step, kind, key(item), outcome(result))

    return Watch(began=lambda item: work.start(step, kind, key(item)), ended=ended)


def _draft(key: str) -> str:
    """A draft key as `run_work.draft` holds it: its last `DRAFT_CHARS` characters (the distinct end of a long
    group key)."""
    return key[-DRAFT_CHARS:]


@contextlib.asynccontextmanager
async def work_of(
    run_id: int, graph: str, sink: WorkSink | None, numbers: CallNumbers
) -> AsyncIterator[tuple[WorkLog, list[BaseCallbackHandler]]]:
    """A run's log for the time of the run, and the callback handlers the run adds to its config (the one that
    names the calls serving each object). No sink (tests, a context that keeps no log): `NULL_WORK`, none."""
    if sink is None:
        yield NULL_WORK, []
        return
    async with WorkWriter(run_id, graph, sink, numbers=numbers) as writer:
        yield writer, [writer.handler]
