"""The step evals' record in Postgres (`eval_run`, migration 0024), and whether a run is still alive.

**Alive is a lock, as for the graph runs (ADR-056).** A row says `running` until its run ends; whoever owns
the run holds a Postgres advisory lock, keys (`EVAL_LOCK_SPACE`, row id), on a connection of its own, from
the transaction that inserts the row: the runner itself under make, the API for a run it launched from the
console (the runner it starts then only writes its result). Postgres drops the lock with the connection, so
whatever ends the owner (a container restart, a kill, Ctrl-C), `settle` reads the row as `interrupted` at
once, from any process: a run is never `running` forever.

**A row is closed once.** `close` writes only a `running` row: a run the PO stopped stays stopped when its
runner, killed a moment later, would have written `done`; an interrupted row stays interrupted.

The tests use a store in memory on the same protocol (`tests/evalruns/test_evalruns.py`).
"""

import contextlib
from collections.abc import Iterable, Sequence
from functools import lru_cache
from typing import Any, Protocol, cast

from sqlalchemy import CursorResult, func, insert, select, text, update
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.db.models import EvalRun, EvalStatus
from app.evalruns.model import INTERRUPTED, KeptRun, NewRun, RunEnd, RunRow, Started

EVAL_LOCK_SPACE = 0x45564C  # « EVL »: the first key of an eval run's lock; the second is the row's id
LOCK_HELD = (
    "exists (select 1 from pg_locks l where l.locktype = 'advisory' and l.granted and l.objsubid = 2"
    f" and l.classid = {EVAL_LOCK_SPACE} and l.objid = eval_run.id"
    " and l.database = (select oid from pg_database where datname = current_database()))"
)
HISTORY = 200  # runs listed per kind, the latest first


class EvalRunStore(Protocol):
    async def open(self, new: NewRun) -> int:
        """Inserts the row `running` and holds its lock in this process until `close` or `release`."""
        ...

    async def attach(self, run_id: int, started: Started) -> bool:
        """The runner of a row the console opened writes what it runs on; False when the row is no longer
        running (stopped before the runner started)."""
        ...

    async def close(self, run_id: int, end: RunEnd) -> bool:
        """Writes the end of a `running` row (False: it was already closed, nothing written), then releases
        the lock this process holds on it, if any."""
        ...

    async def release(self, run_id: int) -> None:
        """Drops this process's lock on the row (its job is over, whatever the row says)."""
        ...

    async def settle(self) -> int:
        """Rows `running` whose owner is gone (no lock) written `interrupted`; returns how many."""
        ...

    async def runs(self, kind: str | None = None, limit: int = HISTORY) -> list[RunRow]:
        """The runs, the latest started first; `kind`: that kind's only."""
        ...

    async def run(self, run_id: int) -> RunRow | None: ...

    async def running(self) -> list[RunRow]:
        """The rows `running` now (call `settle` first to leave out the dead)."""
        ...

    async def exports(self) -> set[str]:
        """The kept files already recorded: a make run's own, or one imported."""
        ...

    async def keep(self, rows: Sequence[KeptRun]) -> int:
        """Inserts finished runs whole (`make eval-import`), skipping an export already recorded; returns
        how many were written."""
        ...


@lru_cache(maxsize=4)
def _lock_engine(url: str) -> AsyncEngine:
    """Connections that hold run locks, outside the shared pool: a closed one really closes, which drops its
    lock even if no unlock was sent (as `app/db/runs.py` does for the graph runs)."""
    return create_async_engine(url, poolclass=NullPool)


_held: dict[int, AsyncConnection] = {}  # this process's eval runs: the connection holding each lock


def _row(r: EvalRun) -> RunRow:
    return RunRow.model_validate(r, from_attributes=True)


def _count(result: Any) -> int:
    return int(cast(CursorResult[Any], result).rowcount)


