"""What the PO's changes read and write in Postgres (ADR-063), behind a Protocol the tests fake in memory.

Everything happens inside one `transaction()`: the service reads a target and the proposal or entry it acts on
with a row lock (`lock=True`, `SELECT … FOR UPDATE`), so two decisions on one proposal, or two undos of one
entry, run one after the other and the second sees the first's outcome. The unique keys of `change_log`
(`proposal_id`, `undoes_id`) are the last guard: a violation is `AlreadyLogged`, and the service reads what
won.

An operation reads the rows it changes as snapshots (`request`, `theme`, `need`, `feedback`: `domain.changes.
RequestState` and its siblings: a request counts its live stories, rev 2, ADR-114) and writes through a closed
vocabulary (`domain.changes.Write`): the PO's own text
(`set_own`), the keep mark (`keep`), a request's theme, needs into a request or set aside, a request deleted
or put back with its id, the PO's override of a request's priority (`set_priority`: a new PO `score` row,
TV.1 V3). This is the one place in the code that writes `po_title`, `po_label` and the PO's
four facts of ADR-065 (`po_kept_at`, `excluded_at`; `reading_frozen_at` is cleared only by
`changes/keep.forget`): `tests/changes/test_guard.py` holds every other module to it. After the writes,
`refresh` makes what is derived from the needs follow (G2): the requests' centroids and evidence, the themes'
members and centroids, with the analysis stores' own functions.

`record` writes an activity event in the same transaction (ADR-064): the service records `change.applied` or
`change.undone` beside each entry, so the feed and the log never disagree.
"""

from collections.abc import AsyncIterator, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from app.activity.log import stage
from app.analysis.requests.store import recenter_request, rewrite_evidence
from app.analysis.themes.store import recenter_theme, rewrite_members
from app.db.models import (
    BugStatus,
    ChangeLog,
    ChangeProposal,
    ChatThread,
    CustomerRequest,
    Feedback,
    FeedbackNeed,
    Framework,
    RequestKind,
    RequestStatus,
    Score,
    ScoreSource,
    Severity,
    Story,
    Theme,
)
from app.domain.activity import NewEvent
from app.domain.changes import (
    FeedbackState,
    NeedState,
    RequestRow,
    RequestState,
    Target,
    TargetType,
    ThemeState,
)
from app.domain.vocabulary import ChangeActor, ChangeOperation, ChangeVia, ProposalStatus
from app.prioritization.overrides.model import Override


class AlreadyLogged(RuntimeError):
    """A `change_log` unique key refused the entry: the proposal applied, or the entry undone, meanwhile."""


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class ProposalRow(_Row):
    id: int
    thread_id: str | None
    operation: ChangeOperation
    targets: list[str]
    payload: dict[str, Any]
    expected: dict[str, Any]
    diff: dict[str, Any]
    status: ProposalStatus
    created_at: datetime
    decided_at: datetime | None


class NewProposal(_Row):
    thread_id: str | None
    operation: ChangeOperation
    targets: list[str]
    payload: dict[str, Any]
    expected: dict[str, Any]
    diff: dict[str, Any]


class NewEntry(_Row):
    actor: ChangeActor
    via: ChangeVia
    operation: ChangeOperation
    targets: list[str]
    before: dict[str, Any]
    after: dict[str, Any]
    inverse: dict[str, Any] | None
    proposal_id: int | None = None
    thread_id: str | None = None
    undoes_id: int | None = None


class EntryRow(NewEntry):
    id: int
    at: datetime


