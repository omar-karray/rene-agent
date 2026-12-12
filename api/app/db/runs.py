"""The `run` row every graph run opens and closes, stamped by the database clock, and whether it is alive.

A run's `started_at` / `finished_at` are a log of what happened: when the run really started and how
long it really took. The console reads them (run durations), so does `make demo-reset` (is a run still
in progress, did one start since the bake), and so does the Priorisation screen (when the ranking was
scored). So they come from Postgres's `now()`, the real clock, never from `DEMO_NOW`. The demo clock
(`app/core/clock.py`, ADR-022) is for what the product computes from time: the feedback windows, the
spikes, the archive's day.

**Alive is a lock, not an age (ADR-056).** A run's row says nothing about its process: one killed by a
container restart never writes `finished_at`, and its row looks the same as a run still going. So each
run holds a Postgres advisory lock, keys (`RUN_LOCK_SPACE`, run id), on a connection of its own, from
the moment its row exists. Postgres drops the lock with the connection: whatever ends the process
(a restart, a crash, a kill, the server rebooting), the run is dead at once, from any process or host.
The row and the lock are made in one transaction, so no reader ever sees a run without its lock.

- `open_runs`: the runs whose lock is held, what a command that rewrites derived data refuses to run
  beside. It first closes the dead ones (`close_dead_runs`), so the history never shows a dead run as
  running; the API also does that at start-up.
- A run's lock is released by `finish_run`, or, if the task that opened the run ends without closing it
  (a cancellation caught nowhere), by that task's end: the run is closed as interrupted then.

The graphs' stores (ingest, analyze, prioritize, stories) delegate here: the rule lives in one place.

**A run's events (René v2 P4, ADR-064)** are written here too, in the transaction that writes the row:
`run.started` with the row, `run.finished` or `run.failed` with its close (failed: its stats hold an `error`
or `failed`), `run.interrupted` when a dead run is closed. Each carries the person who launched the run (the
acting user when it opened, `app/activity/scope.py`), read back from its `run.started` for the others, so a
run closed by the start-up sweep is still theirs. A chat turn (graph `assistant`) writes none: one per
message would flood the feed, and the conversation is its own record. The run is also the task's current
run from its opening to its close: the events its graph writes carry its id. A run that raised the S1 alarm
(its stats' `alarms`, `runtime/outcome.s1_alarms`, plan LB.5) tells it with its end, by key, even a quiet
one (a guided analysis step): the open chat hears it (`activity/heard.py`).
"""

import asyncio
import contextlib
from collections.abc import Collection
from functools import lru_cache, partial
from typing import Any

from sqlalchemy import ColumnElement, TextClause, Update, func, insert, select, text, update
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.activity.log import Executor, stage
from app.activity.scope import acting_user, enter_run, leave_run
from app.db.models import ActivityEvent, ActivityType, Run
from app.domain.activity import QUIET_GRAPHS, NewEvent, run_key
from app.domain.vocabulary import ActivityType as EventType

RUN_LOCK_SPACE = 0x52554E  # « RUN »: the first key of every run's advisory lock; the second is the run's id
INTERRUPTED = "interrupted: its process or task ended before the run finished"
SUMMARY_KEYS = 12  # the numbers of a run's stats its end event keeps

# The run's lock is held: `pg_advisory_lock(int4, int4)` shows in `pg_locks` as classid = key 1,
# objid = key 2, objsubid = 2, in this database only (Prefect's shares the server).
LOCK_HELD = (
    "exists (select 1 from pg_locks l where l.locktype = 'advisory' and l.granted and l.objsubid = 2"
    f" and l.classid = {RUN_LOCK_SPACE} and l.objid = run.id"
    " and l.database = (select oid from pg_database where datname = current_database()))"
)
LIVE, DEAD = text(LOCK_HELD), text(f"not {LOCK_HELD}")

_held: dict[int, AsyncConnection] = {}  # this process's open runs: the connection that holds each lock
_closing: set[asyncio.Future[None]] = set()  # interrupted runs being closed (a strong reference each)