def _ended(end: RunEnd) -> dict[str, Any]:
    values: dict[str, Any] = {
        "status": end.status,
        "finished_at": func.now(),
        "summary": end.summary,
        "results": end.results,
        "usage": end.usage,
        "error": end.error,
    }
    if end.model is not None:
        values["model"] = end.model
    if end.prompts is not None:
        values["prompts"] = end.prompts
    return values


class SqlEvalRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    def _url(self) -> str:
        engine: AsyncEngine = self._sessions.kw["bind"]
        return engine.url.render_as_string(hide_password=False)

    async def open(self, new: NewRun) -> int:
        connection = await _lock_engine(self._url()).connect()
        try:
            async with connection.begin():
                row = insert(EvalRun).values(**new.model_dump()).returning(EvalRun.id)
                run_id: int = (await connection.execute(row)).scalar_one()
                await connection.execute(select(func.pg_advisory_lock(EVAL_LOCK_SPACE, run_id)))
        except BaseException:
            await connection.close()
            raise
        _held[run_id] = connection
        return run_id

    async def attach(self, run_id: int, started: Started) -> bool:
        values = started.model_dump(exclude_none=True)
        async with self._sessions() as session, session.begin():
            changed = await session.execute(
                update(EvalRun)
                .where(EvalRun.id == run_id, EvalRun.status == EvalStatus.RUNNING)
                .values(**values)
            )
            return _count(changed) > 0

    async def close(self, run_id: int, end: RunEnd) -> bool:
        try:
            async with self._sessions() as session, session.begin():
                changed = await session.execute(
                    update(EvalRun)
                    .where(EvalRun.id == run_id, EvalRun.status == EvalStatus.RUNNING)
                    .values(**_ended(end))
                )
                return _count(changed) > 0
        finally:
            await self.release(run_id)

    async def release(self, run_id: int) -> None:
        connection = _held.pop(run_id, None)
        if connection is not None:
            with contextlib.suppress(Exception):  # already broken: Postgres dropped the lock with it
                await connection.close()

    async def settle(self) -> int:
        async with self._sessions() as session, session.begin():
            closed = await session.execute(
                update(EvalRun)
                .where(EvalRun.status == EvalStatus.RUNNING, text(f"not {LOCK_HELD}"))
                .values(status=EvalStatus.INTERRUPTED, finished_at=func.now(), error=INTERRUPTED)
            )
            return _count(closed)

    async def runs(self, kind: str | None = None, limit: int = HISTORY) -> list[RunRow]:
        query = select(EvalRun).order_by(EvalRun.started_at.desc(), EvalRun.id.desc()).limit(limit)
        if kind is not None:
            query = query.where(EvalRun.kind == kind)
        async with self._sessions() as session:
            return [_row(r) for r in await session.scalars(query)]

    async def run(self, run_id: int) -> RunRow | None:
        async with self._sessions() as session:
            found = await session.get(EvalRun, run_id)
            return None if found is None else _row(found)

    async def running(self) -> list[RunRow]:
        async with self._sessions() as session:
            rows = await session.scalars(select(EvalRun).where(EvalRun.status == EvalStatus.RUNNING))
            return [_row(r) for r in rows]

    async def exports(self) -> set[str]:
        async with self._sessions() as session:
            return {e for e in await session.scalars(select(EvalRun.export)) if e is not None}

    async def keep(self, rows: Sequence[KeptRun]) -> int:
        if not rows:
            return 0
        async with self._sessions() as session, session.begin():
            known = await _known(session, (r.export for r in rows))
            fresh = [r.model_dump() for r in rows if r.export is None or r.export not in known]
            if fresh:
                await session.execute(insert(EvalRun), fresh)
            return len(fresh)


async def _known(session: AsyncSession, exports: Iterable[str | None]) -> set[str]:
    wanted = sorted({e for e in exports if e is not None})
    if not wanted:
        return set()
    return set(await session.scalars(select(EvalRun.export).where(EvalRun.export.in_(wanted))))