class ChangeTx(Protocol):
    """One transaction's reads and writes."""

    async def request(self, request_id: int, *, lock: bool = False) -> RequestState | None:
        """The request, its needs, its live stories (the soft-deleted ones apart) and PO priority (its
        current override); None when it does not exist."""
        ...

    async def theme(self, theme_id: int, *, lock: bool = False) -> ThemeState | None:
        """The theme and its requests; None when it does not exist."""
        ...

    async def need(self, need_id: int, *, lock: bool = False) -> NeedState | None: ...

    async def feedback(self, feedback_id: int, *, lock: bool = False) -> FeedbackState | None:
        """The feedback's facts and its needs (rev 2: `exclude`, `include`, the need operations)."""
        ...

    async def set_own(self, target: Target, own: str | None) -> None: ...

    async def keep(self, target: Target) -> None:
        """The keep mark (`po_kept_at`), set once: a row already kept keeps its first mark."""
        ...

    async def unkeep(self, target: Target) -> None:
        """The keep mark lifted (the bench's tidy-up, `Changes.withdraw_thread`); none on a row gone."""
        ...

    async def set_theme(self, request_id: int, theme_id: int | None) -> None:
        """A theme deleted since (by a reset) leaves the request unthemed."""
        ...

    async def set_needs(
        self, need_ids: Collection[int], request_id: int | None, excluded: bool, later: bool = False
    ) -> None:
        """Both facts written each time: a need placed in a request is no longer set aside."""
        ...

    async def delete_request(self, request_id: int) -> None: ...

    async def reserve_request_id(self) -> int:
        """A request id never given before, for a request proposed before it exists (P7's `create`): the
        table's own sequence, so a run's next request never takes it. An id never used is a gap, nothing
        else."""
        ...

    async def insert_request(self, row: RequestRow) -> None:
        """The row back with its id; a theme deleted since leaves it unthemed."""
        ...

    async def set_priority(self, request_id: int, override: Override) -> None:
        """The request's override as a new PO `score` row: the latest one is the current state (an empty
        override clears it)."""
        ...

    async def refresh(self, request_ids: Collection[int]) -> None:
        """What is derived from the needs, after the writes: these requests' centroids and evidence (those
        that exist), then every theme's members, and the centroids of the themes whose members changed."""
        ...

    async def add_proposal(self, new: NewProposal) -> ProposalRow:
        """A `waiting` proposal. A thread with no history row (its creation failed) is stored as NULL."""
        ...

    async def proposal(self, proposal_id: int, *, lock: bool = False) -> ProposalRow | None: ...

    async def proposals_in(self, thread_id: str, limit: int) -> list[ProposalRow]:
        """The thread's proposals, newest first."""
        ...

    async def close_proposal(self, proposal_id: int, status: ProposalStatus) -> ProposalRow:
        """Sets its status and `decided_at`."""
        ...

    async def add_entry(self, new: NewEntry) -> EntryRow:
        """Raises `AlreadyLogged` on a unique key (`proposal_id`, `undoes_id`): the transaction is lost."""
        ...

    async def entry(self, entry_id: int, *, lock: bool = False) -> EntryRow | None: ...

    async def entry_of(self, proposal_id: int) -> EntryRow | None:
        """The entry a proposal's apply wrote; None: not applied."""
        ...

    async def entries_of(self, target: Target) -> list[EntryRow]:
        """Every entry that names the target, newest first."""
        ...

    async def entries_in(self, thread_id: str) -> list[EntryRow]:
        """The entries a thread's proposals wrote, newest first (an undo is logged with no thread)."""
        ...

    async def undoers(self, entry_ids: Collection[int]) -> dict[int, int]:
        """Entry id → the id of the entry that undid it, for those undone."""
        ...

    async def record(self, event: NewEvent) -> None:
        """An activity event, written in this transaction beside the entry it tells (ADR-064)."""
        ...


class ChangeStore(Protocol):
    def transaction(self) -> AbstractAsyncContextManager[ChangeTx]:
        """Commits when the block ends, rolls back when it raises."""
        ...


# ── Postgres ────────────────────────────────────────────────────────────────────────────────────────


def _proposal(row: ChangeProposal) -> ProposalRow:
    return ProposalRow(
        id=row.id,
        thread_id=row.thread_id,
        operation=row.operation.value,
        targets=list(row.targets),
        payload=dict(row.payload),
        expected=dict(row.expected),
        diff=dict(row.diff),
        status=row.status.value,
        created_at=row.created_at,
        decided_at=row.decided_at,
    )


def _entry(row: ChangeLog) -> EntryRow:
    return EntryRow(
        id=row.id,
        proposal_id=row.proposal_id,
        actor=row.actor.value,
        via=row.via.value,
        thread_id=row.thread_id,
        operation=row.operation.value,
        targets=list(row.targets),
        before=dict(row.before),
        after=dict(row.after),
        inverse=None if row.inverse is None else dict(row.inverse),
        undoes_id=row.undoes_id,
        at=row.at,
    )


