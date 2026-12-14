"""The PO's changes (ADR-063, ADR-065): preview, apply on screen, propose, decide, undo, history, fate.

One module per operation (`app/changes/ops/`), one set of shared rules (`domain/changes.py`), one log: the
one action set René and the PO share (ADR-117). No operation assumes who calls it: a page, René's card (layer
3) and the guided analysis reach the same checks, refusals, log entry and undo. Two ways in, the same rules:
- on a page: the PO previews an operation (`preview`: the diff and, if it cannot apply, why; nothing is
  written), confirms, and `apply_now` applies it at once, actor `po`, via `screen`;
- in the chat: René's tool writes a proposal and nothing else (`propose`, `propose_rename`); the `changes`
  graph waits at its `interrupt()`; the PO's decision (`POST /proposals/{id}/decision`, or a typed « oui »)
  resumes it and `decide` applies it, actor `rene`, via `chat`. The model never applies anything;
- in the guided analysis (P7, `app/analysis/guided/`): each placement is a proposal too (`propose` for a
  need into a saved request, `propose_new_request` for a request René wrote), decided on the Flux panel:
  `decide` with actor `rene`, via `screen`.

Each method is one transaction (`ChangeStore.transaction`):
- a row the operation creates gets its id reserved first when the body leaves it out (`_reserve`, the
  operation's `reserves`): `create`'s request, `create_theme`'s theme, `add_need`'s and `split_need`'s need;
- the rows an operation reads are loaded under a row lock, with each need's request and each request's theme
  (`_load`), so two changes to one row run one after the other;
- the writes run in order; a need they left without a vector is embedded again, in process (`vectors.py`,
  rule 12); then what is derived from the needs follows (`ChangeTx.refresh`, G2): on apply and undo alike;
- `decide` is idempotent: a decided proposal returns its outcome and writes nothing (the proposal row is
  locked, and `change_log.proposal_id` is unique). Rows that changed since the proposal make it `stale`;
- `undo` applies an entry's inverse with no model call, once, while its rows are as it left them; it writes an
  entry of its own (`undoes_id`). Refused otherwise, with the reason (`UndoRefused`);
- each entry records its activity event (`change.applied`, `change.undone`) in the same transaction (ADR-064),
  and so does each proposal that closes (`proposal.decided`: applied, ignored, stale or done, who decided and
  from where; rev 2 layer 2, ADR-117 (4)). An event names the conversation the PO acted in (the task's, a
  card's); a page names none, so every conversation of the PO's hears it;
- **René follows the PO** (ADR-117 (5)): when a page applies the very change a waiting card proposes (the
  same operation on the same rows, `same_change`), the card closes `done`, « déjà fait par vous », never
  « périmée », in the page's transaction; a done card can no longer be applied (`ProposalClosed`);
- `withdraw_thread` takes back what a workbench thread wrote (ADR-100): its changes undone, its waiting
  proposals closed, the keep marks it alone set lifted: the next scenario reads the data the first one read.

`fate` tells what became of a request that no longer exists: merged into another (the latest merge not undone,
followed to the request that exists now) or set aside (« Pas une demande »). Redirects are read from the log;
no row keeps a « merged into » column (ADR-065).

The views (`ProposalView`, `ChangeView`, `Preview`, `Fate`) are what the API returns and the chat's card
reads.
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal, assert_never

from pydantic import BaseModel, ConfigDict, model_validator

from app.changes.ops import on_page, operation
from app.changes.ops.base import Operation, OperationArgs
from app.changes.ops.create import CreateArgs
from app.changes.ops.release import ReleaseArgs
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
from app.changes.vectors import EmbedderOf, embed_stale
from app.domain.activity import NewEvent
from app.domain.changes import (
    ChangeDetail,
    DeleteNeed,
    DeleteRequest,
    DeleteTheme,
    FreezeReading,
    InsertNeed,
    InsertRequest,
    InsertTheme,
    Inverse,
    Keep,
    LinkStories,
    OperationRefused,
    RefKind,
    Refusal,
    SetBugStatus,
    SetFeedbackOut,
    SetNeedKind,
    SetNeedQuotes,
    SetNeedResolution,
    SetNeeds,
    SetNeedStatement,
    SetOwn,
    SetPriority,
    SetRequestKind,
    SetSeverity,
    SetTheme,
    Target,
    TargetKeyError,
    UndoRefusal,
    World,
    Write,
    clean_title,
    parse_ref,
    undo_refusal,
)
from app.domain.changes import TargetNotFound as TargetNotFound  # René's tool reads it from here
from app.domain.vocabulary import (
    ActivityActor,
    ActivityType,
    ChangeActor,
    ChangeOperation,
    ChangeVia,
    NeedAside,
    NeedKind,
    ProposalStatus,
)
from app.prioritization.overrides.model import Override

THREAD_PROPOSALS = 500  # a bench thread's proposals, far more than a scenario writes
PROPOSALS_SCANNED = 20  # a thread's recent proposals, looked at for one already waiting with the same content
FATE_HOPS = 10  # merges followed at most, from a request to the one that holds its needs now
# The cards that place a need or set it aside (rev 2 layer 4a, the owner's decision 2): one waits per need in
# a conversation, the newest replacing the one before (« remplacée »).
NEED_CARDS: frozenset[ChangeOperation] = frozenset({"place", "create", "release"})


class ProposalNotFound(LookupError):
    pass


class ProposalClosed(RuntimeError):
    """The card's change was made on a page meanwhile (`done`): it can no longer be decided."""

    def __init__(self, view: "ProposalView") -> None:
        super().__init__(f"proposal {view.id} was done by the PO on a page")
        self.view = view


