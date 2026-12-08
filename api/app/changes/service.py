"""The PO's changes (ADR-063, ADR-065): preview, apply on screen, propose, decide, undo, history, fate.

Five operations, one module each (`app/changes/ops/`), one set of shared rules (`domain/changes.py`), one log.
Two ways in, the same rules:
- on a page: the PO previews an operation (`preview`: the diff and, if it cannot apply, why; nothing is
  written), confirms, and `apply_now` applies it at once, actor `po`, via `screen`;
- in the chat: René's tool writes a proposal and nothing else (`propose`, `propose_rename`); the `changes`
  graph waits at its `interrupt()`; the PO's decision (`POST /proposals/{id}/decision`, or a typed « oui »)
  resumes it and `decide` applies it, actor `rene`, via `chat`. The model never applies anything.

Each method is one transaction (`ChangeStore.transaction`):
- the rows an operation reads are loaded under a row lock, with each need's request and each request's theme
  (`_load`), so two changes to one row run one after the other;
- the writes run in order, then what is derived from the needs follows (`ChangeTx.refresh`, G2);
- `decide` is idempotent: a decided proposal returns its outcome and writes nothing (the proposal row is
  locked, and `change_log.proposal_id` is unique). Rows that changed since the proposal make it `stale`;
- `undo` applies an entry's inverse with no model call, once, while its rows are as it left them; it writes an
  entry of its own (`undoes_id`). Refused otherwise, with the reason (`UndoRefused`);
- each entry records its activity event (`change.applied`, `change.undone`) in the same transaction (ADR-064).

`fate` tells what became of a request that no longer exists: merged into another (the latest merge not undone,
followed to the request that exists now) or set aside (« Pas une demande »). Redirects are read from the log;
no row keeps a « merged into » column (ADR-065).

The views (`ProposalView`, `ChangeView`, `Preview`, `Fate`) are what the API returns and the chat's card
reads.
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.changes.ops import operation
from app.changes.ops.base import OperationArgs
from app.changes.ops.rename import RenameArgs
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
    ChangeDetail,
    DeleteRequest,
    InsertRequest,
    Inverse,
    Keep,
    Naming,
    OperationRefused,
    Refusal,
    SetNeeds,
    SetOwn,
    SetPriority,
    SetTheme,
    Target,
    TargetType,
    UndoRefusal,
    World,
    Write,
    clean_title,
    parse_ref,
    undo_refusal,
)
from app.domain.changes import TargetNotFound as TargetNotFound  # René's tool reads it from here
from app.domain.vocabulary import ActivityType, ChangeActor, ChangeOperation, ChangeVia, ProposalStatus

PROPOSALS_SCANNED = 20  # a thread's recent proposals, looked at for one already waiting with the same content
FATE_HOPS = 10  # merges followed at most, from a request to the one that holds its needs now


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
    """Appliquer (as proposed), Modifier (a rename, with her own title), Ignorer."""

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
    """A proposal as the chat's card shows it: the diff, its status and, once applied, what was applied."""

    id: int
    status: ProposalStatus
    operation: ChangeOperation
    target: TargetRef
    before: str  # a rename: the title shown when René proposed
    after: str  # a rename: the title René proposed
    generated: str  # a rename: the generated title, under the PO's own if she set one
    applied: str | None = None  # a rename: the title applied (the PO's edit, or René's); None: not applied
    detail: ChangeDetail  # the operation's diff, as a history line shows it
    # What the proposer computed beside the diff, by code, when proposing (a reprioritize: the plan's moves
    # and cut lines and René's note, `prioritization.views.PriorityProposalView`); None for the other ones.
    annex: dict[str, Any] | None = None
    entry_id: int | None = None  # its change-log entry, once applied
    thread_id: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class UndoState(BaseModel):
    possible: bool
    refused: UndoRefusal | None = None  # why not, when not


class ChangeView(BaseModel):
    """A change-log entry as a page's « Historique » lists it: who, through what, when, what changed."""

    id: int
    at: datetime
    actor: ChangeActor
    via: ChangeVia
    operation: ChangeOperation
    target: TargetRef
    before: str  # a rename: the title shown before (the others: `detail.before`)
    after: str  # a rename: the title shown after
    detail: ChangeDetail
    proposal_id: int | None = None
    thread_id: str | None = None
    undoes_id: int | None = None  # this entry undid that one
    undone_by: int | None = None  # the entry that undid this one
    undo: UndoState