@dataclass(frozen=True)
class _Columns:
    """A target type's row: its id, the PO's own text, the keep mark."""

    table: type[CustomerRequest] | type[Theme]
    id: InstrumentedAttribute[int]
    own: InstrumentedAttribute[str | None]
    kept: InstrumentedAttribute[datetime | None]


COLUMNS: dict[TargetType, _Columns] = {
    "request": _Columns(
        CustomerRequest, CustomerRequest.id, CustomerRequest.po_title, CustomerRequest.po_kept_at
    ),
    "theme": _Columns(Theme, Theme.id, Theme.po_label, Theme.po_kept_at),
}


def _existing_theme(theme_id: int | None) -> Any:
    """The theme's id if it still exists, else NULL (a reset may have deleted it since)."""
    return None if theme_id is None else select(Theme.id).where(Theme.id == theme_id).scalar_subquery()


class SqlChangeTx:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._themes: set[int] = set()  # themes whose requests the writes changed: `refresh` rewrites them

    async def _touch(self, request_ids: Collection[int]) -> None:
        """The themes these requests are in now: their members change with them."""
        if request_ids:
            self._themes |= {
                t
                for t in await self._session.scalars(
                    select(CustomerRequest.theme_id).where(CustomerRequest.id.in_(sorted(request_ids)))
                )
                if t is not None
            }

    async def request(self, request_id: int, *, lock: bool = False) -> RequestState | None:
        r = CustomerRequest
        query = select(
            r.id,
            r.title,
            r.description,
            r.theme_id,
            r.kind,
            r.plane_issue_id,
            r.status,
            r.backlog_match,
            r.first_run_id,
            r.po_title,
            r.po_kept_at,
            r.bug_status,
            r.po_severity,
            r.po_severity_note,
        ).where(r.id == request_id)
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        needs = await self._session.scalars(
            select(FeedbackNeed.id).where(FeedbackNeed.request_id == request_id).order_by(FeedbackNeed.id)
        )
        stories = (
            await self._session.execute(
                select(Story.id, Story.deleted_at).where(Story.request_id == request_id).order_by(Story.id)
            )
        ).all()
        latest_po = await self._session.scalar(
            select(Score.details)
            .where(Score.request_id == request_id, Score.source == ScoreSource.PO)
            .order_by(Score.created_at.desc(), Score.id.desc())
            .limit(1)
        )
        override = Override.model_validate(latest_po or {})
        i, title, description, theme, kind, plane, status, match, run, own, kept, bug, severity, note = found
        return RequestState(
            row=RequestRow(
                id=i,
                title=title,
                description=description,
                theme_id=theme,
                kind=str(kind),
                plane_issue_id=plane,
                status=str(status),
                backlog_match=match,
                first_run_id=run,
                po_title=own,
                po_kept_at=kept,
                bug_status=None if bug is None else bug.value,
                po_severity=None if severity is None else severity.value,
                po_severity_note=note,
            ),
            need_ids=tuple(needs),
            stories=sum(1 for _, deleted in stories if deleted is None),
            po_priority=not override.empty,
            override=override,
            deleted_stories=tuple(story for story, deleted in stories if deleted is not None),
        )

    async def theme(self, theme_id: int, *, lock: bool = False) -> ThemeState | None:
        query = select(Theme.id, Theme.label, Theme.po_label, Theme.po_kept_at).where(Theme.id == theme_id)
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        requests = await self._session.scalars(
            select(CustomerRequest.id)
            .where(CustomerRequest.theme_id == theme_id)
            .order_by(CustomerRequest.id)
        )
        return ThemeState(
            id=found[0], label=found[1], po_label=found[2], po_kept_at=found[3], request_ids=tuple(requests)
        )

    async def need(self, need_id: int, *, lock: bool = False) -> NeedState | None:
        n = FeedbackNeed
        query = select(
            n.id,
            n.feedback_id,
            n.request_id,
            n.excluded_at,
            n.statement,
            n.later_at,
            n.po_statement,
            n.kind,
            n.origin,
        ).where(n.id == need_id)
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        i, feedback, request, excluded, statement, later, po_statement, kind, origin = found
        return NeedState(
            id=i,
            feedback_id=feedback,
            request_id=request,
            excluded=excluded is not None,
            statement=statement,
            later=later is not None,
            po_statement=po_statement,
            kind=kind.value,
            origin=origin.value,
        )

    async def feedback(self, feedback_id: int, *, lock: bool = False) -> FeedbackState | None:
        f = Feedback
        query = select(f.id, f.excluded_at, f.reading_frozen_at, f.suspicious_instruction).where(
            f.id == feedback_id
        )
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        needs = await self._session.scalars(
            select(FeedbackNeed.id).where(FeedbackNeed.feedback_id == feedback_id).order_by(FeedbackNeed.id)
        )
        i, excluded, frozen, flagged = found
        return FeedbackState(
            id=i,
            excluded=excluded is not None,
            frozen=frozen is not None,
            flagged=bool(flagged),
            need_ids=tuple(needs),
        )

    async def set_own(self, target: Target, own: str | None) -> None:
        columns = COLUMNS[target.type]
        await self._session.execute(
            update(columns.table).where(columns.id == target.id).values({columns.own.key: own})
        )

    async def keep(self, target: Target) -> None:
        columns = COLUMNS[target.type]
        await self._session.execute(
            update(columns.table)
            .where(columns.id == target.id, columns.kept.is_(None))
            .values({columns.kept.key: func.now()})
        )

    async def unkeep(self, target: Target) -> None:
        columns = COLUMNS[target.type]
        await self._session.execute(
            update(columns.table).where(columns.id == target.id).values({columns.kept.key: None})
        )

    async def set_theme(self, request_id: int, theme_id: int | None) -> None:
        await self._touch([request_id])
        if theme_id is not None:
            self._themes.add(theme_id)
        await self._session.execute(
            update(CustomerRequest)
            .where(CustomerRequest.id == request_id)
            .values(theme_id=_existing_theme(theme_id))
        )

    async def set_needs(
        self, need_ids: Collection[int], request_id: int | None, excluded: bool, later: bool = False
    ) -> None:
        if not need_ids:
            return
        held = select(FeedbackNeed.request_id).where(FeedbackNeed.id.in_(sorted(need_ids)))
        await self._touch(
            [r for r in await self._session.scalars(held) if r is not None]
            + ([request_id] if request_id else [])
        )
        await self._session.execute(
            update(FeedbackNeed)
            .where(FeedbackNeed.id.in_(sorted(need_ids)))
            .values(
                request_id=request_id,
                excluded_at=func.now() if excluded else None,
                later_at=func.now() if later else None,
            )
        )

    async def delete_request(self, request_id: int) -> None:
        await self._touch([request_id])
        await self._session.execute(delete(CustomerRequest).where(CustomerRequest.id == request_id))

    async def reserve_request_id(self) -> int:
        reserved = await self._session.scalar(
            select(func.nextval(func.pg_get_serial_sequence("request", "id")))
        )
        assert reserved is not None
        return int(reserved)

    async def insert_request(self, row: RequestRow) -> None:
        await self._session.execute(
            insert(CustomerRequest).values(
                id=row.id,
                title=row.title,
                description=row.description,
                theme_id=_existing_theme(row.theme_id),
                kind=RequestKind(row.kind),
                plane_issue_id=row.plane_issue_id,
                status=RequestStatus(row.status),
                backlog_match=row.backlog_match,
                first_run_id=row.first_run_id,
                po_title=row.po_title,
                po_kept_at=row.po_kept_at,
                bug_status=None if row.bug_status is None else BugStatus(row.bug_status),
                po_severity=None if row.po_severity is None else Severity(row.po_severity),
                po_severity_note=row.po_severity_note,
            )
        )

    async def set_priority(self, request_id: int, override: Override) -> None:
        # The columns v1's readers show beside `details` (Effort, ceiling, note), as v1's override wrote them.
        self._session.add(
            Score(
                request_id=request_id,
                framework=Framework.RICE,
                effort=override.effort_points,
                moscow=override.moscow,
                rationale=override.note,
                source=ScoreSource.PO,
                details=override.model_dump(mode="json"),
            )
        )
        await self._session.flush()

    async def refresh(self, request_ids: Collection[int]) -> None:
        present = list(
            await self._session.scalars(
                select(CustomerRequest.id).where(CustomerRequest.id.in_(sorted(set(request_ids))))
            )
        )
        for request_id in present:
            await recenter_request(self._session, request_id)
        await rewrite_evidence(self._session, present)
        await self._touch(present)
        changes = await rewrite_members(self._session, self._themes)
        for theme_id in changes.themes:
            await recenter_theme(self._session, theme_id, None)

    async def add_proposal(self, new: NewProposal) -> ProposalRow:
        # The thread's history row may be missing (its creation is best effort): NULL then, never a failure.
        thread = (
            None
            if new.thread_id is None
            else select(ChatThread.id).where(ChatThread.id == new.thread_id).scalar_subquery()
        )
        proposal_id = await self._session.scalar(
            insert(ChangeProposal)
            .values(
                thread_id=thread,
                operation=new.operation,
                targets=new.targets,
                payload=new.payload,
                expected=new.expected,
                diff=new.diff,
            )
            .returning(ChangeProposal.id)
        )
        assert proposal_id is not None
        found = await self.proposal(proposal_id)
        assert found is not None
        return found

    async def proposal(self, proposal_id: int, *, lock: bool = False) -> ProposalRow | None:
        row = await self._session.get(
            ChangeProposal, proposal_id, with_for_update=lock, populate_existing=True
        )
        return None if row is None else _proposal(row)

    async def proposals_in(self, thread_id: str, limit: int) -> list[ProposalRow]:
        query = (
            select(ChangeProposal)
            .where(ChangeProposal.thread_id == thread_id)
            .order_by(ChangeProposal.id.desc())
            .limit(limit)
        )
        return [_proposal(row) for row in await self._session.scalars(query)]

    async def close_proposal(self, proposal_id: int, status: ProposalStatus) -> ProposalRow:
        await self._session.execute(
            update(ChangeProposal)
            .where(ChangeProposal.id == proposal_id)
            .values(status=status, decided_at=func.now())
        )
        found = await self.proposal(proposal_id)
        assert found is not None
        return found

    async def add_entry(self, new: NewEntry) -> EntryRow:
        try:
            entry_id = await self._session.scalar(
                insert(ChangeLog).values(**new.model_dump()).returning(ChangeLog.id)
            )
        except IntegrityError as e:  # the transaction is lost: the caller's block rolls it back
            raise AlreadyLogged(str(e.orig)) from e
        assert entry_id is not None
        found = await self.entry(entry_id)
        assert found is not None
        return found

    async def entry(self, entry_id: int, *, lock: bool = False) -> EntryRow | None:
        row = await self._session.get(ChangeLog, entry_id, with_for_update=lock, populate_existing=True)
        return None if row is None else _entry(row)

    async def entry_of(self, proposal_id: int) -> EntryRow | None:
        row = await self._session.scalar(select(ChangeLog).where(ChangeLog.proposal_id == proposal_id))
        return None if row is None else _entry(row)

    async def entries_of(self, target: Target) -> list[EntryRow]:
        query = (
            select(ChangeLog).where(ChangeLog.targets.contains([target.key])).order_by(ChangeLog.id.desc())
        )
        return [_entry(row) for row in await self._session.scalars(query)]

    async def entries_in(self, thread_id: str) -> list[EntryRow]:
        query = select(ChangeLog).where(ChangeLog.thread_id == thread_id).order_by(ChangeLog.id.desc())
        return [_entry(row) for row in await self._session.scalars(query)]

    async def undoers(self, entry_ids: Collection[int]) -> dict[int, int]:
        if not entry_ids:
            return {}
        query = select(ChangeLog.undoes_id, ChangeLog.id).where(ChangeLog.undoes_id.in_(list(entry_ids)))
        return {undone: by for undone, by in (await self._session.execute(query)).tuples() if undone}

    async def record(self, event: NewEvent) -> None:
        await stage(self._session, event)


class SqlChangeStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[ChangeTx]:
        async with self._sessions() as session, session.begin():
            yield SqlChangeTx(session)

    def transaction(self) -> AbstractAsyncContextManager[ChangeTx]:
        return self._transaction()