class EntryNotFound(LookupError):
    pass


class UndoRefused(RuntimeError):
    def __init__(self, reason: UndoRefusal) -> None:
        super().__init__(f"this change cannot be undone: {reason}")
        self.reason = reason


# ── What the PO decides ─────────────────────────────────────────────────────────────────────────────


class NewRequest(BaseModel):
    """A request René wrote, to propose (`propose_new_request`): `ops/create.CreateArgs` but its id."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: NeedKind
    title: str
    description: str
    needs: tuple[int, ...]
    run: int | None = None
    theme: int | None = None  # the theme the PO chose for it (the two-step analysis, ADR-127); None: none


class Decision(BaseModel):
    """Appliquer (as proposed), Modifier (a rename, with her own title), Ignorer. `choice`: what becomes of a
    need the change sets aside, « Plus tard » (`later`) or « Sans suite » (`excluded`), the PO's at the click
    and never the model's (the owner's decision 4, ADR-113): with `apply` only, validated by the operation
    (a need taken out of its request, `release`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    action: Literal["apply", "edit", "reject"]
    title: str | None = None  # with `edit` only
    choice: NeedAside | None = None  # with `apply` only

    @model_validator(mode="after")
    def _words_with_their_action(self) -> "Decision":
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        if self.choice is not None and self.action != "apply":
            raise ValueError("a choice comes with `apply` only")
        return self


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


# What a change names first: a request, a theme, a need (`BES-5`, its operations) or a feedback (`FB-382`,
# `exclude` / `include`).
RefType = Literal["request", "theme", "need", "feedback"]


class TargetRef(BaseModel):
    key: str  # REQ-34, TH-12, BES-5, FB-382
    type: RefType
    id: int

    @classmethod
    def of(cls, target: Target) -> "TargetRef":
        return cls(key=target.key, type=target.type, id=target.id)

    @classmethod
    def parse(cls, key: str) -> "TargetRef":
        """A typed key a change names (`REQ-34`, `TH-12`, `BES-5`, `FB-382`); `TargetKeyError` otherwise."""
        kind, ident = parse_ref(key)
        if kind == "run" or key.startswith("need:"):
            raise TargetKeyError(f"not a key a change names: {key[:40]!r} (REQ-n, TH-n, BES-n or FB-n)")
        return cls(key=key, type=kind, id=ident)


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
    # « remplacée » (rev 2 layer 4a): the proposal that replaced it, in its conversation (`_replace`)
    replaced_by: int | None = None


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


class Withdrawn(BaseModel):
    """What `withdraw_thread` did, for the bench's log: entries undone (newest first), those it could not
    undo and why, proposals closed, targets whose keep mark it lifted."""

    undone: list[int]
    refused: dict[int, UndoRefusal]
    closed: list[int]
    released: list[str]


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


def proposal_view(row: ProposalRow, entry: EntryRow | None, replaced_by: int | None = None) -> ProposalView:
    target = TargetRef.parse(row.targets[0])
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
        target=target,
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
        replaced_by=replaced_by,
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
        target=TargetRef.parse(entry.targets[0]),
        before=detail.before,
        after=detail.after,
        detail=detail,
        proposal_id=entry.proposal_id,
        thread_id=entry.thread_id,
        undoes_id=entry.undoes_id,
        undone_by=undone_by,
        undo=UndoState(possible=refused is None, refused=refused),
    )


