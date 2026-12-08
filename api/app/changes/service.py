"""The PO's changes (René v2 P3, ADR-063): propose, decide, rename on screen, undo, history.

Two ways to rename a request or a theme, one set of rules (`domain/changes.py`) and one log:
- on its page: `rename_now`, actor `po`, via `screen`, applied at once;
- in the chat: René's `propose_rename` tool writes a proposal and nothing else; the `changes` graph waits at
  its `interrupt()`; the PO's decision (`POST /proposals/{id}/decision`, or a typed « oui ») resumes it and
  `decide` applies it, actor `rene`, via `chat`. The model never applies anything.

Each method is one transaction (`ChangeStore.transaction`):
- `decide` is idempotent: a decided proposal returns its outcome and writes nothing (the proposal row is
  locked, and `change_log.proposal_id` is unique). A target that changed since the proposal makes it `stale`.
- `undo` applies an entry's inverse with no model call, once, while its targets are as it left them; it
  writes an entry of its own (`undoes_id`). Refused otherwise, with the reason (`UndoRefused`).
- Each entry records its activity event (`change.applied`, `change.undone`) in the same transaction
  (ADR-064): who did it is the person whose request applied it (`app/activity/scope.py`).

The views (`ProposalView`, `ChangeView`) are what the API returns and what the chat's card reads.
"""

from collections.abc import Collection
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.changes.store import (
    AlreadyLogged,
    ChangeStore,
    ChangeTx,
    EntryRow,
    NewEntry,
    NewProposal,
    ProposalRow,
)
from app.domain.activity import NewEvent
from app.domain.changes import (
    Naming,
    Target,
    TargetType,
    UndoRefusal,
    clean_title,
    inverse_targets,
    is_current,
    rename_change,
    rename_proposal,
    undo_change,
    undo_refusal,
)
from app.domain.vocabulary import ActivityType, ChangeActor, ChangeOperation, ChangeVia, ProposalStatus

PROPOSALS_SCANNED = 20  # a thread's recent proposals, looked at for one already waiting with the same title


class TargetNotFound(LookupError):
    pass


class ProposalNotFound(LookupError):
    pass


class EntryNotFound(LookupError):
    pass


class UndoRefused(RuntimeError):
    def __init__(self, reason: UndoRefusal) -> None:
        super().__init__(f"this change cannot be undone: {reason}")
        self.reason = reason


# ── What the PO decides ─────────────────────────────────────────────────────────────────────────────


class Decision(BaseModel):
    """Appliquer (as proposed), Modifier (apply with her own title), Ignorer."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: Literal["apply", "edit", "reject"]
    title: str | None = None  # with `edit` only

    @model_validator(mode="after")
    def _title_with_edit(self) -> "Decision":
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        return self


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class TargetRef(BaseModel):
    key: str  # REQ-34
    type: TargetType
    id: int

    @classmethod
    def of(cls, target: Target) -> "TargetRef":
        return cls(key=target.key, type=target.type, id=target.id)


class ProposalView(BaseModel):
    """A proposal as the chat's card shows it: the diff, its status and, once applied, the title kept."""

    id: int
    status: ProposalStatus
    operation: ChangeOperation
    target: TargetRef
    before: str  # the title shown when René proposed
    after: str  # the title René proposed
    generated: str  # the generated title, under the PO's own if she set one
    applied: str | None = None  # the title applied (the PO's edit, or René's); None: not applied
    entry_id: int | None = None  # its change-log entry, once applied
    thread_id: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class UndoState(BaseModel):
    possible: bool
    refused: UndoRefusal | None = None  # why not, when not


class ChangeView(BaseModel):
    """A change-log entry as a page's « Historique » lists it: who, through what, when, before → after."""

    id: int
    at: datetime
    actor: ChangeActor
    via: ChangeVia
    operation: ChangeOperation
    target: TargetRef
    before: str  # the title shown before
    after: str  # the title shown after
    proposal_id: int | None = None
    thread_id: str | None = None
    undoes_id: int | None = None  # this entry undid that one
    undone_by: int | None = None  # the entry that undid this one
    undo: UndoState


