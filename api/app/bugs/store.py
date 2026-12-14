"""What the bug sheet graph reads and writes in Postgres (plan LB.2, LB.8), behind a Protocol the tests fake.

A sheet is a `story` row of kind `bug` (0029, ADR-119: « the story store with a kind »), so it shares the
story's lifecycle and its guards: `draft` → `approved` → `pushed`, or `set_aside` (« Laisser de côté »,
0038, ADR-127: kept and editable, and « Reprendre » (`take_back`) puts it back to `draft`, as a story); a
soft delete of a draft or a set-aside sheet only (`deleted_unsent`), cleared by « Annuler » while the
request still exists. Every read here keeps `kind = bug`; the story store's readers keep `kind = story`
(lane S, layer 4b).

Activity (ADR-064): a sheet tells the story events (`story.drafted`, `approved`, `pushed`, `set_aside`,
`taken_back`, `edited`, `deleted`, `restored`, `push_failed`) with `data.kind = bug` and the bug request as
its only key (« la fiche du bug REQ-m »), never a story key: the activity tells the kinds apart by
`data.kind`, so René's after-lines and the feed say « bug », not « story », with no event type of its own. A
send keeps Plane's id, its key and the priority sent.

Lists (`sheets_of`): one request's sheets or every request's, each row with what the Stories list shows of it:
the request's shown title, when the text was drafted, code's severity as drafted, the PO's now, the accounts.

Runs: one per invocation of the graph, `bug_sheet`, on the model the console chose for `stories` (one model
for what René drafts for the backlog).
"""

from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.changes.shown import request_title
from app.connectors.plane import Priority
from app.core.clock import now
from app.db import runs
from app.db.models import CustomerRequest, Run, Story, StoryKind, StoryStatus
from app.db.story_kinds import SHEETS
from app.domain.activity import NewEvent
from app.domain.keys import format_key
from app.domain.vocabulary import ActivityActor, Severity
from app.screens.provenance import RunRow, load_runs
from app.stories.store import EVENT_OF, Status, Told

GRAPH_NAME = "bug_sheet"
MODEL_GRAPH = "stories"  # the console's model choice a sheet runs on
KIND = "bug"


class SheetRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int | None  # None only on a deleted sheet whose request was deleted after it (0029)
    thread_id: str
    status: Status
    sheet: dict[str, Any]  # `BugSheet` as JSON: validated by the caller (`runner.sheet_of`)
    plane_issue_id: str | None = None
    push_error: str | None = None
    drafted_run_id: int | None = None
    deleted_at: datetime | None = None


class SheetRow(BaseModel):
    """A sheet in a list: enough to pick one, and what the Stories list shows of it."""

    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int
    thread_id: str
    title: str
    status: Status
    plane_issue_id: str | None = None
    push_error: str | None = None
    drafted_at: datetime | None = None  # the start of the run that wrote the current text
    request_title: str | None = None  # the bug request's shown title
    severity: Severity | None = None  # code's triage when the sheet was drafted (the payload's)
    severity_po: Severity | None = None  # the PO's override now (`request.po_severity`)
    accounts: int = 0  # the reporting accounts the sheet names