class Preview(BaseModel):
    """What an operation would do, computed by code; nothing is written. `refused`: why it cannot apply."""

    operation: ChangeOperation
    detail: ChangeDetail | None = None
    refused: Refusal | None = None
    reason: str | None = None  # the refusal in plain words (English, for the logs and the console)


class Fate(BaseModel):
    """What became of a request that no longer exists."""

    target: TargetRef
    operation: Literal["merge", "delete"]
    entry_id: int  # the change that removed it (« Annuler » undoes it, while it can)
    into: TargetRef | None = None  # merged: the request that holds its needs now
    detail: ChangeDetail
    undo: UndoState


def _target(row_targets: list[str]) -> Target:
    return Target.parse(row_targets[0])


def proposal_view(row: ProposalRow, entry: EntryRow | None) -> ProposalView:
    target = _target(row.targets)
    if "detail" in row.diff:
        detail = ChangeDetail.model_validate(row.diff["detail"])
        before, after, generated = detail.before, detail.after, detail.before
    else:  # a rename: P3's diff by key
        diff = row.diff[target.key]
        before, after, generated = diff["before"], diff["after"], diff["generated"]
        detail = ChangeDetail(before=before, after=after)
    applied: str | None = None
    if entry is not None:
        applied = operation(row.operation).detail(entry.before, entry.after, undo=False).after
    return ProposalView(
        id=row.id,
        status=row.status,
        operation=row.operation,
        target=TargetRef.of(target),
        before=before,
        after=after,
        generated=generated,
        applied=applied,
        detail=detail,
        annex=row.diff.get("annex"),
        entry_id=None if entry is None else entry.id,
        thread_id=row.thread_id,
        created_at=row.created_at,
        decided_at=row.decided_at,
    )


def entry_detail(entry: EntryRow) -> ChangeDetail:
    return operation(entry.operation).detail(entry.before, entry.after, undo=entry.undoes_id is not None)


def change_view(entry: EntryRow, undone_by: int | None, refused: UndoRefusal | None) -> ChangeView:
    detail = entry_detail(entry)
    return ChangeView(
        id=entry.id,
        at=entry.at,
        actor=entry.actor,
        via=entry.via,
        operation=entry.operation,
        target=TargetRef.of(_target(entry.targets)),
        before=detail.before,
        after=detail.after,
        detail=detail,
        proposal_id=entry.proposal_id,
        thread_id=entry.thread_id,
        undoes_id=entry.undoes_id,
        undone_by=undone_by,
        undo=UndoState(possible=refused is None, refused=refused),
    )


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


# ── Reading and writing, inside one transaction ─────────────────────────────────────────────────────


async def _load(tx: ChangeTx, refs: Iterable[str], *, lock: bool) -> World:
    """The rows named, each need's request and each request's theme, in one lock order (needs, requests,
    themes, each by id), so two changes never wait on each other in a circle."""
    wanted: dict[str, set[int]] = {"need": set(), "request": set(), "theme": set()}
    for ref in refs:
        kind, ident = parse_ref(ref)
        wanted[kind].add(ident)
    needs = {i: n for i in sorted(wanted["need"]) if (n := await tx.need(i, lock=lock)) is not None}
    wanted["request"] |= {n.request_id for n in needs.values() if n.request_id is not None}
    requests = {i: r for i in sorted(wanted["request"]) if (r := await tx.request(i, lock=lock)) is not None}
    wanted["theme"] |= {r.row.theme_id for r in requests.values() if r.row.theme_id is not None}
    themes = {i: t for i in sorted(wanted["theme"]) if (t := await tx.theme(i, lock=lock)) is not None}
    return World(requests=requests, themes=themes, needs=needs)


async def _execute(tx: ChangeTx, writes: Iterable[Write], refresh: Iterable[int]) -> None:
    for write in writes:
        match write:
            case SetOwn(target, own):
                await tx.set_own(target, own)
            case Keep(target):
                await tx.keep(target)
            case SetTheme(request_id, theme_id):
                await tx.set_theme(request_id, theme_id)
            case SetNeeds(need_ids, request_id, excluded):
                await tx.set_needs(need_ids, request_id, excluded)
            case DeleteRequest(request_id):
                await tx.delete_request(request_id)
            case InsertRequest(row):
                await tx.insert_request(row)
            case SetPriority(request_id, override):
                await tx.set_priority(request_id, override)
    await tx.refresh(sorted(set(refresh)))


async def _log(tx: ChangeTx, new: NewEntry) -> EntryRow:
    """The entry, and its activity event in the same transaction."""
    entry = await tx.add_entry(new)
    await tx.record(change_event(entry))
    return entry


