"""The activity feed in Postgres (René v2 P4, ADR-064): one port, `ActivityLog`, and `stage`.

**Written in the fact's own transaction.** A fact René records in Postgres (feedback inserted, a run opened
or closed, a ranking saved, a change logged, a story approved) stages its event with `stage(session, …)`
inside the transaction that writes the fact: both commit, or neither does, and the feed never tells
something the database does not hold. A fact that lives elsewhere (a generated batch written to Plane and
Mailpit; a backlog that changed in Plane) has no transaction of ours to share: it is `record`ed in its own,
after the fact, and `record_quietly` where losing the trace must not undo the fact (logged, never raised).

`stage` fills in who, which run and which conversation from the task (`app/activity/scope.py`) when the event
does not say.

**Read with indexes only.** René's digest reads `after(mark)` on the primary key, the console's feed filters
on `at` and `(username, at)` (migration 0019); the runs the events name are read by `run.id` (`runs`: their
times and stats, for a run's one line). `at` is the database's clock, like a run's times
(`app/db/runs.py`): the feed is a log of what really happened, never the demo clock; so is `since_days`, and
`clock()` gives that clock's `now()`, against which René's lines say « aujourd'hui », « hier » (ADR-073).
"""

import logging
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any, Protocol

from sqlalchemy import ColumnElement, Select, and_, func, insert, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, async_sessionmaker

from app.activity.scope import acting_user, current_run, current_thread
from app.db.models import ActivityEvent, ChatThread, Run
from app.db.session import get_sessionmaker
from app.domain.activity import RUN_EVENTS, Event, NewEvent, RunReport
from app.domain.vocabulary import ActivityType

log = logging.getLogger(__name__)

MAX_LIMIT = 500


@dataclass(frozen=True)
class ActivityQuery:
    """A window of the feed. Every bound is optional; `limit` caps the rows `query` returns (`counts` counts
    the whole window)."""

    after_id: int | None = None  # events after this one (a conversation's mark)
    before_id: int | None = None  # the console's « load more »
    since: datetime | None = None
    since_days: int | None = None  # the last N days, on the database's clock
    until: datetime | None = None  # exclusive
    usernames: tuple[str, ...] = ()
    types: tuple[ActivityType, ...] = ()
    # The start and end events of the runs of these graphs (`data.graph`); with `types`, either one: « the
    # latest prioritization » is a prioritize run's events, « the latest story » a stories run's or a story's.
    run_graphs: tuple[str, ...] = ()
    run_ids: tuple[int, ...] = ()  # every event these runs wrote (a run told whole)
    limit: int = 100


class ActivityLog(Protocol):
    async def record(self, event: NewEvent) -> None:
        """Writes one event in a transaction of its own (a fact with no transaction of ours to share)."""
        ...

    async def latest_id(self) -> int:
        """The newest event's id; 0 when the feed is empty. Where a new conversation starts."""
        ...

    async def clock(self) -> datetime:
        """The database's `now()`: the clock the events are dated by, and René's lines are told against."""
        ...

    async def after(self, mark: int, limit: int) -> list[Event]:
        """The newest `limit` events after `mark`, newest first (one query on the primary key)."""
        ...

    async def query(self, window: ActivityQuery) -> list[Event]:
        """The events of the window, newest first, at most `window.limit`."""
        ...

    async def counts(self, window: ActivityQuery) -> dict[str, int]:
        """The events of the whole window by type (its limit aside), counted by SQL."""
        ...

    async def runs(self, run_ids: Collection[int]) -> dict[int, RunReport]:
        """The `run` rows of these runs (their stats without the step list), by id: what a run's line tells
        beyond its events. A run with no row (deleted) is missing."""
        ...

    async def usernames(self) -> list[str]:
        """Everyone the feed names, sorted: the console's « person » filter."""
        ...

    async def last_visit(self, thread_id: str | None) -> datetime | None:
        """When the PO last wrote in another conversation, before this one started; None: never."""
        ...


Executor = AsyncSession | AsyncConnection


def event_values(event: NewEvent) -> dict[str, Any]:
    """The row of an event, who, which run and which conversation read from the task when the event does
    not say."""
    return {
        "type": event.type,
        "actor": event.actor,
        "username": event.username or acting_user(),
        "run_id": event.run_id if event.run_id is not None else current_run(),
        "thread_id": event.thread_id if event.thread_id is not None else current_thread(),
        "refs": list(event.refs),
        "data": dict(event.data),
    }


async def stage(executor: Executor, *events: NewEvent) -> None:
    """Adds the events to the caller's transaction: they commit with the fact they record, or not at all."""
    if events:
        await executor.execute(insert(ActivityEvent).values([event_values(e) for e in events]))


async def record_quietly(activity: ActivityLog, event: NewEvent) -> None:
    """`record`, for a fact already done elsewhere: a feed that cannot be written is logged, never raised,
    so the fact (a switch flipped, a batch loaded) is not reported as failed."""
    try:
        await activity.record(event)
    except Exception as e:  # the database is down: the fact stands, its trace is lost
        log.warning("activity: %s not recorded (%s: %s)", event.type, type(e).__name__, e)


