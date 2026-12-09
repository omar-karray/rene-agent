"""The activity feed in memory (ADR-064), and a reader of the events a statement inserts.

`FakeActivityLog` keeps `ActivityLog`'s contract: ids grow, lists come newest first, `counts` covers the whole
window, `since_days` reads the fake's own clock (`now`), never the machine's; `runs` answers the rows given in
`reports`.
"""

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.dialects import postgresql

from app.activity.log import MAX_LIMIT, ActivityQuery, event_values
from app.domain.activity import RUN_EVENTS, Event, NewEvent, RunReport

T0 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


def event(
    id: int,
    type: str,
    actor: str = "pipeline",
    *,
    at: datetime | None = None,
    username: str = "local",
    run_id: int | None = None,
    thread_id: str | None = None,
    refs: tuple[str, ...] = (),
    **data: Any,
) -> Event:
    """An event as read back, `at` one minute per id after `T0` unless given."""
    return Event.model_validate(
        {
            "id": id,
            "at": at or T0 + timedelta(minutes=id),
            "type": type,
            "actor": actor,
            "username": username,
            "run_id": run_id,
            "thread_id": thread_id,
            "refs": refs,
            "data": data,
        }
    )


@dataclass
class FakeActivityLog:
    events: list[Event] = field(default_factory=list)  # oldest first, as written
    now: datetime = T0 + timedelta(days=1)
    visit: datetime | None = None  # what `last_visit` answers
    down: bool = False  # every read and write raises, as a database that is gone
    windows: list[ActivityQuery] = field(default_factory=list)  # every window `query` was asked
    reports: dict[int, RunReport] = field(default_factory=dict)  # the `run` rows `runs` answers, by id
    runs_read: list[list[int]] = field(default_factory=list)  # every set of runs `runs` was asked

    def _check(self) -> None:
        if self.down:
            raise ConnectionError("database is down")

    async def record(self, new: NewEvent) -> None:
        self._check()
        row = event_values(new)
        self.events.append(
            Event.model_validate(
                {**row, "id": len(self.events) + 1, "at": self.now, "refs": tuple(row["refs"])}
            )
        )

    async def latest_id(self) -> int:
        self._check()
        return max((e.id for e in self.events), default=0)

    async def clock(self) -> datetime:
        self._check()
        return self.now

    async def after(self, mark: int, limit: int) -> list[Event]:
        self._check()
        return [e for e in reversed(self.events) if e.id > mark][: min(limit, MAX_LIMIT)]

    @staticmethod
    def _kind(e: Event, w: ActivityQuery) -> bool:
        """`types` and `run_graphs`: either one when both are given (`log.window_filter`)."""
        if not w.types and not w.run_graphs:
            return True
        run = e.type in RUN_EVENTS and e.data.get("graph") in w.run_graphs
        return e.type in w.types or run

    def _in(self, e: Event, w: ActivityQuery) -> bool:
        return (
            (w.after_id is None or e.id > w.after_id)
            and (w.before_id is None or e.id < w.before_id)
            and (w.since is None or e.at >= w.since)
            and (w.since_days is None or e.at >= self.now - timedelta(days=w.since_days))
            and (w.until is None or e.at < w.until)
            and (not w.usernames or e.username in w.usernames)
            and self._kind(e, w)
            and (not w.run_ids or e.run_id in w.run_ids)
        )

    async def query(self, window: ActivityQuery) -> list[Event]:
        self._check()
        self.windows.append(window)
        return [e for e in reversed(self.events) if self._in(e, window)][: min(window.limit, MAX_LIMIT)]

    async def counts(self, window: ActivityQuery) -> dict[str, int]:
        self._check()
        return dict(Counter(str(e.type) for e in self.events if self._in(e, window)))

    async def runs(self, run_ids: Collection[int]) -> dict[int, RunReport]:
        self._check()
        self.runs_read.append(sorted(run_ids))
        return {i: self.reports[i] for i in run_ids if i in self.reports}

    async def usernames(self) -> list[str]:
        self._check()
        return sorted({e.username for e in self.events})

    async def last_visit(self, thread_id: str | None) -> datetime | None:
        self._check()
        return self.visit


def inserted(statement: Any) -> list[dict[str, Any]]:
    """The rows an `insert(ActivityEvent).values([...])` statement writes, as dicts (its compiled params)."""
    params = statement.compile(dialect=postgresql.dialect()).params
    rows: dict[int, dict[str, Any]] = {}
    for name, value in params.items():
        column, _, index = name.rpartition("_m")
        rows.setdefault(int(index), {})[column] = value
    return [rows[i] for i in sorted(rows)]


def activity_rows(statements: list[Any]) -> list[dict[str, Any]]:
    """Every activity row a list of executed statements inserted, in order."""
    found: list[dict[str, Any]] = []
    for statement in statements:
        table = getattr(statement, "table", None)
        if getattr(statement, "is_insert", False) and getattr(table, "name", "") == "activity_event":
            found.extend(inserted(statement))
    return found
