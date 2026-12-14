"""What the PO's changes read and write in Postgres (ADR-063), behind a Protocol the tests fake in memory.

Everything happens inside one `transaction()`: the service reads a target and the proposal or entry it acts on
with a row lock (`lock=True`, `SELECT … FOR UPDATE`), so two decisions on one proposal, or two undos of one
entry, run one after the other and the second sees the first's outcome. The unique keys of `change_log`
(`proposal_id`, `undoes_id`) are the last guard: a violation is `AlreadyLogged`, and the service reads what
won.

An operation reads the rows it changes as snapshots (`request`, `theme`, `need`, `feedback`: `domain.changes.
RequestState` and its siblings, each with its whole row: a request counts its live stories, rev 2, ADR-114)
and writes through a closed vocabulary (`domain.changes.Write`): the PO's own text (`set_own`), the keep mark
(`keep`), a request's theme, needs into a request or set aside (« sans suite », « plus tard »), a request
deleted or put back with its id, the PO's override of a request's priority (`set_priority`: a new PO `score`
row, TV.1 V3); rev 2's: a feedback out of the analysis, a theme inserted or deleted, a need inserted or
deleted, its sentence, kind and quotes, a feedback's reading frozen, a request's kind and bug facts, and
soft-deleted stories linked back. This is the one place in the code that writes `po_title`, `po_label`, the
PO's keep facts (ADR-065: `po_kept_at`, `excluded_at`, `later_at`, `reading_frozen_at`, cleared only by
`changes/keep.forget`) and her other facts (`po_statement`, the bug's): `tests/changes/test_guard.py` holds
every other module to it.

A need whose words change (its sentence, its quotes) or that is inserted loses its vector here, and the
transaction keeps its id: the service embeds it before `refresh` (`changes/vectors.embed_stale`, in process,
rule 12; `unembedded_needs`, `set_need_vectors`), so its request's centroid and its theme's members follow the
PO's words in the same transaction. With no embedder, or one that fails, the vector stays NULL until a safety
net computes it (the reading's embedding pass, `guided/decisions.embed_again`). A row is inserted at an id
reserved before (`reserve_id`: a proposal names it first) or with the id it had (an undo). After the writes,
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
from app.analysis.reading.embed import need_document
from app.analysis.requests.model import unit_mean
from app.analysis.requests.store import recenter_request, rewrite_evidence
from app.analysis.themes.store import feedback_centroid, recenter_theme, rewrite_members
from app.core.embeddings import EMBEDDING_DIM, Vector
from app.db.models import (
    BugStatus,
    ChangeLog,
    ChangeProposal,
    ChatThread,
    CustomerRequest,
    Embedding,
    Feedback,
    FeedbackNeed,
    Framework,
    NeedKind,
    NeedOrigin,
    RequestKind,
    RequestStatus,
    Resolution,
    Score,
    ScoreSource,
    Severity,
    Story,
    Theme,
    feedback_theme,
)
from app.domain import vocabulary
from app.domain.activity import NewEvent
from app.domain.changes import (
    FeedbackState,
    NeedRow,
    NeedState,
    RequestRow,
    RequestState,
    Reserved,
    Target,
    TargetType,
    ThemeRow,
    ThemeState,
)
from app.domain.vocabulary import ChangeActor, ChangeOperation, ChangeVia, ProposalStatus
from app.prioritization.overrides.model import Override

WAITING_SCANNED = 100  # waiting cards of one operation a page's change compares itself with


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

    async def latest_run(self) -> int | None:
        """The latest run whose reading wrote a need: a new theme's and a PO need's provenance."""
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

    async def reserve_id(self, table: Reserved) -> int:
        """An id never given before in that table, for a row proposed before it exists (`create`'s request,
        `create_theme`'s theme, `add_need`'s and `split_need`'s need): the table's own sequence, so a run's
        next row never takes it. An id never used is a gap, nothing else."""
        ...

    async def insert_request(self, row: RequestRow) -> None:
        """The row back with its id; a theme deleted since leaves it unthemed."""
        ...

    async def set_priority(self, request_id: int, override: Override) -> None:
        """The request's override as a new PO `score` row: the latest one is the current state (an empty
        override clears it)."""
        ...

    # Rev 2's writes (ADR-117).

    async def set_feedback_out(self, feedback_id: int, out: bool) -> None:
        """« Hors analyse » (`feedback.excluded_at`) set or lifted."""
        ...

    async def insert_theme(self, row: ThemeRow) -> None:
        """The theme with its id; its centroid and members follow its requests (`refresh`)."""
        ...

    async def delete_theme(self, theme_id: int) -> None:
        """An empty theme (the operation checked it); its member links go with it."""
        ...

    async def insert_need(self, row: NeedRow) -> None:
        """The need with its id, without a vector (`unembedded_needs` names it); a request deleted since
        leaves it open."""
        ...

    async def delete_need(self, need_id: int) -> None: ...

    async def set_need_statement(self, need_id: int, po_statement: str | None) -> None:
        """The PO's sentence (None: René's again); its vector is dropped (`unembedded_needs` names it)."""
        ...

    async def set_need_kind(self, need_ids: Collection[int], kind: vocabulary.NeedKind) -> None: ...

    async def set_need_quotes(self, need_id: int, quotes: tuple[str, ...]) -> None:
        """Its quotes; its vector is dropped (`unembedded_needs` names it)."""
        ...

    async def set_need_resolution(self, need_id: int, resolution: vocabulary.Resolution | None) -> None:
        """The PO's verdict (`judge_need`); grounding's reason and sections stay as they are."""
        ...

    async def freeze_reading(self, feedback_id: int) -> None:
        """`reading_frozen_at`, set once: a feedback already frozen keeps its first mark."""
        ...

    async def set_request_kind(self, request_id: int, kind: vocabulary.NeedKind) -> None:
        """A request leaving `bug` loses its bug facts first (`bug_facts` CHECK)."""
        ...

    async def set_bug_status(self, request_id: int, status: vocabulary.BugStatus | None) -> None: ...

    async def set_severity(
        self, request_id: int, severity: vocabulary.Severity | None, note: str | None
    ) -> None: ...

    async def link_stories(self, story_ids: Collection[int], request_id: int) -> None:
        """Soft-deleted stories back on their request; one linked elsewhere since is left alone."""
        ...

    async def unembedded_needs(self) -> dict[int, str]:
        """Need id → the text its vector is made from (`reading.embed.need_document`: the sentence shown,
        then its quotes), for each need this transaction left without a vector and that still exists."""
        ...

    async def set_need_vectors(self, vectors: dict[int, Vector], model: str) -> None:
        """Each need's vector, made by `model`."""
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

    async def waiting_proposals(self, operation: ChangeOperation) -> list[ProposalRow]:
        """The waiting proposals of one operation, newest first, at most `WAITING_SCANNED`: the cards a page's
        change may have made moot (rev 2 layer 2, « déjà fait par vous »)."""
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

    async def entries_of(self, key: str) -> list[EntryRow]:
        """Every entry that names this key (REQ-34, TH-12, BES-5, FB-382), newest first."""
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