def change_event(entry: EntryRow, thread_id: str | None = None) -> NewEvent:
    """The activity event of a change-log entry (ADR-064): applied or undone, by whom (`rene` for a proposal
    the PO accepted), the keys it touched. The titles stay in the log: the feed points at the entry.
    `thread_id`: the conversation the PO acted in (None: the task's, if any), not the proposal's: a card René
    wrote in a conversation may be decided on the Flux panel, which that conversation has not seen."""
    data: dict[str, object] = {"operation": entry.operation, "via": entry.via, "entry_id": entry.id}
    if entry.proposal_id is not None:
        data["proposal_id"] = entry.proposal_id
    if entry.undoes_id is not None:
        data["undoes_id"] = entry.undoes_id
    if (told := told_detail(entry)) is not None:
        data["detail"] = told
    kind: ActivityType = "change.undone" if entry.undoes_id is not None else "change.applied"
    return NewEvent(kind, entry.actor, refs=tuple(entry.targets), data=data, thread_id=thread_id)


def told_detail(entry: EntryRow) -> dict[str, object] | None:
    """What the open chat's « after » line says of a change (rev 2 layer 4b, L7: « C'est fait : REQ-35 est
    fusionnée dans REQ-34, qui regroupe maintenant 4 besoins. »): the keys, counts, choice and priority codes
    of its detail, never a title, a need's words or the PO's note (rule 11: the feed carries ids and outcomes
    only). None when the entry cannot be read (an operation logged before its detail was kept)."""
    try:
        d = entry_detail(entry)
    except (KeyError, StopIteration, ValueError):
        return None
    told: dict[str, object] = {
        "subject": None if d.subject is None else d.subject.key,
        "source": None if d.source is None else d.source.key,
        "destination": None if d.destination is None else d.destination.key,
        "need_feedback": None if d.need is None else d.need.feedback_key,
        "needs": d.needs,
        "total": d.total,
        "requests": d.requests,
        "members": None if d.members is None else list(d.members),
        "choice": d.choice,
        "feedback": d.feedback,
        "priority_before": _priority(d.override_before),
        "priority_after": _priority(d.override_after),
    }
    kept = {k: v for k, v in told.items() if v is not None}
    return kept or None


def _priority(override: Override | None) -> dict[str, object] | None:
    """A priority as codes (MoSCoW, impact, effort, the sprint pin), without the PO's note."""
    return None if override is None else override.model_dump(mode="json", exclude={"note"}, exclude_none=True)


def decided_event(
    row: ProposalRow,
    *,
    actor: ActivityActor,
    via: ChangeVia,
    entry: EntryRow | None = None,
    thread_id: str | None = None,
) -> NewEvent:
    """`proposal.decided` (ADR-117 (4)): a card closed, its outcome, who decided (the PO; `pipeline` for the
    bench's tidy-up) and from where (`via`, and the conversation as `change_event`'s), the keys it named."""
    data: dict[str, object] = {"status": row.status, "operation": row.operation, "proposal_id": row.id}
    data["via"] = via
    if entry is not None:
        data["entry_id"] = entry.id
    return NewEvent("proposal.decided", actor, refs=tuple(row.targets), data=data, thread_id=thread_id)


# What a change's arguments say beside what it changes: the PO's or René's words, the run that read it. Two
# changes that differ only there are the same change (`same_change`).
WORDING = frozenset({"title", "own", "description", "run"})


def what_it_changes(op: Operation, args: OperationArgs) -> dict[str, Any]:
    """The arguments that say which rows change and how: neither the ids reserved for new rows, which differ
    between a card and a page, nor the wording."""
    return args.model_dump(mode="json", exclude=set(op.reserves) | WORDING)


def same_change(op: Operation, row: ProposalRow, args: OperationArgs) -> bool:
    """Whether a waiting card proposes the change a page just made: the same operation on the same rows (a
    rename of the same request, whatever its title; the same need into the same request)."""
    return row.operation == op.name and what_it_changes(op, op.args_of(row.payload, row.targets)) == (
        what_it_changes(op, args)
    )


# ── Reading and writing, inside one transaction ─────────────────────────────────────────────────────


