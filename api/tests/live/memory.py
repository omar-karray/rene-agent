"""The work log as the screens read it, in memory (`app/live/store.py`'s semantics): the routes' tests, and
the twin the SQL store is held to (`test_store_sql.py`)."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from app.live.store import MAX_ROWS, RECENT_S, Focus, WorkView

NOW = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)


def row(id: int, step: str, kind: Any, object_id: int | None, phase: Any, **over: Any) -> WorkView:
    values: dict[str, Any] = {
        "id": id,
        "at": NOW - timedelta(seconds=over.pop("ago", 0)),
        "run_id": over.pop("run_id", 1),
        "graph": "analyze",
        "step": step,
        "kind": kind,
        "object_id": object_id,
        "draft": None,
        "phase": phase,
        "outcome": {},
        "call_seq": None,
    }
    return WorkView(**(values | over))


@dataclass
class MemoryLiveWork:
    rows: list[WorkView] = field(default_factory=list)
    live_runs: set[int] = field(default_factory=lambda: {1})  # unfinished, their lock held
    clock: datetime = NOW

    def _focused(self, r: WorkView, focus: Focus) -> bool:
        return (focus.kind is None or r.kind == focus.kind) and (
            focus.object_id is None or r.object_id == focus.object_id
        )

    async def now(self, focus: Focus) -> list[WorkView]:
        latest: dict[tuple[Any, ...], WorkView] = {}
        for r in sorted(self.rows, key=lambda r: r.id):
            if r.run_id in self.live_runs and self._focused(r, focus):
                key = (r.kind, r.object_id) if r.object_id is not None else (r.kind, None, r.run_id, r.draft)
                latest[key] = r
        return sorted((r for r in latest.values() if r.phase == "start"), key=lambda r: r.id)[:MAX_ROWS]

    async def recent(self, focus: Focus, seconds: int = RECENT_S) -> list[WorkView]:
        since = self.clock - timedelta(seconds=seconds)
        found = [r for r in self.rows if r.phase != "start" and r.at >= since and self._focused(r, focus)]
        return sorted(found, key=lambda r: r.id)[-MAX_ROWS:]

    async def after(self, mark: int, limit: int = MAX_ROWS) -> list[WorkView]:
        return sorted((r for r in self.rows if r.id > mark), key=lambda r: r.id)[:limit]

    async def latest_id(self) -> int:
        return max((r.id for r in self.rows), default=0)