@lru_cache(maxsize=4)
def _lock_engine(url: str) -> AsyncEngine:
    """Connections that hold run locks, outside the shared pool: a long analysis keeps one for hours, and
    a closed one really closes (no pool), which drops its lock even if the unlock was never sent."""
    return create_async_engine(url, poolclass=NullPool)


def _engine_url(sessions: async_sessionmaker[AsyncSession]) -> str:
    engine: AsyncEngine = sessions.kw["bind"]
    return engine.url.render_as_string(hide_password=False)


async def start_run(
    sessions: async_sessionmaker[AsyncSession],
    graph: str,
    provider: str | None = None,
    model: str | None = None,
    stats: dict[str, Any] | None = None,
) -> int:
    """Open a run row (`started_at` is the column's `now()` default), take its lock, return its id.
    `stats`: what is known from the start (an assistant turn's thread), replaced when the run finishes."""
    connection = await _lock_engine(_engine_url(sessions)).connect()
    try:
        async with connection.begin():
            row = insert(Run).values(graph=graph, provider=provider, model=model, stats=stats or {})
            run_id: int = (await connection.execute(row.returning(Run.id))).scalar_one()
            await connection.execute(select(func.pg_advisory_lock(RUN_LOCK_SPACE, run_id)))
            if graph not in QUIET_GRAPHS:
                await stage(connection, started_event(run_id, graph, provider, model))
    except BaseException:
        await connection.close()
        raise
    _held[run_id] = connection
    enter_run(run_id)
    if (task := asyncio.current_task()) is not None:
        task.add_done_callback(partial(_on_task_done, sessions, run_id))
    return run_id


async def finish_run(sessions: async_sessionmaker[AsyncSession], run_id: int, stats: dict[str, Any]) -> None:
    """Close a run row with its stats, at the database's `now()`, then release its lock. Written through the
    shared pool, not the lock's connection: a lock connection the network dropped does not lose the stats."""
    try:
        async with sessions() as session, session.begin():
            closed = await session.execute(finish_statement(run_id, stats).returning(Run.graph))
            graph = closed.scalar_one_or_none()
            if graph is not None and (graph not in QUIET_GRAPHS or stats.get("alarms")):
                launcher = (await launchers(session, [run_id])).get(run_id)
                await stage(session, end_event(run_id, graph, stats, launcher))
    finally:
        leave_run(run_id)
        await _release(run_id)


def finish_statement(run_id: int, stats: dict[str, Any]) -> Update:
    return update(Run).where(Run.id == run_id).values(finished_at=func.now(), stats=stats)


# ── A run's events ──────────────────────────────────────────────────────────────────────────────────


def started_event(run_id: int, graph: str, provider: str | None, model: str | None) -> NewEvent:
    data = {"graph": graph, "provider": provider, "model": model}
    return NewEvent("run.started", "pipeline", refs=(run_key(run_id),), data=data, run_id=run_id)


def summary(stats: dict[str, Any]) -> dict[str, int | float]:
    """A run's stats reduced to their top-level numbers (counts, seconds): what its end event keeps."""
    numbers = {k: v for k, v in stats.items() if isinstance(v, int | float) and not isinstance(v, bool)}
    return dict(list(numbers.items())[:SUMMARY_KEYS])


def end_event(run_id: int, graph: str, stats: dict[str, Any], launcher: str | None) -> NewEvent:
    """`run.failed` when its stats say so (an `error`, or Studio's `failed`), else `run.finished`. A failure
    keeps its exception's name, never its message (it may quote a model's answer)."""
    error = stats.get("error")
    failed = bool(error) or stats.get("failed") is True
    data: dict[str, Any] = {"graph": graph, **summary(stats)}
    if alarms := stats.get("alarms"):
        data["alarms"] = alarms  # keys only: the bug requests it made S1, each with its report
    if error:
        data["error"] = str(error).split(":", 1)[0][:80]
    kind: EventType = "run.failed" if failed else "run.finished"
    return NewEvent(kind, "pipeline", refs=(run_key(run_id),), data=data, run_id=run_id, username=launcher)


def interrupted_event(run_id: int, graph: str, launcher: str | None) -> NewEvent:
    """Closed by the API, its process gone (ADR-056): actor system, the run still its launcher's."""
    data = {"graph": graph}
    refs = (run_key(run_id),)
    return NewEvent("run.interrupted", "system", refs=refs, data=data, run_id=run_id, username=launcher)