# ── The service ─────────────────────────────────────────────────────────────────────────────────────


class Changes:
    def __init__(self, store: ChangeStore) -> None:
        self._store = store

    # On a page ─────────────────────────────────────────────────────────────────────────────────────

    async def preview(self, args: OperationArgs) -> Preview:
        """What the operation would do now, or why it cannot; nothing is written. Raises `TargetNotFound`,
        `TitleRefused`."""
        op = operation(args.operation)
        async with self._store.transaction() as tx:
            world = await _load(tx, op.reads(args), lock=False)
        try:
            change = op.change(args, world)
        except OperationRefused as e:
            return Preview(operation=op.name, refused=e.reason, reason=str(e))
        return Preview(operation=op.name, detail=op.detail(change.before, change.after, undo=False))

    async def apply_now(self, args: OperationArgs) -> ChangeView:
        """The PO applies an operation on a page: at once, logged (actor `po`, via `screen`), undoable.
        Raises `TargetNotFound`, `OperationRefused`, `TitleRefused`."""
        op = operation(args.operation)
        async with self._store.transaction() as tx:
            world = await _load(tx, op.reads(args), lock=True)
            change = op.change(args, world)
            await _execute(tx, change.writes, change.refresh)
            entry = await _log(
                tx,
                NewEntry(
                    actor="po",
                    via="screen",
                    operation=op.name,
                    targets=change.targets,
                    before=change.before,
                    after=change.after,
                    inverse=change.inverse,
                ),
            )
            return change_view(entry, None, None)

    async def rename_now(self, target: Target, title: str) -> ChangeView:
        """The PO renames on the target's page."""
        return await self.apply_now(RenameArgs(target=target.key, title=title))

    # In the chat ───────────────────────────────────────────────────────────────────────────────────

    async def propose(
        self, args: OperationArgs, *, thread_id: str | None, annex: Mapping[str, Any] | None = None
    ) -> ProposalView:
        """René's proposal: written `waiting`, nothing else. The same proposal still waiting in this thread
        (same targets, same arguments, the rows unchanged) is returned rather than written twice. `annex`:
        what the caller computed beside the diff, kept with it (a reprioritize's moves). Raises
        `TargetNotFound`, `OperationRefused`, `TitleRefused`."""
        op = operation(args.operation)
        async with self._store.transaction() as tx:
            world = await _load(tx, op.reads(args), lock=False)
            draft = op.proposal(args, world)
            if annex is not None:
                draft = replace(draft, diff={**draft.diff, "annex": dict(annex)})
            for row in await tx.proposals_in(thread_id, PROPOSALS_SCANNED) if thread_id else []:
                if row.status == "waiting" and (row.operation, row.targets, row.payload, row.expected) == (
                    op.name,
                    draft.targets,
                    draft.payload,
                    draft.expected,
                ):
                    return proposal_view(row, None)
            row = await tx.add_proposal(
                NewProposal(
                    thread_id=thread_id,
                    operation=op.name,
                    targets=draft.targets,
                    payload=draft.payload,
                    expected=draft.expected,
                    diff=draft.diff,
                )
            )
            return proposal_view(row, None)

    async def propose_rename(self, target: Target, title: str, *, thread_id: str | None) -> ProposalView:
        """René's `propose_rename` tool."""
        return await self.propose(RenameArgs(target=target.key, title=title), thread_id=thread_id)

    async def check_decision(self, proposal_id: int, decision: Decision) -> None:
        """What the API refuses before resuming the graph (404, 422): no such proposal, an edit of an
        operation with no title, an edited title that is empty, too long, or the one shown on the card. A
        decided proposal passes: `decide` answers it."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
        if row is None:
            raise ProposalNotFound(f"proposal {proposal_id} does not exist")
        if decision.title is not None and row.status == "waiting":
            op = operation(row.operation)
            op.edited(op.args_of(row.payload, row.targets), decision.title)  # EditRefused: not a rename
            target = _target(row.targets)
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
                op = operation(row.operation)
                args = op.args_of(row.payload, row.targets)
                if decision.title is not None:  # the PO's edit, checked against the card she saw
                    target = _target(row.targets)
                    title = clean_title(decision.title, target, Naming.of(row.expected[target.key]))
                    args = op.edited(args, title)
                world = await _load(tx, op.reads(args), lock=True)
                if not op.is_current(row.expected, world):
                    return proposal_view(await tx.close_proposal(row.id, "stale"), None)
                try:
                    change = op.change(args, world)
                except (OperationRefused, TargetNotFound):  # a rule that held when proposed no longer does
                    return proposal_view(await tx.close_proposal(row.id, "stale"), None)
                await _execute(tx, change.writes, change.refresh)
                entry = await _log(
                    tx,
                    NewEntry(
                        actor=actor,
                        via=via,
                        operation=op.name,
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

    # Undo, history, fate ───────────────────────────────────────────────────────────────────────────

    async def undo(self, entry_id: int, *, via: ChangeVia = "screen") -> ChangeView:
        """The PO's « Annuler »: the entry's inverse, applied by code, once, while its rows are as it left
        them. Raises `UndoRefused` with the reason otherwise."""
        try:
            async with self._store.transaction() as tx:
                entry = await tx.entry(entry_id, lock=True)
                if entry is None:
                    raise EntryNotFound(f"change {entry_id} does not exist")
                undone = entry.id in await tx.undoers([entry.id])
                inverse = None if entry.inverse is None else Inverse.of(entry.inverse)
                world = await _load(tx, inverse.refs if inverse else [], lock=True)
                if (refused := undo_refusal(inverse, undone, world)) is not None:
                    raise UndoRefused(refused)
                assert inverse is not None
                before, after = operation(entry.operation).undo_log(entry.before, entry.after, world)
                await _execute(tx, inverse.writes, inverse.refresh)
                undo = await _log(
                    tx,
                    NewEntry(
                        actor="po",
                        via=via,
                        operation=entry.operation,
                        targets=entry.targets,
                        before=before,
                        after=after,
                        inverse=None,
                        undoes_id=entry.id,
                    ),
                )
                return change_view(undo, None, "not_undoable")
        except AlreadyLogged as e:  # undone by another process meanwhile
            raise UndoRefused("already_undone") from e

    async def _refusals(self, tx: ChangeTx, entries: list[EntryRow]) -> dict[int, UndoRefusal | None]:
        undone = await tx.undoers([e.id for e in entries])
        inverses = {e.id: None if e.inverse is None else Inverse.of(e.inverse) for e in entries}
        refs = {ref for inverse in inverses.values() if inverse is not None for ref in inverse.refs}
        world = await _load(tx, refs, lock=False)
        return {e.id: undo_refusal(inverses[e.id], e.id in undone, world) for e in entries}

    async def history(self, target: Target) -> list[ChangeView]:
        """Every change of the target, newest first, each saying whether « Annuler » applies now."""
        async with self._store.transaction() as tx:
            entries = await tx.entries_of(target)
            undone = await tx.undoers([e.id for e in entries])
            refused = await self._refusals(tx, entries)
            return [change_view(e, undone.get(e.id), refused[e.id]) for e in entries]

    async def fate(self, target: Target) -> Fate | None:
        """What became of a request that no longer exists: the latest merge or delete of it not undone, a
        merge followed to the request that holds its needs now. None: it exists, or nothing in the log
        says."""
        if target.type != "request":
            return None
        async with self._store.transaction() as tx:
            if await tx.request(target.id) is not None:
                return None
            found = await self._removal(tx, target)
            if found is None:
                return None
            entry, into = found
            for _ in range(FATE_HOPS):  # merged into a request merged since: follow it
                if into is None or await tx.request(into.id) is not None:
                    break
                onward = await self._removal(tx, into)
                if onward is None or onward[1] is None:  # set aside since, or nothing says: it ends there
                    break
                into = onward[1]
            refused = (await self._refusals(tx, [entry]))[entry.id]
            return Fate(
                target=TargetRef.of(target),
                operation="merge" if entry.operation == "merge" else "delete",
                entry_id=entry.id,
                into=None if into is None else TargetRef.of(into),
                detail=entry_detail(entry),
                undo=UndoState(possible=refused is None, refused=refused),
            )

    @staticmethod
    async def _removal(tx: ChangeTx, target: Target) -> tuple[EntryRow, Target | None] | None:
        """The latest entry not undone that removed this request, and the request a merge put its needs in."""
        entries = [
            e
            for e in await tx.entries_of(target)
            if e.undoes_id is None
            and e.operation in ("merge", "delete")
            and e.after.get(target.key, 0) is None
        ]
        undone = await tx.undoers([e.id for e in entries])
        for entry in entries:  # newest first
            if entry.id in undone:
                continue
            into = next((Target.parse(k) for k in entry.targets if k != target.key), None)
            return entry, into if entry.operation == "merge" else None
        return None