def _existing_request(request_id: int | None) -> Any:
    """The request's id if it still exists, else NULL."""
    if request_id is None:
        return None
    return select(CustomerRequest.id).where(CustomerRequest.id == request_id).scalar_subquery()


# A theme is inserted before its requests join it (`refresh` gives it its centroid then): a unit vector,
# so the column's NOT NULL holds and no cosine reads a zero vector meanwhile.
PLACEHOLDER: list[float] = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
SEQUENCES: dict[Reserved, str] = {"request": "request", "theme": "theme", "need": "feedback_need"}
STALE_VECTOR = {"embedding": None, "embedding_model": None}  # the next embedding pass computes it again


class SqlChangeTx:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._themes: set[int] = set()  # themes whose requests the writes changed: `refresh` rewrites them
        self._inserted: set[int] = set()  # themes inserted here: `refresh` gives each its centroid
        self._stale: set[int] = set()  # needs whose vector the writes dropped: `unembedded_needs`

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
        needs = (
            await self._session.execute(
                select(FeedbackNeed.id, FeedbackNeed.kind)
                .where(FeedbackNeed.request_id == request_id)
                .order_by(FeedbackNeed.id)
            )
        ).all()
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
            need_ids=tuple(n for n, _ in needs),
            stories=sum(1 for _, deleted in stories if deleted is None),
            po_priority=not override.empty,
            override=override,
            deleted_stories=tuple(story for story, deleted in stories if deleted is not None),
            bug_needs=tuple(n for n, kind in needs if kind == NeedKind.BUG),
        )

    async def theme(self, theme_id: int, *, lock: bool = False) -> ThemeState | None:
        t = Theme
        query = select(
            t.id,
            t.label,
            t.summary,
            t.user_problem,
            t.user_problems,
            t.first_run_id,
            t.last_run_id,
            t.po_label,
            t.po_kept_at,
        ).where(t.id == theme_id)
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        requests = await self._session.scalars(
            select(CustomerRequest.id)
            .where(CustomerRequest.theme_id == theme_id)
            .order_by(CustomerRequest.id)
        )
        i, label, summary, problem, problems, first, last, own, kept = found
        row = ThemeRow(
            id=i,
            label=label,
            summary=summary,
            user_problem=problem,
            user_problems=None if problems is None else tuple(problems),
            first_run_id=first,
            last_run_id=last,
            po_label=own,
            po_kept_at=kept,
        )
        return ThemeState(
            id=i, label=label, po_label=own, po_kept_at=kept, request_ids=tuple(requests), row=row
        )

    async def need(self, need_id: int, *, lock: bool = False) -> NeedState | None:
        n = FeedbackNeed
        query = select(
            n.id,
            n.feedback_id,
            n.position,
            n.kind,
            n.statement,
            n.quotes,
            n.module,
            n.read_run_id,
            n.request_id,
            n.resolution,
            n.grounding,
            n.grounded_run_id,
            n.excluded_at,
            n.later_at,
            n.po_statement,
            n.origin,
        ).where(n.id == need_id)
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        row = NeedRow(
            id=found.id,
            feedback_id=found.feedback_id,
            position=found.position,
            kind=found.kind.value,
            statement=found.statement,
            quotes=tuple(found.quotes),
            module=found.module,
            read_run_id=found.read_run_id,
            request_id=found.request_id,
            resolution=None if found.resolution is None else found.resolution.value,
            grounding=found.grounding,
            grounded_run_id=found.grounded_run_id,
            excluded_at=found.excluded_at,
            later_at=found.later_at,
            po_statement=found.po_statement,
            origin=found.origin.value,
        )
        return NeedState(
            id=row.id,
            feedback_id=row.feedback_id,
            request_id=row.request_id,
            excluded=row.excluded_at is not None,
            statement=row.statement,
            later=row.later_at is not None,
            po_statement=row.po_statement,
            kind=row.kind,
            origin=row.origin,
            row=row,
        )

    async def feedback(self, feedback_id: int, *, lock: bool = False) -> FeedbackState | None:
        f = Feedback
        query = select(f.id, f.excluded_at, f.reading_frozen_at, f.suspicious_instruction, f.raw_text).where(
            f.id == feedback_id
        )
        found = (await self._session.execute(query.with_for_update() if lock else query)).one_or_none()
        if found is None:
            return None
        needs = (
            await self._session.execute(
                select(FeedbackNeed.id, FeedbackNeed.position)
                .where(FeedbackNeed.feedback_id == feedback_id)
                .order_by(FeedbackNeed.id)
            )
        ).all()
        i, excluded, frozen, flagged, text = found
        return FeedbackState(
            id=i,
            excluded=excluded is not None,
            frozen=frozen is not None,
            flagged=bool(flagged),
            need_ids=tuple(n for n, _ in needs),
            text=text,
            last_position=max((p for _, p in needs), default=-1),
        )

    async def latest_run(self) -> int | None:
        return await self._session.scalar(select(func.max(FeedbackNeed.read_run_id)))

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

    async def reserve_id(self, table: Reserved) -> int:
        reserved = await self._session.scalar(
            select(func.nextval(func.pg_get_serial_sequence(SEQUENCES[table], "id")))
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

    async def set_feedback_out(self, feedback_id: int, out: bool) -> None:
        await self._session.execute(
            update(Feedback).where(Feedback.id == feedback_id).values(excluded_at=func.now() if out else None)
        )

    async def insert_theme(self, row: ThemeRow) -> None:
        await self._session.execute(
            insert(Theme).values(
                id=row.id,
                label=row.label,
                summary=row.summary,
                user_problem=row.user_problem,
                user_problems=None if row.user_problems is None else list(row.user_problems),
                centroid=PLACEHOLDER,
                first_run_id=row.first_run_id,
                last_run_id=row.last_run_id,
                po_label=row.po_label,
                po_kept_at=row.po_kept_at,
            )
        )
        self._inserted.add(row.id)
        self._themes.add(row.id)

    async def delete_theme(self, theme_id: int) -> None:
        await self._session.execute(delete(Theme).where(Theme.id == theme_id))
        self._themes.discard(theme_id)
        self._inserted.discard(theme_id)

    async def insert_need(self, row: NeedRow) -> None:
        await self._touch([row.request_id] if row.request_id is not None else [])
        await self._session.execute(
            insert(FeedbackNeed).values(
                id=row.id,
                feedback_id=row.feedback_id,
                position=row.position,
                kind=NeedKind(row.kind),
                statement=row.statement,
                quotes=list(row.quotes),
                module=row.module,
                read_run_id=row.read_run_id,
                request_id=_existing_request(row.request_id),
                resolution=None if row.resolution is None else Resolution(row.resolution),
                grounding=row.grounding,
                grounded_run_id=row.grounded_run_id,
                excluded_at=row.excluded_at,
                later_at=row.later_at,
                po_statement=row.po_statement,
                origin=NeedOrigin(row.origin),
            )
        )
        self._stale.add(row.id)

    async def delete_need(self, need_id: int) -> None:
        held = await self._session.scalar(select(FeedbackNeed.request_id).where(FeedbackNeed.id == need_id))
        await self._touch([held] if held is not None else [])
        await self._session.execute(delete(FeedbackNeed).where(FeedbackNeed.id == need_id))

    async def set_need_statement(self, need_id: int, po_statement: str | None) -> None:
        await self._session.execute(
            update(FeedbackNeed)
            .where(FeedbackNeed.id == need_id)
            .values(po_statement=po_statement, **STALE_VECTOR)
        )
        self._stale.add(need_id)

    async def set_need_kind(self, need_ids: Collection[int], kind: vocabulary.NeedKind) -> None:
        if need_ids:
            await self._session.execute(
                update(FeedbackNeed).where(FeedbackNeed.id.in_(sorted(need_ids))).values(kind=NeedKind(kind))
            )

    async def set_need_quotes(self, need_id: int, quotes: tuple[str, ...]) -> None:
        await self._session.execute(
            update(FeedbackNeed).where(FeedbackNeed.id == need_id).values(quotes=list(quotes), **STALE_VECTOR)
        )
        self._stale.add(need_id)

    async def unembedded_needs(self) -> dict[int, str]:
        if not self._stale:
            return {}
        shown = func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement)  # the PO's words, if theirs
        rows = await self._session.execute(
            select(FeedbackNeed.id, shown, FeedbackNeed.quotes)
            .where(FeedbackNeed.id.in_(sorted(self._stale)), FeedbackNeed.embedding.is_(None))
            .order_by(FeedbackNeed.id)
        )
        return {i: need_document(statement, quotes) for i, statement, quotes in rows.tuples()}

    async def set_need_vectors(self, vectors: dict[int, Vector], model: str) -> None:
        for need_id, vector in sorted(vectors.items()):
            await self._session.execute(
                update(FeedbackNeed)
                .where(FeedbackNeed.id == need_id)
                .values(embedding=list(vector), embedding_model=model)
            )
        self._stale -= set(vectors)

    async def set_need_resolution(self, need_id: int, resolution: vocabulary.Resolution | None) -> None:
        value = None if resolution is None else Resolution(resolution)
        await self._session.execute(
            update(FeedbackNeed).where(FeedbackNeed.id == need_id).values(resolution=value)
        )

    async def freeze_reading(self, feedback_id: int) -> None:
        await self._session.execute(
            update(Feedback)
            .where(Feedback.id == feedback_id, Feedback.reading_frozen_at.is_(None))
            .values(reading_frozen_at=func.now())
        )

    async def set_request_kind(self, request_id: int, kind: vocabulary.NeedKind) -> None:
        values: dict[str, object] = {"kind": RequestKind(kind)}
        if kind != "bug":
            values |= {"bug_status": None, "po_severity": None, "po_severity_note": None}
        await self._session.execute(
            update(CustomerRequest).where(CustomerRequest.id == request_id).values(values)
        )

    async def set_bug_status(self, request_id: int, status: vocabulary.BugStatus | None) -> None:
        await self._session.execute(
            update(CustomerRequest)
            .where(CustomerRequest.id == request_id)
            .values(bug_status=None if status is None else BugStatus(status))
        )

    async def set_severity(
        self, request_id: int, severity: vocabulary.Severity | None, note: str | None
    ) -> None:
        await self._session.execute(
            update(CustomerRequest)
            .where(CustomerRequest.id == request_id)
            .values(po_severity=None if severity is None else Severity(severity), po_severity_note=note)
        )

    async def link_stories(self, story_ids: Collection[int], request_id: int) -> None:
        if story_ids:
            await self._session.execute(
                update(Story)
                .where(Story.id.in_(sorted(story_ids)), Story.request_id.is_(None))
                .values(request_id=request_id)
            )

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
        for theme_id in set(changes.themes) - self._inserted:
            await recenter_theme(self._session, theme_id, None)
        for theme_id in sorted(self._inserted):
            await self._center_new(theme_id)

    async def _center_new(self, theme_id: int) -> None:
        """A theme inserted here: its members' mean, else its requests' (no member has a vector yet), as the
        themes stage centres a new theme (`analysis/themes/store`)."""
        members = (
            await self._session.scalars(
                select(feedback_theme.c.feedback_id).where(feedback_theme.c.theme_id == theme_id)
            )
        ).all()
        centroid = await feedback_centroid(self._session, members)
        if centroid is None:
            vectors: list[Embedding | None] = list(
                await self._session.scalars(
                    select(CustomerRequest.centroid).where(
                        CustomerRequest.theme_id == theme_id, CustomerRequest.centroid.is_not(None)
                    )
                )
            )
            found = [[float(x) for x in v] for v in vectors if v is not None]
            centroid = unit_mean(found) if found else None
        if centroid is not None:
            await self._session.execute(update(Theme).where(Theme.id == theme_id).values(centroid=centroid))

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

    async def waiting_proposals(self, operation: ChangeOperation) -> list[ProposalRow]:
        query = (
            select(ChangeProposal)
            .where(ChangeProposal.status == "waiting", ChangeProposal.operation == operation)
            .order_by(ChangeProposal.id.desc())
            .limit(WAITING_SCANNED)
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

    async def entries_of(self, key: str) -> list[EntryRow]:
        query = select(ChangeLog).where(ChangeLog.targets.contains([key])).order_by(ChangeLog.id.desc())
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