async def _load(tx: ChangeTx, refs: Iterable[str], *, lock: bool) -> World:
    """The rows named, each need's request and each request's theme, in one lock order (feedback, needs,
    requests, themes, each by id), so two changes never wait on each other in a circle; each need's feedback,
    unlocked (the customer's words, which no change edits: what the need operations check a quote against);
    the latest run when named (`run:latest`). A proposal's facts leave the feedback out (`ops.base.facts_of`):
    one waiting before rev 2 stays current."""
    wanted: dict[RefKind, set[int]] = {k: set() for k in ("feedback", "need", "request", "theme", "run")}
    for ref in refs:
        kind, ident = parse_ref(ref)
        wanted[kind].add(ident)
    feedback = {
        i: f for i in sorted(wanted["feedback"]) if (f := await tx.feedback(i, lock=lock)) is not None
    }
    needs = {i: n for i in sorted(wanted["need"]) if (n := await tx.need(i, lock=lock)) is not None}
    for said in sorted({n.feedback_id for n in needs.values()} - set(feedback)):
        if (f := await tx.feedback(said, lock=False)) is not None:
            feedback[said] = f
    wanted["request"] |= {n.request_id for n in needs.values() if n.request_id is not None}
    requests = {i: r for i in sorted(wanted["request"]) if (r := await tx.request(i, lock=lock)) is not None}
    wanted["theme"] |= {r.row.theme_id for r in requests.values() if r.row.theme_id is not None}
    themes = {i: t for i in sorted(wanted["theme"]) if (t := await tx.theme(i, lock=lock)) is not None}
    run = await tx.latest_run() if wanted["run"] else None
    return World(requests=requests, themes=themes, needs=needs, feedback=feedback, run=run)


async def _execute(
    tx: ChangeTx, writes: Iterable[Write], refresh: Iterable[int], embedder: EmbedderOf | None = None
) -> None:
    """The writes in order; the needs they left without a vector embedded (`vectors.embed_stale`); then what
    is derived from the needs (`refresh`) reads the vectors as they are now."""
    for write in writes:
        await _write(tx, write)
    await embed_stale(tx, embedder)
    await tx.refresh(sorted(set(refresh)))


async def _write(tx: ChangeTx, write: Write) -> None:
    match write:
        case SetOwn(target, own):
            await tx.set_own(target, own)
        case Keep(target):
            await tx.keep(target)
        case SetTheme(request_id, theme_id):
            await tx.set_theme(request_id, theme_id)
        case SetNeeds(need_ids, request_id, excluded, later):
            await tx.set_needs(need_ids, request_id, excluded, later)
        case DeleteRequest(request_id):
            await tx.delete_request(request_id)
        case InsertRequest(row):
            await tx.insert_request(row)
        case SetPriority(request_id, override):
            await tx.set_priority(request_id, override)
        case SetFeedbackOut(feedback_id, out):
            await tx.set_feedback_out(feedback_id, out)
        case InsertTheme(theme_row):
            await tx.insert_theme(theme_row)
        case DeleteTheme(theme_id):
            await tx.delete_theme(theme_id)
        case InsertNeed(need_row):
            await tx.insert_need(need_row)
        case DeleteNeed(need_id):
            await tx.delete_need(need_id)
        case SetNeedStatement(need_id, po_statement):
            await tx.set_need_statement(need_id, po_statement)
        case SetNeedKind(need_ids, kind):
            await tx.set_need_kind(need_ids, kind)
        case SetNeedQuotes(need_id, quotes):
            await tx.set_need_quotes(need_id, quotes)
        case FreezeReading(feedback_id):
            await tx.freeze_reading(feedback_id)
        case SetRequestKind(request_id, kind):
            await tx.set_request_kind(request_id, kind)
        case SetBugStatus(request_id, status):
            await tx.set_bug_status(request_id, status)
        case SetSeverity(request_id, severity, note):
            await tx.set_severity(request_id, severity, note)
        case LinkStories(story_ids, request_id):
            await tx.link_stories(story_ids, request_id)
        case SetNeedResolution(need_id, resolution):
            await tx.set_need_resolution(need_id, resolution)
        case _:
            assert_never(write)


async def _reserve(tx: ChangeTx, op: Operation, args: OperationArgs) -> OperationArgs:
    """The body with an id reserved for each row the operation creates and the body left out."""
    missing = {name: table for name, table in op.reserves.items() if getattr(args, name) is None}
    if not missing:
        return args
    return args.model_copy(update={name: await tx.reserve_id(table) for name, table in missing.items()})