async def launchers(executor: Executor, run_ids: list[int]) -> dict[int, str]:
    """Who launched each run, as its `run.started` says; a run with none (older than the feed) is missing."""
    query = select(ActivityEvent.run_id, ActivityEvent.username).where(
        ActivityEvent.type == ActivityType.RUN_STARTED, ActivityEvent.run_id.in_(run_ids)
    )
    rows = (await executor.execute(query)).tuples()
    return {run_id: username for run_id, username in rows if run_id is not None}


async def _stage_interrupted(executor: Executor, closed: list[tuple[str, int]]) -> None:
    """The `run.interrupted` events of the runs just closed as interrupted (chat turns aside)."""
    told = [(graph, run_id) for graph, run_id in closed if graph not in QUIET_GRAPHS]
    if told:
        who = await launchers(executor, [run_id for _, run_id in told])
        await stage(executor, *(interrupted_event(r, g, who.get(r, acting_user())) for g, r in told))


async def open_runs(
    sessions: async_sessionmaker[AsyncSession], graphs: Collection[str] | None = None
) -> list[str]:
    """Runs going on, whichever process or host runs them, as « analyze #12 »: what a command that rewrites
    derived data refuses to run beside; `graphs` keeps the runs of those graphs only (a story batch waits for
    the runs that use the model). Dead runs are closed on the way (`close_dead_runs`)."""
    await close_dead_runs(sessions)
    query = select(Run.graph, Run.id).where(Run.finished_at.is_(None), LIVE).order_by(Run.id)
    if graphs is not None:
        query = query.where(Run.graph.in_(graphs))
    async with sessions() as session:
        return [f"{graph} #{run_id}" for graph, run_id in (await session.execute(query)).all()]


async def close_dead_runs(sessions: async_sessionmaker[AsyncSession]) -> list[str]:
    """Close every unfinished run whose lock nobody holds (its process is gone) as interrupted, keeping what
    its row already said; returns them as « knowledge #259 ». Safe beside live runs: a run's row and its
    lock appear in one transaction, and a finished run is never touched."""
    async with sessions() as session, session.begin():
        closed = await session.execute(_interrupt(DEAD).returning(Run.graph, Run.id))
        rows = sorted(closed.tuples(), key=lambda r: r[1])
        await _stage_interrupted(session, rows)
        return [f"{graph} #{run_id}" for graph, run_id in rows]


def _interrupt(which: ColumnElement[bool] | TextClause) -> Update:
    """Close the unfinished runs `which` selects as interrupted, their stats kept beside the error."""
    stats = Run.stats.op("||")(func.jsonb_build_object("error", INTERRUPTED))
    return update(Run).where(Run.finished_at.is_(None), which).values(finished_at=func.now(), stats=stats)


async def _release(run_id: int) -> None:
    """Drop this process's lock on a run: closing its connection ends the session, and the lock with it."""
    connection = _held.pop(run_id, None)
    if connection is not None:
        with contextlib.suppress(Exception):  # already broken: Postgres dropped the lock with it
            await connection.close()


def _on_task_done(sessions: async_sessionmaker[AsyncSession], run_id: int, _: asyncio.Task[Any]) -> None:
    """The task that opened a run ended: if the run is still open, close it as interrupted, so its lock does
    not outlive the work (a cancellation its graph does not catch would otherwise hold it until restart)."""
    if run_id not in _held:
        return
    with contextlib.suppress(RuntimeError):  # the loop is closing: the process exit drops the lock
        closing = asyncio.ensure_future(_close_interrupted(sessions, run_id))
        _closing.add(closing)
        closing.add_done_callback(_closing.discard)


async def _close_interrupted(sessions: async_sessionmaker[AsyncSession], run_id: int) -> None:
    try:
        async with sessions() as session, session.begin():
            # a finish written meanwhile is kept: nothing is closed here then, and no event is written
            closed = await session.execute(_interrupt(Run.id == run_id).returning(Run.graph, Run.id))
            await _stage_interrupted(session, list(closed.tuples()))
    finally:
        await _release(run_id)
