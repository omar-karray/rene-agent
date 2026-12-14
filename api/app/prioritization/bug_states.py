"""What the plan's bugs view reads beside triage (rev 2, Priorisation's bugs view): each bug's status (the
PO's decision before sending) and its latest live sheet with, once sent, its work item in the Plane mirror.

Read by `ranking.plan_view` through `PrioritizationContext.bug_states`, never by a what-if. The sheets are the
`story` rows of kind `bug` (`db.story_kinds.SHEETS`), read in one query, the latest live one per request; the
mirror is read only when a sheet was sent, and a mirror that does not answer in `PLANE_WAIT_S` leaves the
item unknown (the row then says « dans Plane » with no reference): the plan never waits on Plane. The bug's
life (sent, fixed, reopened) is code's, in `ranking`, from the item and triage's own reports.
"""

from collections.abc import Awaitable, Callable, Collection
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.backlog.snapshot import PLANE_WAIT_S, BacklogSnapshot, PlaneItem, snapshot_cache
from app.core.settings import Settings
from app.db.models import CustomerRequest, Story
from app.db.story_kinds import SHEETS
from app.domain.bugs import SentItem
from app.domain.vocabulary import StoryStatus
from app.prioritization.context import BugState, SheetRow


def sheet_row(
    sheet_id: int, status: StoryStatus, plane_issue_id: str | None, items: dict[str, PlaneItem]
) -> SheetRow:
    """A stored sheet with its work item from the mirror, when sent and found there. Pure."""
    item = items.get(plane_issue_id) if plane_issue_id else None
    return SheetRow(
        id=sheet_id,
        status=status,
        plane_ref=None if item is None else item.ref,
        item=None if item is None else SentItem(group=item.group, completed_at=item.completed_at),
    )


@dataclass(frozen=True)
class SqlBugStates:
    sessions: async_sessionmaker[AsyncSession]
    snapshot: Callable[[float], Awaitable[BacklogSnapshot | None]]  # `SnapshotCache.within`

    @classmethod
    def live(cls, settings: Settings, sessions: async_sessionmaker[AsyncSession]) -> "SqlBugStates":
        return cls(sessions, snapshot_cache(settings).within)

    async def states(self, request_ids: Collection[int]) -> dict[int, BugState]:
        if not request_ids:
            return {}
        ids = list(request_ids)
        statuses = select(CustomerRequest.id, CustomerRequest.bug_status).where(CustomerRequest.id.in_(ids))
        sheets = (
            select(Story.id, Story.request_id, Story.status, Story.plane_issue_id)
            .where(SHEETS, Story.deleted_at.is_(None), Story.request_id.in_(ids))
            .order_by(Story.id.desc())
        )
        async with self.sessions() as session:
            status_rows = (await session.execute(statuses)).tuples().all()
            sheet_rows = (await session.execute(sheets)).tuples().all()
        latest: dict[int, tuple[int, StoryStatus, str | None]] = {}
        for sheet_id, request_id, status, plane_issue_id in sheet_rows:
            if request_id is not None and request_id not in latest:  # newest first: the first is the latest
                latest[request_id] = (sheet_id, status.value, plane_issue_id)
        items = await self._items(any(sent for _, _, sent in latest.values()))
        return {
            request_id: BugState(
                status=status.value if status is not None else "to_triage",
                sheet=sheet_row(*latest[request_id], items) if request_id in latest else None,
            )
            for request_id, status in status_rows
        }

    async def _items(self, any_sent: bool) -> dict[str, PlaneItem]:
        """The mirror's work items by id; Plane is not read when no sheet was sent."""
        if not any_sent:
            return {}
        mirror = await self.snapshot(PLANE_WAIT_S)
        return {} if mirror is None else {item.id: item for item in mirror.items}