class SentSheet(BaseModel):
    """A bug whose sheet is in Plane: what its life is read from (LB.4)."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    sheet_id: int
    plane_issue_id: str


class SheetStore(Protocol):
    async def create_sheet(
        self, request_id: int, thread_id: str, sheet: dict[str, Any], *, drafted_run_id: int
    ) -> int:
        """A `draft` row of kind `bug`, with `story.drafted` staged (actor `rene`)."""
        ...

    async def update_sheet(
        self,
        sheet_id: int,
        *,
        sheet: dict[str, Any] | None = None,
        drafted_run_id: int | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        plane_ref: str | None = None,
        priority: Priority | None = None,
        push_error: str | None = None,
        clear_push_error: bool = False,
    ) -> None:
        """None leaves a field as it is. A status the graph sets once (approved, pushed, set_aside) and a
        failed send are told; `plane_ref` and `priority` go with the send's event, not stored."""
        ...

    async def edit_sheet(self, sheet_id: int, sheet: dict[str, Any]) -> None:
        """The PO's words, saved while the sheet waits or stays set aside, with `story.edited` staged."""
        ...

    async def take_back(self, sheet_id: int) -> None:
        """« Reprendre »: a set-aside sheet back to `draft`, with `story.taken_back` staged; nothing for a
        sheet in another status."""
        ...

    async def delete_sheet(self, sheet_id: int) -> bool:
        """Marks a live draft or set-aside sheet deleted (`story.deleted`); False when none was marked."""
        ...

    async def restore_sheet(self, sheet_id: int) -> bool:
        """Clears a deleted sheet's mark while its request exists (`story.restored`); False otherwise."""
        ...

    async def get_sheet(self, sheet_id: int) -> SheetRecord | None:
        """A sheet with a thread, by id: a deleted one too; None for no such row or a story's row."""
        ...

    async def sheets_of(self, request_id: int | None = None) -> list[SheetRow]:
        """The live sheets, newest first: one request's, or every request's (None)."""
        ...

    async def sent(self) -> list[SentSheet]:
        """Every live sheet sent to Plane, oldest first."""
        ...

    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...

    async def run_row(self, run_id: int) -> RunRow | None: ...


def sheet_event(
    told: Told,
    sheet_id: int,
    request_id: int | None,
    *,
    actor: ActivityActor = "po",
    data: dict[str, Any] | None = None,
) -> NewEvent:
    """`story.<told>` for a bug sheet: the bug request by key, `data.kind = bug` and the sheet's row id."""
    refs = (format_key("request", request_id),) if request_id is not None else ()
    return NewEvent(
        EVENT_OF[told], actor, refs=refs, data={"kind": KIND, "sheet_id": sheet_id} | (data or {})
    )


LIVE = Story.deleted_at.is_(None)
DELETABLE = (StoryStatus.DRAFT, StoryStatus.SET_ASIDE)
TOLD: frozenset[str] = frozenset({"approved", "pushed", "set_aside"})