def proposal_view(row: ProposalRow, entry: EntryRow | None) -> ProposalView:
    target = Target.parse(row.targets[0])
    diff = row.diff[target.key]
    return ProposalView(
        id=row.id,
        status=row.status,
        operation=row.operation,
        target=TargetRef.of(target),
        before=diff["before"],
        after=diff["after"],
        generated=diff["generated"],
        applied=None if entry is None else Naming.of(entry.after[target.key]).shown,
        entry_id=None if entry is None else entry.id,
        thread_id=row.thread_id,
        created_at=row.created_at,
        decided_at=row.decided_at,
    )


def change_view(entry: EntryRow, undone_by: int | None, refused: UndoRefusal | None) -> ChangeView:
    target = Target.parse(entry.targets[0])
    return ChangeView(
        id=entry.id,
        at=entry.at,
        actor=entry.actor,
        via=entry.via,
        operation=entry.operation,
        target=TargetRef.of(target),
        before=Naming.of(entry.before[target.key]).shown,
        after=Naming.of(entry.after[target.key]).shown,
        proposal_id=entry.proposal_id,
        thread_id=entry.thread_id,
        undoes_id=entry.undoes_id,
        undone_by=undone_by,
        undo=UndoState(possible=refused is None, refused=refused),
    )


async def _namings(tx: ChangeTx, targets: Collection[Target], *, lock: bool) -> dict[Target, Naming | None]:
    return {t: await tx.naming(t, lock=lock) for t in sorted(set(targets))}  # one lock order: no deadlock


async def _write(tx: ChangeTx, writes: dict[Target, str | None]) -> None:
    for target, own in writes.items():
        await tx.set_own(target, own)


def change_event(entry: EntryRow) -> NewEvent:
    """The activity event of a change-log entry (ADR-064): applied or undone, by whom (`rene` for a proposal
    the PO accepted), the keys it touched. The titles stay in the log: the feed points at the entry."""
    data: dict[str, object] = {"operation": entry.operation, "via": entry.via, "entry_id": entry.id}
    if entry.proposal_id is not None:
        data["proposal_id"] = entry.proposal_id
    if entry.undoes_id is not None:
        data["undoes_id"] = entry.undoes_id
    kind: ActivityType = "change.undone" if entry.undoes_id is not None else "change.applied"
    return NewEvent(kind, entry.actor, refs=tuple(entry.targets), data=data, thread_id=entry.thread_id)


async def _log(tx: ChangeTx, new: NewEntry) -> EntryRow:
    """The entry, and its activity event in the same transaction."""
    entry = await tx.add_entry(new)
    await tx.record(change_event(entry))
    return entry


# ── The service ─────────────────────────────────────────────────────────────────────────────────────