async def _propose(
    tx: ChangeTx, args: OperationArgs, thread_id: str | None, annex: Mapping[str, Any] | None
) -> ProposalView:
    """A proposal written `waiting`, or the same one still waiting in this thread (same targets, same
    arguments, the rows unchanged). A row the operation creates is named by an id reserved now."""
    op = operation(args.operation)
    args = await _reserve(tx, op, args)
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
    await _replace(tx, row)
    return proposal_view(row, None)


def card_needs(row: ProposalRow) -> tuple[int, ...]:
    """The needs a card places or sets aside (`NEED_CARDS`: `place` and `release` one, `create` its needs);
    none for another operation."""
    if row.operation not in NEED_CARDS:
        return ()
    if "needs" in row.payload:
        return tuple(int(i) for i in row.payload["needs"])
    return (int(row.payload["need"]),)


async def _replace(tx: ChangeTx, row: ProposalRow) -> None:
    """One card per need in a conversation (the owner's decision 2): a card the new one shares a need with,
    still waiting there, closes « remplacée » (`replaced`), never applied. The guided analysis's card the PO
    disagreed with gives way to René's own; the session goes on after the PO decides his (`replacement`)."""
    needs = set(card_needs(row))
    if row.thread_id is None or not needs:
        return
    for older in await tx.proposals_in(row.thread_id, PROPOSALS_SCANNED):
        if older.id == row.id or older.status != "waiting" or not needs & set(card_needs(older)):
            continue
        locked = await tx.proposal(older.id, lock=True)  # decided meanwhile: what was decided stands
        if locked is not None and locked.status == "waiting":
            await _close(tx, locked, "replaced", actor="rene", via="chat", thread_id=row.thread_id)


async def _replaced_by(tx: ChangeTx, row: ProposalRow) -> ProposalRow | None:
    """The card that replaced this « remplacée » one: the first proposal after it in its conversation that
    shares a need with it; None for another card."""
    if row.status != "replaced" or row.thread_id is None:
        return None
    needs = set(card_needs(row))
    after = [
        p
        for p in await tx.proposals_in(row.thread_id, PROPOSALS_SCANNED)
        if p.id > row.id and needs & set(card_needs(p))
    ]
    return min(after, key=lambda p: p.id) if after else None


async def _view(tx: ChangeTx, row: ProposalRow) -> ProposalView:
    """The card as it stands: what it applied, and, « remplacée », the card in its place."""
    by = await _replaced_by(tx, row)
    return proposal_view(row, await tx.entry_of(row.id), None if by is None else by.id)


async def _log(tx: ChangeTx, new: NewEntry, thread_id: str | None = None) -> EntryRow:
    """The entry, and its activity event in the same transaction."""
    entry = await tx.add_entry(new)
    await tx.record(change_event(entry, thread_id))
    return entry


async def _close(
    tx: ChangeTx,
    row: ProposalRow,
    status: ProposalStatus,
    *,
    actor: ActivityActor = "po",
    via: ChangeVia,
    entry: EntryRow | None = None,
    thread_id: str | None = None,
) -> ProposalRow:
    """The proposal closed, and its `proposal.decided` event in the same transaction."""
    closed = await tx.close_proposal(row.id, status)
    await tx.record(decided_event(closed, actor=actor, via=via, entry=entry, thread_id=thread_id))
    return closed


async def _follow(tx: ChangeTx, op: Operation, args: OperationArgs) -> list[int]:
    """Closes `done` each waiting card that proposed the change the page just made; their ids."""
    done: list[int] = []
    for found in await tx.waiting_proposals(op.name):
        if not same_change(op, found, args):
            continue
        row = await tx.proposal(found.id, lock=True)  # decided meanwhile: what was decided stands
        if row is not None and row.status == "waiting":
            await _close(tx, row, "done", via="screen")
            done.append(row.id)
    return done


async def _set_aside(
    tx: ChangeTx,
    need_id: int,
    choice: NeedAside,
    *,
    actor: ChangeActor,
    via: ChangeVia,
    thread_id: str | None,
) -> int:
    """One open need set aside as the PO chose, logged; 1 when it is set aside that way now (already, or
    written here), 0 when it is placed, or gone."""
    release = operation("release")
    args = ReleaseArgs(need=need_id, choice=choice)
    world = await _load(tx, release.reads(args), lock=True)
    need = world.needs.get(need_id)
    if need is None or need.request_id is not None:
        return 0
    if (need.later, need.excluded) == (choice == "later", choice == "excluded"):
        return 1
    change = release.change(args, world)
    await _execute(tx, change.writes, change.refresh)  # a release drops no vector
    entry = NewEntry(
        actor=actor,
        via=via,
        operation=release.name,
        targets=change.targets,
        before=change.before,
        after=change.after,
        inverse=change.inverse,
        thread_id=thread_id,
    )
    await _log(tx, entry, thread_id)
    return 1