class SqlSheetStore:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], clock: Callable[[], datetime] = now
    ) -> None:
        self._sessions = sessions
        self._clock = clock  # the demo clock (`DEMO_NOW`, rule 13): what a delete is dated

    async def create_sheet(
        self, request_id: int, thread_id: str, sheet: dict[str, Any], *, drafted_run_id: int
    ) -> int:
        async with self._sessions() as session, session.begin():
            row = Story(
                request_id=request_id,
                kind=StoryKind.BUG,
                payload=sheet,
                thread_id=thread_id,
                drafted_run_id=drafted_run_id,
            )
            session.add(row)
            await session.flush()
            await stage(session, sheet_event("drafted", row.id, request_id, actor="rene"))
            return row.id

    async def update_sheet(
        self,
        sheet_id: int,
        *,
        sheet: dict[str, Any] | None = None,
        drafted_run_id: int | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        plane_ref: str | None = None,
        priority: Priority | None = None,
        push_error: str | None = None,
        clear_push_error: bool = False,
    ) -> None:
        given: dict[str, Any] = {
            "payload": sheet,
            "drafted_run_id": drafted_run_id,
            "status": status,
            "plane_issue_id": plane_issue_id,
            "push_error": push_error,
        }
        values = {column: value for column, value in given.items() if value is not None}
        if clear_push_error:
            values["push_error"] = None
        if not values:
            return
        saved = update(Story).where(Story.id == sheet_id, SHEETS).values(**values).returning(Story.request_id)
        async with self._sessions() as session, session.begin():
            found = (await session.execute(saved)).one_or_none()
            if found is None:
                return
            if status in TOLD:
                sent = {"plane_issue_id": plane_issue_id, "plane_ref": plane_ref, "priority": priority}
                data = {k: v for k, v in sent.items() if v}
                await stage(session, sheet_event(status, sheet_id, found.request_id, data=data))
            if push_error is not None:
                await stage(session, sheet_event("push_failed", sheet_id, found.request_id))

    async def edit_sheet(self, sheet_id: int, sheet: dict[str, Any]) -> None:
        saved = (
            update(Story)
            .where(Story.id == sheet_id, SHEETS)
            .values(payload=sheet)
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(saved)).one_or_none()
            if found is not None:
                await stage(session, sheet_event("edited", sheet_id, found.request_id))

    async def take_back(self, sheet_id: int) -> None:
        taken = (
            update(Story)
            .where(Story.id == sheet_id, SHEETS, Story.status == StoryStatus.SET_ASIDE)
            .values(status=StoryStatus.DRAFT)
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(taken)).one_or_none()
            if found is not None:
                await stage(session, sheet_event("taken_back", sheet_id, found.request_id))

    async def delete_sheet(self, sheet_id: int) -> bool:
        marked = (
            update(Story)
            .where(Story.id == sheet_id, SHEETS, LIVE, Story.status.in_(DELETABLE))
            .values(deleted_at=self._clock())
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(marked)).one_or_none()
            if found is None:
                return False
            await stage(session, sheet_event("deleted", sheet_id, found.request_id))
            return True

    async def restore_sheet(self, sheet_id: int) -> bool:
        cleared = (
            update(Story)
            .where(Story.id == sheet_id, SHEETS, Story.deleted_at.is_not(None), Story.request_id.is_not(None))
            .values(deleted_at=None)
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(cleared)).one_or_none()
            if found is None:
                return False
            await stage(session, sheet_event("restored", sheet_id, found.request_id))
            return True

    async def get_sheet(self, sheet_id: int) -> SheetRecord | None:
        async with self._sessions() as session:
            row = await session.get(Story, sheet_id)
        if row is None or row.thread_id is None or row.kind != StoryKind.BUG:
            return None
        return SheetRecord(
            id=row.id,
            request_id=row.request_id,
            thread_id=row.thread_id,
            status=row.status.value,
            sheet=row.payload,
            plane_issue_id=row.plane_issue_id,
            push_error=row.push_error,
            drafted_run_id=row.drafted_run_id,
            deleted_at=row.deleted_at,
        )

    async def sheets_of(self, request_id: int | None = None) -> list[SheetRow]:
        query = (
            select(Story, Run.started_at, request_title(), CustomerRequest.po_severity)
            .join(CustomerRequest, CustomerRequest.id == Story.request_id)
            .outerjoin(Run, Run.id == Story.drafted_run_id)
            .where(SHEETS, LIVE, Story.thread_id.is_not(None))
            .order_by(Story.id.desc())
        )
        if request_id is not None:
            query = query.where(Story.request_id == request_id)
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            SheetRow(
                id=row.id,
                request_id=row.request_id,
                thread_id=row.thread_id or "",
                title=str(row.payload.get("title", "")),
                status=row.status.value,
                plane_issue_id=row.plane_issue_id,
                push_error=row.push_error,
                drafted_at=drafted_at,
                request_title=shown_title,
                severity=row.payload.get("severity"),
                severity_po=None if po_severity is None else po_severity.value,
                accounts=len(row.payload.get("accounts") or ()),
            )
            for row, drafted_at, shown_title, po_severity in rows
            if row.request_id is not None  # a live sheet always has one (`live_has_request`)
        ]

    async def sent(self) -> list[SentSheet]:
        query = (
            select(Story.request_id, Story.id, Story.plane_issue_id)
            .where(SHEETS, LIVE, Story.status == StoryStatus.PUSHED, Story.plane_issue_id.is_not(None))
            .order_by(Story.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            SentSheet(request_id=request_id, sheet_id=sheet_id, plane_issue_id=item)
            for request_id, sheet_id, item in rows
            if request_id is not None and item is not None
        ]

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, GRAPH_NAME, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)

    async def run_row(self, run_id: int) -> RunRow | None:
        return (await load_runs(self._sessions, [run_id])).get(run_id)
