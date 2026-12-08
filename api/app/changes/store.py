"""What the PO's changes read and write in Postgres (ADR-063), behind a Protocol the tests fake in memory.

Everything happens inside one `transaction()`: the service reads a target and the proposal or entry it acts on
with a row lock (`lock=True`, `SELECT … FOR UPDATE`), so two decisions on one proposal, or two undos of one
entry, run one after the other and the second sees the first's outcome. The unique keys of `change_log`
(`proposal_id`, `undoes_id`) are the last guard: a violation is `AlreadyLogged`, and the service reads what
won.

A target is a request or a theme; its naming is the generated text and the PO's own (`domain.changes.Naming`).
`set_own` writes the PO's own and nothing else: this is the one place in the code that writes `po_title` and
`po_label` (`tests/test_changes_guard.py` holds every other module to it).

`record` writes an activity event in the same transaction (ADR-064): the service records `change.applied` or
`change.undone` beside each entry, so the feed and the log never disagree.
"""

from collections.abc import AsyncIterator, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from app.activity.log import stage
from app.db.models import ChangeLog, ChangeProposal, ChatThread, CustomerRequest, Theme
from app.domain.activity import NewEvent
from app.domain.changes import Naming, Target, TargetType
from app.domain.vocabulary import ChangeActor, ChangeOperation, ChangeVia, ProposalStatus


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

    async def naming(self, target: Target, *, lock: bool = False) -> Naming | None:
        """The target's two texts; None when it does not exist (deleted by a reset)."""
        ...

    async def set_own(self, target: Target, own: str | None) -> None: ...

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
class _Naming:
    """A target type's row and its two texts."""

    table: type[CustomerRequest] | type[Theme]
    id: InstrumentedAttribute[int]
    generated: InstrumentedAttribute[str]
    own: InstrumentedAttribute[str | None]


NAMING_COLUMNS: dict[TargetType, _Naming] = {
    "request": _Naming(CustomerRequest, CustomerRequest.id, CustomerRequest.title, CustomerRequest.po_title),
    "theme": _Naming(Theme, Theme.id, Theme.label, Theme.po_label),
}


class SqlChangeTx:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def naming(self, target: Target, *, lock: bool = False) -> Naming | None:
        columns = NAMING_COLUMNS[target.type]
        query = select(columns.generated, columns.own).where(columns.id == target.id)
        row = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        return None if row is None else Naming(generated=row[0], own=row[1])

    async def set_own(self, target: Target, own: str | None) -> None:
        columns = NAMING_COLUMNS[target.type]
        await self._session.execute(
            update(columns.table).where(columns.id == target.id).values({columns.own.key: own})
        )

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