def _event(row: ActivityEvent) -> Event:
    return Event(
        id=row.id,
        at=row.at,
        type=row.type.value,
        actor=row.actor.value,
        username=row.username,
        run_id=row.run_id,
        thread_id=row.thread_id,
        refs=tuple(row.refs),
        data=dict(row.data),
    )


def window_filter(window: ActivityQuery) -> list[ColumnElement[bool]]:
    """The window as SQL conditions (shared by `query` and `counts`)."""
    conditions: list[ColumnElement[bool]] = []
    if window.after_id is not None:
        conditions.append(ActivityEvent.id > window.after_id)
    if window.before_id is not None:
        conditions.append(ActivityEvent.id < window.before_id)
    if window.since is not None:
        conditions.append(ActivityEvent.at >= window.since)
    if window.since_days is not None:
        conditions.append(ActivityEvent.at >= func.now() - timedelta(days=window.since_days))
    if window.until is not None:
        conditions.append(ActivityEvent.at < window.until)
    if window.usernames:
        conditions.append(ActivityEvent.username.in_(window.usernames))
    kinds: list[ColumnElement[bool]] = []
    if window.types:
        kinds.append(ActivityEvent.type.in_(window.types))
    if window.run_graphs:
        graph = ActivityEvent.data["graph"].astext
        kinds.append(and_(ActivityEvent.type.in_(RUN_EVENTS), graph.in_(window.run_graphs)))
    if kinds:
        conditions.append(or_(*kinds) if len(kinds) > 1 else kinds[0])
    if window.run_ids:
        conditions.append(ActivityEvent.run_id.in_(window.run_ids))
    return conditions


def runs_query(
    run_ids: Collection[int],
) -> Select[tuple[int, str, datetime, datetime | None, dict[str, Any]]]:
    """The runs' rows by primary key, their stats without the step list (the largest part, never read)."""
    stats = Run.stats.op("-", return_type=JSONB)("steps")
    return select(Run.id, Run.graph, Run.started_at, Run.finished_at, stats).where(Run.id.in_(run_ids))


class SqlActivityLog:
    """The feed in Postgres. The sessions are taken at the first use, not when the log is built: a route that
    records quietly (a generated batch, the backlog snapshot) still answers when the database is not
    configured."""

    def __init__(self, sessions: Callable[[], async_sessionmaker[AsyncSession]] = get_sessionmaker) -> None:
        self._sessions = sessions

    async def record(self, event: NewEvent) -> None:
        async with self._sessions()() as session, session.begin():
            await stage(session, event)

    async def latest_id(self) -> int:
        async with self._sessions()() as session:
            return await session.scalar(select(func.coalesce(func.max(ActivityEvent.id), 0))) or 0

    async def clock(self) -> datetime:
        async with self._sessions()() as session:
            now: datetime = (await session.execute(select(func.now()))).scalar_one()
            return now

    async def after(self, mark: int, limit: int) -> list[Event]:
        query = select(ActivityEvent).where(ActivityEvent.id > mark).order_by(ActivityEvent.id.desc())
        return await self._events(query.limit(min(limit, MAX_LIMIT)))

    async def query(self, window: ActivityQuery) -> list[Event]:
        query = select(ActivityEvent).where(*window_filter(window)).order_by(ActivityEvent.id.desc())
        return await self._events(query.limit(min(window.limit, MAX_LIMIT)))

    async def counts(self, window: ActivityQuery) -> dict[str, int]:
        query = (
            select(ActivityEvent.type, func.count())
            .where(*window_filter(window))
            .group_by(ActivityEvent.type)
        )
        async with self._sessions()() as session:
            rows = (await session.execute(query)).tuples()
            return {str(kind.value): n for kind, n in rows}

    async def runs(self, run_ids: Collection[int]) -> dict[int, RunReport]:
        if not run_ids:
            return {}
        async with self._sessions()() as session:
            rows = (await session.execute(runs_query(run_ids))).tuples()
            return {
                i: RunReport(i, graph, started, finished, dict(s or {}))
                for i, graph, started, finished, s in rows
            }

    async def usernames(self) -> list[str]:
        query = select(ActivityEvent.username).distinct().order_by(ActivityEvent.username)
        async with self._sessions()() as session:
            return list(await session.scalars(query))

    async def last_visit(self, thread_id: str | None) -> datetime | None:
        started = select(ChatThread.created_at).where(ChatThread.id == thread_id).scalar_subquery()
        query = select(func.max(ChatThread.updated_at)).where(
            ChatThread.id != (thread_id or ""),
            ChatThread.updated_at < func.coalesce(started, func.now()),
        )
        async with self._sessions()() as session:
            return await session.scalar(query)

    async def _events(self, query: Any) -> list[Event]:
        async with self._sessions()() as session:
            return [_event(row) for row in await session.scalars(query)]


@lru_cache
def get_activity_log() -> ActivityLog:
    """The API's feed (the tests override it with a fake)."""
    return SqlActivityLog()