async def _release(tx: ChangeTx, keys: Iterable[str]) -> list[str]:
    """Lifts the keep mark from each target no change still standing names: every entry of it is an undo or
    was undone. Keys that are not targets (a need's) are skipped."""
    released = []
    for key in sorted(keys):
        try:
            target = Target.parse(key)
        except TargetKeyError:
            continue
        entries = await tx.entries_of(target.key)
        undone = await tx.undoers([e.id for e in entries])
        if all(e.undoes_id is not None or e.id in undone for e in entries):
            await tx.unkeep(target)
            released.append(key)
    return released


# ── The service ─────────────────────────────────────────────────────────────────────────────────────


class Changes:
    """`embedder`: what embeds a need a change left without a vector (`vectors.py`, built when first needed);
    None: none is made, the vector waits for a safety net (the tests' default)."""

    def __init__(self, store: ChangeStore, embedder: EmbedderOf | None = None) -> None:
        self._store = store
        self._embedder = embedder

    # On a page ─────────────────────────────────────────────────────────────────────────────────────

    async def preview(self, args: OperationArgs) -> Preview:
        """What the operation would do now, or why it cannot; nothing is written. Raises `NotBuilt`,
        `TargetNotFound`, `TitleRefused`."""
        op = on_page(args.operation)
        async with self._store.transaction() as tx:
            args = await _reserve(tx, op, args)  # a gap in the ids if the PO goes no further
            world = await _load(tx, op.reads(args), lock=False)
        try:
            change = op.change(args, world)
        except OperationRefused as e:
            return Preview(operation=op.name, refused=e.reason, reason=str(e))
        return Preview(operation=op.name, detail=op.detail(change.before, change.after, undo=False))

    async def apply_now(
        self,
        args: OperationArgs,
        *,
        actor: ChangeActor = "po",
        via: ChangeVia = "screen",
        thread_id: str | None = None,
    ) -> ChangeView:
        """The PO applies an operation on a page: at once, logged (actor `po`, via `screen`), undoable. A
        waiting card that proposed this very change closes « déjà fait par vous » (`done`). The two-step
        analysis's cards apply theirs the same way (ADR-127): a need's one-click answer in the chat (`via`
        `chat`, its `thread_id`: the thread tells it, never « Pendant ce temps »), and the routes the PO
        validated (`actor` `rene` for René's route as he proposed it, `po` for theirs). Raises `NotBuilt`,
        `TargetNotFound`, `OperationRefused`, `TitleRefused`."""
        op = on_page(args.operation)
        async with self._store.transaction() as tx:
            args = await _reserve(tx, op, args)
            world = await _load(tx, op.reads(args), lock=True)
            change = op.change(args, world)
            await _execute(tx, change.writes, change.refresh, self._embedder)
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
                    thread_id=thread_id,
                ),
                thread_id,
            )
            await _follow(tx, op, args)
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
        async with self._store.transaction() as tx:
            return await _propose(tx, args, thread_id, annex)

    async def propose_new_request(
        self, new: NewRequest, *, thread_id: str | None, annex: Mapping[str, Any] | None = None
    ) -> ProposalView:
        """A new request René wrote (the guided analysis, P7): its id reserved now, so the proposal and the
        log name it before it exists, then proposed like any operation (`ops/create.py`). Raises
        `TargetNotFound`, `OperationRefused` (`not_open`)."""
        async with self._store.transaction() as tx:
            return await _propose(tx, CreateArgs(**new.model_dump()), thread_id, annex)

    async def propose_rename(self, target: Target, title: str, *, thread_id: str | None) -> ProposalView:
        """René's `propose_rename` tool."""
        return await self.propose(RenameArgs(target=target.key, title=title), thread_id=thread_id)

    async def check_decision(self, proposal_id: int, decision: Decision) -> None:
        """What the API refuses before resuming the graph (404, 422): no such proposal, an edit of an
        operation with no title, an edited title that is empty, too long, or the one shown on the card; a
        « Plus tard » / « Sans suite » choice given to an operation that takes none, or missing from one that
        needs it (`ChoiceRefused`). A decided proposal, and an « Ignorer », pass: `decide` answers them."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
        if row is None:
            raise ProposalNotFound(f"proposal {proposal_id} does not exist")
        if row.status != "waiting" or decision.action == "reject":
            return
        op = operation(row.operation)
        args = op.args_of(row.payload, row.targets)
        op.chosen(args, decision.choice)  # ChoiceRefused: a choice where none is taken, or none where needed
        if decision.title is not None:
            op.edited(args, decision.title)  # EditRefused: an operation with no title (only rename, create)
            clean_title(decision.title, _target(row.targets), op.edit_naming(args, row.expected))

    async def decide(
        self,
        proposal_id: int,
        decision: Decision,
        *,
        actor: ChangeActor = "rene",
        via: ChangeVia = "chat",
        thread_id: str | None = None,
    ) -> ProposalView:
        """Applies or rejects a waiting proposal, in one transaction; a decided one is returned as it was.
        `thread_id`: the conversation the PO decided in, for the events (None: the task's, if any; a page
        has none)."""

        async def close(
            row: ProposalRow, status: ProposalStatus, entry: EntryRow | None = None
        ) -> ProposalRow:
            return await _close(tx, row, status, via=via, entry=entry, thread_id=thread_id)

        try:
            async with self._store.transaction() as tx:
                row = await tx.proposal(proposal_id, lock=True)
                if row is None:
                    raise ProposalNotFound(f"proposal {proposal_id} does not exist")
                if row.status != "waiting":
                    return proposal_view(row, await tx.entry_of(row.id))
                if decision.action == "reject":
                    return proposal_view(await close(row, "rejected"), None)
                op = operation(row.operation)
                args = op.chosen(op.args_of(row.payload, row.targets), decision.choice)
                if decision.title is not None:  # the PO's edit, checked against the card she saw
                    seen = op.edit_naming(args, row.expected)
                    args = op.edited(args, clean_title(decision.title, _target(row.targets), seen))
                world = await _load(tx, op.reads(args), lock=True)
                if not op.is_current(row.expected, world):
                    return proposal_view(await close(row, "stale"), None)
                try:
                    change = op.change(args, world)
                except (OperationRefused, TargetNotFound):  # a rule that held when proposed no longer does
                    return proposal_view(await close(row, "stale"), None)
                await _execute(tx, change.writes, change.refresh, self._embedder)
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
                    thread_id,
                )
                return proposal_view(await close(row, "applied", entry), entry)
        except AlreadyLogged:  # decided by another process meanwhile: what it did stands
            found = await self.proposal(proposal_id)
            assert found is not None
            return found

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
            return None if row is None else await _view(tx, row)

    async def replacement(self, proposal_id: int) -> ProposalView | None:
        """The card that replaced this one (`_replace`), followed while that one was replaced too; None when
        it was not replaced."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
            for _ in range(FATE_HOPS):
                if row is None or row.status != "replaced":
                    break
                row = await _replaced_by(tx, row)
            if row is None or row.id == proposal_id:
                return None
            return await _view(tx, row)

    async def needs_of(self, proposal_id: int) -> tuple[int, ...]:
        """The needs a card places or sets aside (`card_needs`); `ProposalNotFound` for no such card."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id)
        if row is None:
            raise ProposalNotFound(f"proposal {proposal_id} does not exist")
        return card_needs(row)

    async def set_needs_aside(
        self,
        need_ids: Iterable[int],
        choice: NeedAside,
        *,
        actor: ChangeActor = "po",
        via: ChangeVia = "screen",
        thread_id: str | None = None,
    ) -> int:
        """Open needs set aside as the PO chose, in one transaction (« Passer »: the feedback's undecided
        needs kept « plus tard », the owner's decision 3); a need placed meanwhile is left where it is. How
        many are set aside that way now."""
        async with self._store.transaction() as tx:
            aside = 0
            for need_id in dict.fromkeys(need_ids):
                aside += await _set_aside(tx, need_id, choice, actor=actor, via=via, thread_id=thread_id)
            return aside

    async def set_aside(
        self,
        proposal_id: int,
        choice: NeedAside,
        *,
        actor: ChangeActor = "po",
        via: ChangeVia = "screen",
        thread_id: str | None = None,
    ) -> tuple[ProposalView, int]:
        """« Plus tard » or « Sans suite » on a card that places needs (the guided analysis, the owner's
        decision 1), in one transaction: its needs set aside as the PO chose (`release` on each open need,
        logged one by one, undoable), then the card closed unapplied (`rejected`). A card whose rows changed
        since is closed `stale` and nothing is set aside; a need placed meanwhile is left where it is. Returns
        the card as it ended and how many of its needs are set aside that way now."""
        async with self._store.transaction() as tx:
            row = await tx.proposal(proposal_id, lock=True)
            if row is None:
                raise ProposalNotFound(f"proposal {proposal_id} does not exist")
            if row.status != "waiting":
                return proposal_view(row, await tx.entry_of(row.id)), 0
            op = operation(row.operation)
            world = await _load(tx, op.reads(op.args_of(row.payload, row.targets)), lock=True)
            if not op.is_current(row.expected, world):
                closed = await _close(tx, row, "stale", actor=actor, via=via, thread_id=thread_id)
                return proposal_view(closed, None), 0
            aside = 0
            for need_id in card_needs(row):
                aside += await _set_aside(tx, need_id, choice, actor=actor, via=via, thread_id=thread_id)
            closed = await _close(tx, row, "rejected", actor=actor, via=via, thread_id=thread_id)
            return proposal_view(closed, None), aside

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        """The thread's latest proposals, newest first."""
        async with self._store.transaction() as tx:
            rows = await tx.proposals_in(thread_id, limit)
            return [await _view(tx, row) for row in rows]

    # Undo, history, fate ───────────────────────────────────────────────────────────────────────────

    async def undo(
        self, entry_id: int, *, actor: ChangeActor = "po", via: ChangeVia = "screen"
    ) -> ChangeView:
        """The PO's « Annuler »: the entry's inverse, applied by code, once, while its rows are as it left
        them. Raises `UndoRefused` with the reason otherwise. `actor` `pipeline`: the bench's tidy-up."""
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
                await _execute(tx, inverse.writes, inverse.refresh, self._embedder)
                undo = await _log(
                    tx,
                    NewEntry(
                        actor=actor,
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

    async def entry(self, entry_id: int) -> ChangeView | None:
        """One change-log entry as a history line shows it (the chat tells a PO change back by it, ADR-127);
        None when there is no such entry. Its undo state is not computed: a line, not a button."""
        async with self._store.transaction() as tx:
            found = await tx.entry(entry_id)
            if found is None:
                return None
            undone = found.id in await tx.undoers([found.id])
        return change_view(found, None, "already_undone" if undone else "not_undoable")

    async def withdraw_thread(self, thread_id: str) -> Withdrawn:
        """Takes back what a workbench thread wrote (ADR-100), so a scenario never leaves its changes to the
        next: its entries undone newest first, each through `undo` (logged, actor `pipeline`, via `run`); its
        waiting proposals closed `rejected` (nobody accepted them); then the keep mark lifted from each target
        it touched that no change still standing names. The PO's own undo leaves the mark (`domain/changes`:
        another change may rest on it); here every change of the target is read first. An entry that cannot be
        undone (a later change rests on it) stays, with its reason."""
        async with self._store.transaction() as tx:
            entries = await tx.entries_in(thread_id)
            done = await tx.undoers([e.id for e in entries])
        undone: list[int] = []
        refused: dict[int, UndoRefusal] = {}
        for entry in entries:
            if entry.id in done:
                continue
            try:
                await self.undo(entry.id, actor="pipeline", via="run")
                undone.append(entry.id)
            except UndoRefused as e:
                refused[entry.id] = e.reason
        async with self._store.transaction() as tx:
            waiting = [p for p in await tx.proposals_in(thread_id, THREAD_PROPOSALS) if p.status == "waiting"]
            for row in waiting:
                await _close(tx, row, "rejected", actor="pipeline", via="run", thread_id=thread_id)
            released = await _release(tx, {key for e in entries if e.id not in refused for key in e.targets})
        return Withdrawn(undone=undone, refused=refused, closed=[p.id for p in waiting], released=released)

    async def _refusals(self, tx: ChangeTx, entries: list[EntryRow]) -> dict[int, UndoRefusal | None]:
        undone = await tx.undoers([e.id for e in entries])
        inverses = {e.id: None if e.inverse is None else Inverse.of(e.inverse) for e in entries}
        refs = {ref for inverse in inverses.values() if inverse is not None for ref in inverse.refs}
        world = await _load(tx, refs, lock=False)
        return {e.id: undo_refusal(inverses[e.id], e.id in undone, world) for e in entries}

    async def history(self, target: Target | TargetRef) -> list[ChangeView]:
        """Every change that names the target (a request, a theme, a need, a feedback), newest first, each
        saying whether « Annuler » applies now."""
        async with self._store.transaction() as tx:
            entries = await tx.entries_of(target.key)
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
            for e in await tx.entries_of(target.key)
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
