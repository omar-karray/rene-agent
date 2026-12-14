"""The run work log as the screens read it (R7, ADR-126): one port, `LiveWorkStore`, and its Postgres twin.

- `now`: per object, the latest row of the runs still going (unfinished, its lock held: `db/runs.LIVE`, so a
  dead run's last `start` never shows René at work forever), kept when that row is a `start`; the newest
  `MAX_ROWS` of them, by id. An object is a
  `(kind, object_id)`, or a `(kind, draft)` of its run while it has no id.
- `recent`: the `end` and `fail` rows of the last `RECENT_S` seconds, on the database's clock, so a screen
  opened just after a step finished still shows what it found.
- `after`: the rows after an id, in order: what the stream sends.

Read with indexes only: `(kind, object_id, id)` for one object, `(run_id, id)` for the runs going on, the
primary key for the stream.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel
from sqlalchemy import Select, case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Run, RunWork
from app.db.runs import LIVE
from app.db.session import get_sessionmaker
from app.domain.vocabulary import WorkKind, WorkPhase

RECENT_S = 30  # how long a finished step's result stays in the snapshot
MAX_ROWS = 500  # rows one read returns at most (a snapshot's `recent`, a stream's poll)


class WorkView(BaseModel):
    """One row of the work log, as the screens read it: keys, codes and numbers, René's own titles."""

    id: int  # the stream's sequence
    at: datetime
    run_id: int
    graph: str  # the run's graph: `analyze`, `guided_analysis`, `prioritize`, `stories`
    step: str  # the graph node, verb + object: `read_feedback`, `judge_needs`, `write_requests`…
    kind: WorkKind
    object_id: int | None  # None: a request or theme being written, known by its `draft` key
    draft: str | None
    phase: WorkPhase
    outcome: dict[str, Any]
    call_seq: int | None  # the run's model call that served the object (`llm_call.seq`)


@dataclass(frozen=True)
class Focus:
    """The objects a read is about: every one, a kind, or one object."""

    kind: WorkKind | None = None
    object_id: int | None = None


class LiveWorkStore(Protocol):
    async def now(self, focus: Focus) -> list[WorkView]:
        """The objects René works on now: their latest row, a `start`, in a run still going; by id."""
        ...

    async def recent(self, focus: Focus, seconds: int = RECENT_S) -> list[WorkView]:
        """The `end` and `fail` rows of the last `seconds`, by id."""
        ...

    async def after(self, mark: int, limit: int = MAX_ROWS) -> list[WorkView]:
        """The rows after `mark`, oldest first."""
        ...

    async def latest_id(self) -> int:
        """The newest row's id; 0 when the log is empty."""
        ...


def focused(query: Select[Any], focus: Focus) -> Select[Any]:
    if focus.kind is not None:
        query = query.where(RunWork.kind == focus.kind)
    if focus.object_id is not None:
        query = query.where(RunWork.object_id == focus.object_id)
    return query


def now_query(focus: Focus) -> Select[Any]:
    """Each object's latest row in the runs going on (`DISTINCT ON` the object), kept when a `start`."""
    # An object with an id is one whatever the draft it was saved from; a draft is one within its run.
    draft = case((RunWork.object_id.is_(None), RunWork.draft), else_=None)
    run = case((RunWork.object_id.is_(None), RunWork.run_id), else_=None)
    object_key = (RunWork.kind, RunWork.object_id, run, draft)
    latest = focused(
        select(RunWork)
        .join(Run, Run.id == RunWork.run_id)
        .where(Run.finished_at.is_(None), LIVE)
        .ext(distinct_on(*object_key))
        .order_by(*object_key, RunWork.id.desc()),
        focus,
    ).subquery()
    # The newest first under the cap: a long queue (« en file », written as the run began) gives way to
    # the work going on, never the reverse. Back in id order by the store.
    return select(latest).where(latest.c.phase == "start").order_by(latest.c.id.desc()).limit(MAX_ROWS)


def recent_query(focus: Focus, seconds: int) -> Select[Any]:
    since = func.now() - func.make_interval(0, 0, 0, 0, 0, 0, seconds)
    query = select(RunWork).where(RunWork.phase.in_(("end", "fail")), RunWork.at >= since)
    return focused(query, focus).order_by(RunWork.id.desc()).limit(MAX_ROWS)  # the newest, if more


def after_query(mark: int, limit: int) -> Select[Any]:
    return select(RunWork).where(RunWork.id > mark).order_by(RunWork.id).limit(limit)


def view_of(row: Any) -> WorkView:
    return WorkView.model_validate(row, from_attributes=True)


class SqlLiveWorkStore:
    def __init__(self, sessions: Callable[[], async_sessionmaker[AsyncSession]] = get_sessionmaker) -> None:
        self._sessions = sessions  # read when used: the engine is the API's, made at its first request

    async def _views(self, query: Select[Any]) -> list[WorkView]:
        async with self._sessions()() as session:
            return [view_of(row) for row in (await session.execute(query)).all()]

    async def _rows(self, query: Select[Any]) -> list[WorkView]:
        async with self._sessions()() as session:
            return [view_of(row) for row in (await session.scalars(query)).all()]

    async def now(self, focus: Focus) -> list[WorkView]:
        return list(reversed(await self._views(now_query(focus))))

    async def recent(self, focus: Focus, seconds: int = RECENT_S) -> list[WorkView]:
        return list(reversed(await self._rows(recent_query(focus, seconds))))

    async def after(self, mark: int, limit: int = MAX_ROWS) -> list[WorkView]:
        return await self._rows(after_query(mark, limit))

    async def latest_id(self) -> int:
        async with self._sessions()() as session:
            return await session.scalar(select(func.coalesce(func.max(RunWork.id), 0))) or 0


def get_live_work() -> LiveWorkStore:
    """The API's work log reader (the tests override it with a fake)."""
    return SqlLiveWorkStore()