class Changes:
    def __init__(self, store: ChangeStore) -> None:
        self._store = store

    async def propose_rename(self, target: Target, title: str, *, thread_id: str | None) -> ProposalView:
        """René's proposal: written `waiting`, nothing else. The same proposal still waiting in this thread
        (same target, same title, the target unchanged) is returned rather than written twice."""
        async with self._store.transaction() as tx:
            now = await tx.naming(target)
            if now is None:
                raise TargetNotFound(f"{target.key} does not exist")
            title = clean_title(title, target, now)
            draft = rename_proposal(target, now, title)
            for row in await tx.proposals_in(thread_id, PROPOSALS_SCANNED) if thread_id else []:
                if row.status == "waiting" and (row.targets, row.payload, row.expected) == (
                    draft.targets,
                    draft.payload,
                    draft.expected,
                ):
                    return proposal_view(row, None)
            row = await tx.add_proposal(
                NewProposal(
                    thread_id=thread_id,
                    operation="rename",
                    targets=draft.targets,
                    payload=draft.payload,
                    expected=draft.expected,
                    diff=draft.diff,
                )
            )
            return proposal_view(row, None)

    async def check_decision(self, proposal_id: int, decision: Decision) -> None:
        """What the API refuses before resuming the graph (404, 422): no such proposal, an edited title that
        is empty, too long, or the one shown on the card. A decided proposal passes: `decide` answers it."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
        if row is None:
            raise ProposalNotFound(f"proposal {proposal_id} does not exist")
        if decision.title is not None and row.status == "waiting":
            target = Target.parse(row.targets[0])
            clean_title(decision.title, target, Naming.of(row.expected[target.key]))

    async def decide(
        self, proposal_id: int, decision: Decision, *, actor: ChangeActor = "rene", via: ChangeVia = "chat"
    ) -> ProposalView:
        """Applies or rejects a waiting proposal, in one transaction; a decided one is returned as it was."""
        try:
            async with self._store.transaction() as tx:
                row = await tx.proposal(proposal_id, lock=True)
                if row is None:
                    raise ProposalNotFound(f"proposal {proposal_id} does not exist")
                if row.status != "waiting":
                    return proposal_view(row, await tx.entry_of(row.id))
                if decision.action == "reject":
                    return proposal_view(await tx.close_proposal(row.id, "rejected"), None)
                target = Target.parse(row.targets[0])
                title = row.payload["title"]
                if decision.title is not None:  # the PO's edit, checked against the card she saw
                    title = clean_title(decision.title, target, Naming.of(row.expected[target.key]))
                now = await tx.naming(target, lock=True)
                if now is None or not is_current(row.expected, target, now):
                    return proposal_view(await tx.close_proposal(row.id, "stale"), None)
                change = rename_change(target, now, title)
                await _write(tx, change.writes)
                entry = await _log(
                    tx,
                    NewEntry(
                        actor=actor,
                        via=via,
                        operation="rename",
                        targets=change.targets,
                        before=change.before,
                        after=change.after,
                        inverse=change.inverse,
                        proposal_id=row.id,
                        thread_id=row.thread_id,
                    ),
                )
                return proposal_view(await tx.close_proposal(row.id, "applied"), entry)
        except AlreadyLogged:  # decided by another process meanwhile: what it did stands
            found = await self.proposal(proposal_id)
            assert found is not None
            return found

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
            return None if row is None else proposal_view(row, await tx.entry_of(row.id))

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        """The thread's latest proposals, newest first."""
        async with self._store.transaction() as tx:
            rows = await tx.proposals_in(thread_id, limit)
            return [proposal_view(row, await tx.entry_of(row.id)) for row in rows]

    async def rename_now(self, target: Target, title: str) -> ChangeView:
        """The PO renames on the target's page: applied at once, logged, undoable."""
        async with self._store.transaction() as tx:
            now = await tx.naming(target, lock=True)
            if now is None:
                raise TargetNotFound(f"{target.key} does not exist")
            change = rename_change(target, now, clean_title(title, target, now))
            await _write(tx, change.writes)
            entry = await _log(
                tx,
                NewEntry(
                    actor="po",
                    via="screen",
                    operation="rename",
                    targets=change.targets,
                    before=change.before,
                    after=change.after,
                    inverse=change.inverse,
                ),
            )
            return change_view(entry, None, None)

    async def undo(self, entry_id: int, *, via: ChangeVia = "screen") -> ChangeView:
        """The PO's « Annuler »: the entry's inverse, applied by code, once, while its targets are as it left
        them. Raises `UndoRefused` with the reason otherwise."""
        try:
            async with self._store.transaction() as tx:
                entry = await tx.entry(entry_id, lock=True)
                if entry is None:
                    raise EntryNotFound(f"change {entry_id} does not exist")
                undone = entry.id in await tx.undoers([entry.id])
                targets = inverse_targets(entry.inverse) if entry.inverse is not None else []
                now = await _namings(tx, targets, lock=True)
                if (refused := undo_refusal(entry.inverse, undone, now)) is not None:
                    raise UndoRefused(refused)
                assert entry.inverse is not None
                change = undo_change(entry.inverse, {t: n for t, n in now.items() if n is not None})
                await _write(tx, change.writes)
                undo = await _log(
                    tx,
                    NewEntry(
                        actor="po",
                        via=via,
                        operation=entry.operation,
                        targets=change.targets,
                        before=change.before,
                        after=change.after,
                        inverse=None,
                        undoes_id=entry.id,
                    ),
                )
                return change_view(undo, None, "not_undoable")
        except AlreadyLogged as e:  # undone by another process meanwhile
            raise UndoRefused("already_undone") from e

    async def history(self, target: Target) -> list[ChangeView]:
        """Every change of the target, newest first, each saying whether « Annuler » applies now."""
        async with self._store.transaction() as tx:
            entries = await tx.entries_of(target)
            undone = await tx.undoers([e.id for e in entries])
            named = [t for e in entries if e.inverse is not None for t in inverse_targets(e.inverse)]
            now = await _namings(tx, named, lock=False)
            return [
                change_view(e, undone.get(e.id), undo_refusal(e.inverse, e.id in undone, now))
                for e in entries
            ]
