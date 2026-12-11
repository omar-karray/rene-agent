"""The Plane backlog as the Flux page reads it (T7.6): a read-only snapshot of the project, cached in process.

A snapshot holds what `/backlog` lists and what `/feed` needs to tie a feedback to a work item:
- the work items of the project ingest reads (`PLANE_PROJECT`): reference (`CAD-12`), title, description
  (plain text, `connectors.plane.html_text`: it comes with the same list call), state and its group, and who
  wrote it (`external_source`: `cadenza-seed`, or `po-copilot` for a story René pushed);
- the comment ids under each work item: a comment feedback keeps its comment id as `source_ref`, not the work
  item it sits under, so this is the only way back to its parent;
- the intake tickets, intake id → work item: an intake feedback keeps the intake id.

Calls per snapshot: projects, states, work items and intake (paginated lists), then one comment list per work
item, `COMMENT_CONCURRENCY` at a time. The comment lists are the price of not storing a comment's parent at
ingest (ingest and the backlog matching read them the same way); about thirty calls for the seeded project,
under Plane's API rate limit (docs/PLANE.md) once per `SNAPSHOT_TTL_S`.

The cache keeps one snapshot per project for `SNAPSHOT_TTL_S` (the page stays fast while the PO clicks around)
and a failure for `FAILURE_TTL_S` (a Plane that is down is not hammered, and the feed does not wait on it at
every page). Concurrent readers share one read (single flight). `/backlog?refresh=true` reloads at once, after
a push. Nothing here writes to Plane.

**What changed in Plane** (René v2 P4, ADR-064): when a refreshed snapshot differs from the one it replaces
(work items added, removed, or moved to another state group), the cache tells `on_change`, and the API
records `backlog.changed` with the counts (`backlog_diff`). The first snapshot of a process has nothing to
compare with and tells nothing. The change was made in Plane, by someone René cannot name: actor `system`.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.activity.log import get_activity_log, record_quietly
from app.activity.scope import SYSTEM
from app.connectors.plane import PlaneClient, PlaneError, html_text
from app.core.settings import Settings
from app.domain.activity import NewEvent

SNAPSHOT_TTL_S = 60.0
FAILURE_TTL_S = 10.0
COMMENT_CONCURRENCY = 8
# A reader's patience with a cold snapshot (`SnapshotCache.within`); a warm one answers at once. `/feed` and
# the object pages wait this long for a work item's reference, then answer without it.
PLANE_WAIT_S = 3.0
DIFF_KEYS_SHOWN = 10  # the work items a `backlog.changed` event names, at most

UnavailableReason = Literal["unreachable", "no_project"]


class PlaneUnavailable(Exception):
    """The backlog could not be read: Plane did not answer or refused (`unreachable`), or the project is
    missing (`no_project`). The message is technical (English), never a secret."""

    def __init__(self, reason: UnavailableReason, message: str) -> None:
        super().__init__(message)
        self.reason: UnavailableReason = reason


class PlaneItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str  # Plane's id: what `request.plane_issue_id` and `story.plane_issue_id` store
    sequence_id: int
    ref: str  # what the PO reads in Plane, e.g. CAD-12
    title: str
    # Plain text, as written in Plane: by the team, by René (a pushed story), or by a customer (an accepted
    # intake ticket, its sender's line included): data, never shown as is to a model (rule 11).
    description: str = ""
    state: str  # the state's name in the project ("In Progress")
    group: str  # Plane's state group: backlog | unstarted | started | completed | cancelled ("" if unknown)
    external_source: str | None = None
    external_id: str | None = None
    comment_ids: tuple[str, ...] = ()
    completed_at: datetime | None = None  # when it entered `completed`: a bug fix date (`domain/bugs`, LB.4)


class BacklogSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    project: str  # the identifier, e.g. CAD
    items: tuple[PlaneItem, ...]
    intake: Mapping[str, str] = {}  # intake id → its work item id

    def comment_parents(self) -> dict[str, str]:
        """Comment id → the work item it sits under."""
        return {c: item.id for item in self.items for c in item.comment_ids}


async def read_snapshot(plane: PlaneClient, identifier: str) -> BacklogSnapshot:
    """Every work item of the project `identifier`, with its comment ids, and the intake tickets."""
    try:
        project = next((p for p in await plane.projects() if p.identifier == identifier), None)
        if project is None:
            raise PlaneUnavailable("no_project", f"no project {identifier!r} in the Plane workspace")
        states = {s.id: s for s in await plane.states(project.id)}
        work_items = await plane.work_items(project.id)
        intake = await plane.intake_items(project.id) if project.intake_view else []
        gate = asyncio.Semaphore(COMMENT_CONCURRENCY)

        async def comment_ids(item_id: str) -> tuple[str, ...]:
            async with gate:
                return tuple(c.id for c in await plane.comments(project.id, item_id))

        comments = await asyncio.gather(*(comment_ids(w.id) for w in work_items))
    except PlaneError as e:
        raise PlaneUnavailable("unreachable", str(e)) from e
    items = []
    for w, ids in zip(work_items, comments, strict=True):
        state = states.get(w.state or "")
        items.append(
            PlaneItem(
                id=w.id,
                sequence_id=w.sequence_id,
                ref=f"{identifier}-{w.sequence_id}",
                title=w.name,
                description=html_text(w.description_html),
                state=state.name if state else "",
                group=state.group if state else "",
                external_source=w.external_source,
                external_id=w.external_id,
                comment_ids=ids,
                completed_at=w.completed_at,
            )
        )
    return BacklogSnapshot(
        project=identifier,
        items=tuple(sorted(items, key=lambda i: i.sequence_id)),
        intake={i.id: i.issue for i in intake},
    )


def backlog_diff(before: BacklogSnapshot, after: BacklogSnapshot) -> NewEvent | None:
    """`backlog.changed` between two snapshots of one project: work items added, removed, moved to another
    state group (counts, and the keys of the first few); None when none of that changed (a title edited in
    Plane is not a change of the backlog's shape)."""
    old = {item.id: item for item in before.items}
    new = {item.id: item for item in after.items}
    added = [new[i].ref for i in new.keys() - old.keys()]
    removed = [old[i].ref for i in old.keys() - new.keys()]
    moved = [new[i].ref for i in new.keys() & old.keys() if new[i].group != old[i].group]
    if not (added or removed or moved):
        return None
    data = {"added": len(added), "removed": len(removed), "moved": len(moved), "total": len(after.items)}
    refs = tuple(sorted([*added, *removed, *moved], key=_sequence))[:DIFF_KEYS_SHOWN]
    return NewEvent("backlog.changed", "system", refs=refs, data=data, username=SYSTEM)


def _sequence(ref: str) -> int:
    return int(ref.rsplit("-", 1)[-1])


OnChange = Callable[[BacklogSnapshot, BacklogSnapshot], Awaitable[None]]


async def record_backlog_changes(before: BacklogSnapshot, after: BacklogSnapshot) -> None:
    """The live `on_change`: the diff recorded in the activity feed, never failing the read that saw it."""
    if (event := backlog_diff(before, after)) is not None:
        await record_quietly(get_activity_log(), event)


def plane_loader(settings: Settings) -> Callable[[], Awaitable[BacklogSnapshot]]:
    """A snapshot read with a fresh client each time: nothing stays open between reads."""

    async def load() -> BacklogSnapshot:
        async with PlaneClient.from_settings(settings) as plane:
            return await read_snapshot(plane, settings.plane_project)

    return load


# ── Cache ───────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Entry:
    expires: float
    snapshot: BacklogSnapshot | None = None
    error: PlaneUnavailable | None = None


class SnapshotCache:
    """A project's snapshot, kept `ttl` seconds (a failure `failure_ttl`), read once for concurrent calls."""

    def __init__(
        self,
        load: Callable[[], Awaitable[BacklogSnapshot]],
        *,
        ttl: float = SNAPSHOT_TTL_S,
        failure_ttl: float = FAILURE_TTL_S,
        clock: Callable[[], float] = time.monotonic,
        on_change: OnChange | None = None,
    ) -> None:
        """`on_change(before, after)`: told each refreshed snapshot with the one it replaces (ADR-064)."""
        self._load = load
        self._on_change = on_change
        self._ttl = ttl
        self._failure_ttl = failure_ttl
        self._clock = clock
        self._entry: _Entry | None = None
        self._task: asyncio.Task[BacklogSnapshot] | None = None

    async def get(self, *, refresh: bool = False) -> BacklogSnapshot:
        """The snapshot, from the cache while fresh; `PlaneUnavailable` if Plane cannot be read."""
        entry = self._entry
        if not refresh and entry is not None and self._clock() < entry.expires:
            if entry.error is not None:
                raise entry.error
            assert entry.snapshot is not None
            return entry.snapshot
        return await asyncio.shield(self._read())

    async def within(self, seconds: float) -> BacklogSnapshot | None:
        """The snapshot if it can be had within `seconds`, else None: the feed never waits longer on Plane.
        A read still running goes on for the next caller."""
        try:
            return await asyncio.wait_for(self.get(), seconds)
        except (PlaneUnavailable, TimeoutError):
            return None

    def _read(self) -> asyncio.Task[BacklogSnapshot]:
        task = self._task
        # One read at a time; a task of another event loop (a test client's) is never awaited here.
        if task is None or task.done() or task.get_loop() is not asyncio.get_running_loop():
            task = self._task = asyncio.ensure_future(self._refresh())
            task.add_done_callback(_retrieved)
        return task

    async def _refresh(self) -> BacklogSnapshot:
        try:
            snapshot = await self._load()
        except PlaneUnavailable as e:
            self._entry = _Entry(expires=self._clock() + self._failure_ttl, error=e)
            raise
        before = self._entry.snapshot if self._entry is not None else None
        self._entry = _Entry(expires=self._clock() + self._ttl, snapshot=snapshot)
        if before is not None and self._on_change is not None:
            await self._on_change(before, snapshot)
        return snapshot


def _retrieved(task: asyncio.Task[BacklogSnapshot]) -> None:
    """Marks a failed read's error as seen: a caller that timed out no longer awaits it."""
    if not task.cancelled():
        task.exception()


_CACHES: dict[str, SnapshotCache] = {}


def snapshot_cache(settings: Settings) -> SnapshotCache:
    """The process's cache for the configured project (keyed by its identifier)."""
    key = f"{settings.plane_workspace_slug}/{settings.plane_project}"
    if key not in _CACHES:
        _CACHES[key] = SnapshotCache(plane_loader(settings), on_change=record_backlog_changes)
    return _CACHES[key]
