"""The PO's changes in memory (offline): a `ChangeStore` whose transaction commits on success and rolls
everything back when the block raises, with `change_log`'s unique keys (`proposal_id`, `undoes_id`)."""

import copy
from collections.abc import AsyncIterator, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from app.changes.store import AlreadyLogged, ChangeTx, EntryRow, NewEntry, NewProposal, ProposalRow
from app.domain.activity import NewEvent
from app.domain.changes import Naming, Target
from app.domain.vocabulary import ProposalStatus

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)


@dataclass
class Tables:
    namings: dict[Target, Naming] = field(default_factory=dict)
    proposals: dict[int, ProposalRow] = field(default_factory=dict)
    entries: dict[int, EntryRow] = field(default_factory=dict)
    threads: set[str] = field(default_factory=set)  # `chat_thread` rows
    events: list[NewEvent] = field(default_factory=list)  # `activity_event` rows (ADR-064)
    ticks: int = 0

    def now(self) -> datetime:
        self.ticks += 1
        return START + timedelta(minutes=self.ticks)


class MemoryTx:
    def __init__(self, tables: Tables) -> None:
        self.t = tables

    async def naming(self, target: Target, *, lock: bool = False) -> Naming | None:
        return self.t.namings.get(target)

    async def set_own(self, target: Target, own: str | None) -> None:
        if target in self.t.namings:
            self.t.namings[target] = Naming(self.t.namings[target].generated, own)

    async def add_proposal(self, new: NewProposal) -> ProposalRow:
        row = ProposalRow(
            id=len(self.t.proposals) + 1,
            status="waiting",
            created_at=self.t.now(),
            decided_at=None,
            **{**new.model_dump(), "thread_id": new.thread_id if new.thread_id in self.t.threads else None},
        )
        self.t.proposals[row.id] = row
        return row

    async def proposal(self, proposal_id: int, *, lock: bool = False) -> ProposalRow | None:
        return self.t.proposals.get(proposal_id)

    async def proposals_in(self, thread_id: str, limit: int) -> list[ProposalRow]:
        rows = [p for p in self.t.proposals.values() if p.thread_id == thread_id]
        return sorted(rows, key=lambda p: -p.id)[:limit]

    async def close_proposal(self, proposal_id: int, status: ProposalStatus) -> ProposalRow:
        row = self.t.proposals[proposal_id].model_copy(update={"status": status, "decided_at": self.t.now()})
        self.t.proposals[proposal_id] = row
        return row

    async def add_entry(self, new: NewEntry) -> EntryRow:
        for e in self.t.entries.values():
            if new.proposal_id is not None and e.proposal_id == new.proposal_id:
                raise AlreadyLogged("uq_change_log_proposal_id")
            if new.undoes_id is not None and e.undoes_id == new.undoes_id:
                raise AlreadyLogged("uq_change_log_undoes_id")
        row = EntryRow(id=len(self.t.entries) + 1, at=self.t.now(), **new.model_dump())
        self.t.entries[row.id] = row
        return row

    async def entry(self, entry_id: int, *, lock: bool = False) -> EntryRow | None:
        return self.t.entries.get(entry_id)

    async def entry_of(self, proposal_id: int) -> EntryRow | None:
        return next((e for e in self.t.entries.values() if e.proposal_id == proposal_id), None)

    async def entries_of(self, target: Target) -> list[EntryRow]:
        return sorted((e for e in self.t.entries.values() if target.key in e.targets), key=lambda e: -e.id)

    async def undoers(self, entry_ids: Collection[int]) -> dict[int, int]:
        return {e.undoes_id: e.id for e in self.t.entries.values() if e.undoes_id in entry_ids}

    async def record(self, event: NewEvent) -> None:
        self.t.events.append(event)


class MemoryChangeStore:
    def __init__(self, namings: dict[Target, Naming] | None = None, threads: Collection[str] = ()) -> None:
        self.tables = Tables(namings=dict(namings or {}), threads=set(threads))
        self.transactions = 0

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[ChangeTx]:
        self.transactions += 1
        saved = copy.deepcopy(self.tables)
        try:
            yield MemoryTx(self.tables)
        except BaseException:
            self.tables.__dict__.update(saved.__dict__)
            raise

    def transaction(self) -> AbstractAsyncContextManager[ChangeTx]:
        return self._transaction()

    # What the tests read back.
    def naming(self, target: Target) -> Naming:
        return self.tables.namings[target]

    @property
    def entries(self) -> list[EntryRow]:
        return list(self.tables.entries.values())

    @property
    def events(self) -> list[NewEvent]:
        return list(self.tables.events)
