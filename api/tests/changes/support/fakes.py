"""The PO's changes in memory (offline): a `ChangeStore` over the analysis fakes' requests, themes and needs
(`tests/analysis/support/fakes.py`), so a test can apply the PO's changes, reset, and run the analysis again
on the same rows. Its transaction commits on success and rolls everything back when the block raises, with
`change_log`'s unique keys (`proposal_id`, `undoes_id`).

`MemoryChangeStore(namings)` seeds requests and themes from their texts alone, for the tests that only rename.
`reset(forget_po=…)` is « Reset analysis » at scope `grouping` with `changes/keep.kept`'s cascade, as
`console.reset.SqlResetStore.clear` runs it in SQL.

Rev 2's facts live beside the analysis fakes' rows (`Tables`): a feedback's text and « hors analyse », the
needs' « plus tard », the PO's sentences and origins, the needs without a vector (inserted or reworded: the
next embedding pass computes it), the frozen readings, the bug facts, and the stories a deleted request left.
"""

import copy
from collections.abc import AsyncIterator, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from app.analysis.reading.embed import need_document
from app.analysis.requests.evidence import PlacedNeed, derived_evidence
from app.analysis.requests.match import BacklogMatch
from app.analysis.requests.model import OpenNeed, unit_mean
from app.analysis.themes.members import member_changes
from app.changes.keep import NeedFacts, kept
from app.changes.store import (
    AlreadyLogged,
    ChangeTx,
    EntryRow,
    NewEntry,
    NewProposal,
    ProposalRow,
    Reserved,
)
from app.core.embeddings import Vector
from app.domain.activity import NewEvent
from app.domain.changes import (
    FeedbackState,
    Naming,
    NeedRow,
    NeedState,
    RequestRow,
    RequestState,
    Target,
    ThemeRow,
    ThemeState,
)
from app.domain.vocabulary import (
    DOCUMENTED,
    REQUESTABLE,
    BugStatus,
    ChangeOperation,
    NeedKind,
    NeedOrigin,
    ProposalStatus,
    Resolution,
    Severity,
)
from app.prioritization.overrides.model import Override
from tests.analysis.support.fakes import MemoryRequestStore, MemoryThemeStore, StoredRequest, StoredTheme

START = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
AXIS = [1.0, 0.0, 0.0]


@dataclass
class Tables:
    requests: MemoryRequestStore
    themes: MemoryThemeStore
    stories: dict[int, int] = field(default_factory=dict)  # request id → live stories drafted from it
    deleted_stories: dict[int, tuple[int, ...]] = field(
        default_factory=dict
    )  # request id → soft-deleted ones
    later: set[int] = field(default_factory=set)  # needs waiting « plus tard » (`later_at`, rev 2)
    out: set[int] = field(default_factory=set)  # feedback « hors analyse » (`feedback.excluded_at`, rev 2)
    texts: dict[int, str] = field(default_factory=dict)  # feedback id → its raw text (exists, even needless)
    frozen: set[int] = field(default_factory=set)  # feedback whose reading is the PO's (`reading_frozen_at`)
    po_statements: dict[int, str] = field(default_factory=dict)  # need id → the PO's sentence
    resolutions: dict[int, str | None] = field(
        default_factory=dict
    )  # need id → the PO's verdict (`judge_need`)
    origins: dict[int, NeedOrigin] = field(default_factory=dict)  # need id → `po` (absent: `reading`)
    unembedded: set[int] = field(default_factory=set)  # needs whose vector the next embedding pass computes
    vector_models: dict[int, str] = field(default_factory=dict)  # need id → the model that embedded it
    bugs: dict[int, tuple[BugStatus | None, Severity | None, str | None]] = field(default_factory=dict)
    orphans: set[int] = field(default_factory=set)  # soft-deleted stories whose request was deleted
    run: int | None = 1  # the latest run whose reading wrote a need
    need_serial: int = 0  # the last need id given
    po_priorities: set[int] = field(default_factory=set)  # requests with a PO override (`score.source = po`)
    overrides: dict[int, Override] = field(default_factory=dict)  # the latest PO `score` row per request
    proposals: dict[int, ProposalRow] = field(default_factory=dict)
    entries: dict[int, EntryRow] = field(default_factory=dict)
    threads: set[str] = field(default_factory=set)  # `chat_thread` rows
    events: list[NewEvent] = field(default_factory=list)  # `activity_event` rows (ADR-064)
    ticks: int = 0

    def now(self) -> datetime:
        self.ticks += 1
        return START + timedelta(minutes=self.ticks)


def _row(
    stored: StoredRequest,
    theme_id: int | None,
    bug: tuple[BugStatus | None, Severity | None, str | None] = (None, None, None),
) -> RequestRow:
    match = stored.match
    return RequestRow(
        id=stored.id,
        title=stored.title,
        description=stored.description,
        theme_id=theme_id,
        kind=stored.kind,
        plane_issue_id=match.work_item_id if match else None,
        status="matched" if match and match.work_item_id else "new",
        backlog_match=match.model_dump(mode="json") if match else None,
        first_run_id=stored.run_id,
        po_title=stored.po_title,
        po_kept_at=stored.po_kept_at,
        bug_status=bug[0],
        po_severity=bug[1],
        po_severity_note=bug[2],
    )


def _theme_row(theme: StoredTheme) -> ThemeRow:
    return ThemeRow(
        id=theme.id,
        label=theme.label,
        summary=theme.summary,
        user_problem=theme.user_problems[0] if theme.user_problems else "",
        user_problems=tuple(theme.user_problems),
        first_run_id=theme.first_run_id,
        last_run_id=theme.last_run_id,
        po_label=theme.po_label,
        po_kept_at=theme.po_kept_at,
    )


class MemoryTx:
    def __init__(self, tables: Tables) -> None:
        self.t = tables

    @property
    def _requests(self) -> MemoryRequestStore:
        return self.t.requests

    @property
    def _themes(self) -> MemoryThemeStore:
        return self.t.themes

    def _stored(self, request_id: int) -> StoredRequest | None:
        return next((r for r in self._requests.rows if r.id == request_id), None)

    def _theme(self, theme_id: int) -> StoredTheme | None:
        return next((t for t in self._themes.rows if t.id == theme_id), None)

    async def request(self, request_id: int, *, lock: bool = False) -> RequestState | None:
        stored = self._stored(request_id)
        if stored is None:
            return None
        override = self.t.overrides.get(request_id, Override())
        return RequestState(
            row=_row(
                stored, self._themes.theme_of.get(request_id), self.t.bugs.get(request_id, (None, None, None))
            ),
            need_ids=tuple(sorted(self._requests.needs_of(request_id))),
            stories=self.t.stories.get(request_id, 0),
            po_priority=request_id in self.t.po_priorities or not override.empty,
            override=override,
            deleted_stories=self.t.deleted_stories.get(request_id, ()),
            bug_needs=tuple(
                sorted(n.id for n in self._requests.needs if n.request_id == request_id and n.kind == "bug")
            ),
        )

    async def theme(self, theme_id: int, *, lock: bool = False) -> ThemeState | None:
        found = self._theme(theme_id)
        if found is None:
            return None
        present = {r.id for r in self._requests.rows}
        return ThemeState(
            id=found.id,
            label=found.label,
            po_label=found.po_label,
            po_kept_at=found.po_kept_at,
            request_ids=tuple(
                sorted(r for r, t in self._themes.theme_of.items() if t == theme_id and r in present)
            ),
            row=_theme_row(found),
        )

    async def need(self, need_id: int, *, lock: bool = False) -> NeedState | None:
        found = next((n for n in self._requests.needs if n.id == need_id), None)
        if found is None:
            return None
        t = self.t
        at = START  # the fakes keep facts, not their times
        row = NeedRow(
            id=found.id,
            feedback_id=found.feedback_id,
            position=found.position,
            kind=found.kind,
            statement=found.statement,
            quotes=found.quotes,
            module=found.module,
            read_run_id=t.run or 1,
            request_id=found.request_id,
            excluded_at=at if found.id in self._requests.excluded else None,
            later_at=at if found.id in t.later else None,
            po_statement=t.po_statements.get(found.id),
            origin=t.origins.get(found.id, "reading"),
            resolution=t.resolutions.get(found.id),
        )
        return NeedState(
            id=found.id,
            feedback_id=found.feedback_id,
            request_id=found.request_id,
            excluded=row.excluded_at is not None,
            statement=found.statement,
            later=row.later_at is not None,
            po_statement=row.po_statement,
            kind=found.kind,
            origin=row.origin,
            row=row,
        )

    async def feedback(self, feedback_id: int, *, lock: bool = False) -> FeedbackState | None:
        """A feedback exists here while it has a text or one of its needs exists (the fakes hold needs, not
        feedback rows)."""
        needs = sorted((n for n in self._requests.needs if n.feedback_id == feedback_id), key=lambda n: n.id)
        if not needs and feedback_id not in self.t.texts:
            return None
        return FeedbackState(
            id=feedback_id,
            excluded=feedback_id in self.t.out,
            frozen=feedback_id in self.t.frozen,
            flagged=False,
            need_ids=tuple(n.id for n in needs),
            text=self.t.texts.get(feedback_id, ""),
            last_position=max((n.position for n in needs), default=-1),
        )

    async def latest_run(self) -> int | None:
        return self.t.run

    async def set_own(self, target: Target, own: str | None) -> None:
        if target.type == "request" and (stored := self._stored(target.id)) is not None:
            stored.po_title = own
        elif target.type == "theme" and (theme := self._theme(target.id)) is not None:
            theme.po_label = own

    async def keep(self, target: Target) -> None:
        found = self._stored(target.id) if target.type == "request" else self._theme(target.id)
        if found is not None and found.po_kept_at is None:
            found.po_kept_at = self.t.now()

    async def unkeep(self, target: Target) -> None:
        found = self._stored(target.id) if target.type == "request" else self._theme(target.id)
        if found is not None:
            found.po_kept_at = None

    async def set_theme(self, request_id: int, theme_id: int | None) -> None:
        if theme_id is None or self._theme(theme_id) is None:
            self._themes.theme_of.pop(request_id, None)
        else:
            self._themes.theme_of[request_id] = theme_id

    async def set_needs(
        self, need_ids: Collection[int], request_id: int | None, excluded: bool, later: bool = False
    ) -> None:
        wanted = set(need_ids)
        self._requests.needs = [
            replace(n, request_id=request_id) if n.id in wanted else n for n in self._requests.needs
        ]
        if excluded:
            self._requests.excluded |= wanted
        else:
            self._requests.excluded -= wanted
        if later:
            self.t.later |= wanted
        else:
            self.t.later -= wanted

    async def delete_request(self, request_id: int) -> None:
        """As Postgres does: its needs' `request_id` set to NULL, its evidence and scores deleted."""
        self._requests.rows = [r for r in self._requests.rows if r.id != request_id]
        self._requests.needs = [
            replace(n, request_id=None) if n.request_id == request_id else n for n in self._requests.needs
        ]
        self._requests.evidence = [e for e in self._requests.evidence if e.request_id != request_id]
        self._themes.theme_of.pop(request_id, None)
        self.t.po_priorities.discard(request_id)
        self.t.overrides.pop(request_id, None)
        self.t.bugs.pop(request_id, None)
        self.t.orphans |= set(self.t.deleted_stories.pop(request_id, ()))  # `ON DELETE SET NULL`

    async def set_priority(self, request_id: int, override: Override) -> None:
        self.t.overrides[request_id] = override

    async def reserve_id(self, table: Reserved) -> int:
        if table == "request":
            return self._requests.next_id()
        if table == "theme":
            self._themes.serial = max([self._themes.serial, *(t.id for t in self._themes.rows)]) + 1
            return self._themes.serial
        self.t.need_serial = max([self.t.need_serial, *(n.id for n in self._requests.needs)]) + 1
        return self.t.need_serial

    async def insert_request(self, row: RequestRow) -> None:
        match = None if row.backlog_match is None else BacklogMatch.model_validate(row.backlog_match)
        self._requests.rows.append(
            StoredRequest(
                row.id,
                row.kind,
                row.title,
                row.description,
                list(AXIS),
                match,
                row.first_run_id or 0,
                po_title=row.po_title,
                po_kept_at=row.po_kept_at,
            )
        )
        self._requests.rows.sort(key=lambda r: r.id)
        if row.theme_id is not None and self._theme(row.theme_id) is not None:
            self._themes.theme_of[row.id] = row.theme_id
        if row.kind == "bug":
            self.t.bugs[row.id] = (row.bug_status, row.po_severity, row.po_severity_note)

    # Rev 2's writes.

    async def set_feedback_out(self, feedback_id: int, out: bool) -> None:
        if out:
            self.t.out.add(feedback_id)
        else:
            self.t.out.discard(feedback_id)

    async def insert_theme(self, row: ThemeRow) -> None:
        self._themes.rows.append(
            StoredTheme(
                row.id,
                row.label,
                row.summary,
                list(row.user_problems or (row.user_problem,)),
                list(AXIS),
                row.first_run_id,
                row.last_run_id,
                row.po_label,
                row.po_kept_at,
            )
        )
        self._themes.rows.sort(key=lambda t: t.id)

    async def delete_theme(self, theme_id: int) -> None:
        self._themes.rows = [t for t in self._themes.rows if t.id != theme_id]
        self._themes.members = {(f, t) for f, t in self._themes.members if t != theme_id}

    async def insert_need(self, row: NeedRow) -> None:
        request = row.request_id if row.request_id is not None and self._stored(row.request_id) else None
        self._requests.needs.append(
            OpenNeed(
                id=row.id,
                feedback_id=row.feedback_id,
                position=row.position,
                kind=row.kind,
                statement=row.statement,
                quotes=row.quotes,
                module=row.module,
                vector=list(AXIS),
                suspicious=False,
                account_id=f"acct-{row.feedback_id}",
                request_id=request,
            )
        )
        self._requests.needs.sort(key=lambda n: n.id)
        t = self.t
        t.unembedded.add(row.id)
        for flag, facts in ((row.excluded_at, self._requests.excluded), (row.later_at, t.later)):
            if flag is not None:
                facts.add(row.id)
        if row.po_statement is not None:
            t.po_statements[row.id] = row.po_statement
        if row.origin == "po":
            t.origins[row.id] = "po"

    async def delete_need(self, need_id: int) -> None:
        self._requests.needs = [n for n in self._requests.needs if n.id != need_id]
        t = self.t
        for facts in (self._requests.excluded, t.later, t.unembedded):
            facts.discard(need_id)
        t.po_statements.pop(need_id, None)
        t.origins.pop(need_id, None)

    async def set_need_statement(self, need_id: int, po_statement: str | None) -> None:
        if po_statement is None:
            self.t.po_statements.pop(need_id, None)
        else:
            self.t.po_statements[need_id] = po_statement
        self.t.unembedded.add(need_id)

    async def set_need_kind(self, need_ids: Collection[int], kind: NeedKind) -> None:
        wanted = set(need_ids)
        self._requests.needs = [replace(n, kind=kind) if n.id in wanted else n for n in self._requests.needs]

    async def set_need_quotes(self, need_id: int, quotes: tuple[str, ...]) -> None:
        self._requests.needs = [
            replace(n, quotes=quotes) if n.id == need_id else n for n in self._requests.needs
        ]
        self.t.unembedded.add(need_id)

    async def set_need_resolution(self, need_id: int, resolution: Resolution | None) -> None:
        self.t.resolutions[need_id] = resolution
        if resolution is not None and resolution not in REQUESTABLE:
            self._requests.unrequestable.add(need_id)
        else:
            self._requests.unrequestable.discard(need_id)
        if resolution in DOCUMENTED:
            self._requests.answered[need_id] = resolution
        else:
            self._requests.answered.pop(need_id, None)

    async def freeze_reading(self, feedback_id: int) -> None:
        self.t.frozen.add(feedback_id)

    async def set_request_kind(self, request_id: int, kind: NeedKind) -> None:
        if (stored := self._stored(request_id)) is not None:
            stored.kind = kind
            if kind != "bug":
                self.t.bugs.pop(request_id, None)

    async def set_bug_status(self, request_id: int, status: BugStatus | None) -> None:
        _, severity, note = self.t.bugs.get(request_id, (None, None, None))
        self.t.bugs[request_id] = (status, severity, note)

    async def set_severity(self, request_id: int, severity: Severity | None, note: str | None) -> None:
        status, _, _ = self.t.bugs.get(request_id, (None, None, None))
        self.t.bugs[request_id] = (status, severity, note)

    async def link_stories(self, story_ids: Collection[int], request_id: int) -> None:
        linked = tuple(s for s in sorted(story_ids) if s in self.t.orphans)
        self.t.orphans -= set(linked)
        held = self.t.deleted_stories.get(request_id, ())
        self.t.deleted_stories[request_id] = tuple(sorted({*held, *linked}))

    async def unembedded_needs(self) -> dict[int, str]:
        return {
            n.id: need_document(self.t.po_statements.get(n.id, n.statement), n.quotes)
            for n in sorted(self._requests.needs, key=lambda n: n.id)
            if n.id in self.t.unembedded
        }

    async def set_need_vectors(self, vectors: dict[int, Vector], model: str) -> None:
        self._requests.needs = [
            replace(n, vector=list(vectors[n.id])) if n.id in vectors else n for n in self._requests.needs
        ]
        self.t.unembedded -= set(vectors)
        self.t.vector_models.update(dict.fromkeys(vectors, model))

    async def refresh(self, request_ids: Collection[int]) -> None:
        present = sorted({i for i in request_ids if self._stored(i) is not None})
        for request_id in present:
            vectors = [
                n.vector
                for n in self._requests.needs
                if n.request_id == request_id and n.id not in self.t.unembedded
            ]
            if vectors:
                stored = self._stored(request_id)
                assert stored is not None
                stored.centroid = unit_mean(vectors)
        touched = set(present)
        self._requests.evidence = sorted(
            [e for e in self._requests.evidence if e.request_id not in touched]
            + derived_evidence(
                PlacedNeed(n.request_id, n.feedback_id, n.position, n.quotes[0])
                for n in self._requests.needs
                if n.request_id in touched and n.request_id is not None
            ),
            key=lambda e: (e.request_id, e.feedback_id),
        )
        themes = self._themes
        scope = set(themes.theme_of.values())
        wanted = {
            (n.feedback_id, themes.theme_of[n.request_id])
            for n in self._requests.needs
            if n.request_id is not None and n.request_id in themes.theme_of
        }
        changes = member_changes(themes.members, wanted, scope | {t for _, t in themes.members})
        themes.members = (themes.members - set(changes.removed)) | set(changes.added)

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

    async def waiting_proposals(self, operation: ChangeOperation) -> list[ProposalRow]:
        rows = [p for p in self.t.proposals.values() if p.status == "waiting" and p.operation == operation]
        return sorted(rows, key=lambda p: -p.id)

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

    async def entries_of(self, key: str) -> list[EntryRow]:
        return sorted((e for e in self.t.entries.values() if key in e.targets), key=lambda e: -e.id)

    async def entries_in(self, thread_id: str) -> list[EntryRow]:
        return sorted((e for e in self.t.entries.values() if e.thread_id == thread_id), key=lambda e: -e.id)

    async def undoers(self, entry_ids: Collection[int]) -> dict[int, int]:
        return {e.undoes_id: e.id for e in self.t.entries.values() if e.undoes_id in entry_ids}

    async def record(self, event: NewEvent) -> None:
        self.t.events.append(event)


def seeded(namings: dict[Target, Naming]) -> tuple[MemoryRequestStore, MemoryThemeStore]:
    """Requests and themes made from their texts alone (no need, no vector of their own)."""
    requests = MemoryRequestStore()
    themes = MemoryThemeStore(requests)
    for target, naming in sorted(namings.items()):
        if target.type == "request":
            requests.rows.append(
                StoredRequest(
                    target.id,
                    "feature",
                    naming.generated,
                    f"Les clients demandent : {naming.generated.lower()}.",
                    list(AXIS),
                    None,
                    1,
                    po_title=naming.own,
                )
            )
        else:
            themes.rows.append(StoredTheme(target.id, naming.generated, "", [], list(AXIS), 1, 1, naming.own))
    return requests, themes


class MemoryChangeStore:
    def __init__(
        self,
        namings: dict[Target, Naming] | None = None,
        threads: Collection[str] = (),
        *,
        requests: MemoryRequestStore | None = None,
        themes: MemoryThemeStore | None = None,
    ) -> None:
        if requests is None:
            requests, themes = seeded(dict(namings or {}))
        assert themes is not None and themes.requests is requests
        self.tables = Tables(requests=requests, themes=themes, threads=set(threads))
        self.transactions = 0

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[ChangeTx]:
        self.transactions += 1
        requests, themes = self.tables.requests, self.tables.themes
        saved = copy.deepcopy(
            (self.tables.__dict__, requests.__dict__, {**themes.__dict__, "requests": None})
        )
        try:
            yield MemoryTx(self.tables)
        except BaseException:
            tables, request_fields, theme_fields = saved
            requests.__dict__.update(request_fields)
            themes.__dict__.update({**theme_fields, "requests": requests})
            self.tables.__dict__.update({**tables, "requests": requests, "themes": themes})
            raise

    def transaction(self) -> AbstractAsyncContextManager[ChangeTx]:
        return self._transaction()

    # What the tests read back, and what a run or a reset does to the rows.
    def naming(self, target: Target) -> Naming:
        if target.type == "request":
            stored = next(r for r in self.tables.requests.rows if r.id == target.id)
            return Naming(stored.title, stored.po_title)
        theme = next(t for t in self.tables.themes.rows if t.id == target.id)
        return Naming(theme.label, theme.po_label)

    def regenerate(self, target: Target, generated: str) -> None:
        """A run writes a new generated text (never the PO's)."""
        if target.type == "request":
            next(r for r in self.tables.requests.rows if r.id == target.id).title = generated
        else:
            next(t for t in self.tables.themes.rows if t.id == target.id).label = generated

    def remove(self, target: Target) -> None:
        """The row is gone (a reset deleted it)."""
        if target.type == "request":
            self.tables.requests.rows = [r for r in self.tables.requests.rows if r.id != target.id]
        else:
            self.tables.themes.rows = [t for t in self.tables.themes.rows if t.id != target.id]

    def reset(self, *, forget_po: bool = False) -> None:
        """« Reset analysis », scope `grouping`: what the PO shaped stays unless `forget_po`
        (`changes/keep`)."""
        requests, themes = self.tables.requests, self.tables.themes
        if forget_po:
            for r in requests.rows:
                r.po_kept_at = None
            for t in themes.rows:
                t.po_kept_at = None
            requests.excluded, self.tables.later, self.tables.out = set(), set(), set()
        held = kept(
            {t.id for t in themes.rows if t.po_kept_at is not None},
            {r.id: (r.po_kept_at is not None, themes.theme_of.get(r.id)) for r in requests.rows},
            {
                n.id: NeedFacts(
                    n.feedback_id, n.request_id, n.id in requests.excluded, n.id in self.tables.later
                )
                for n in requests.needs
            },
        )
        self.tables.stories, self.tables.po_priorities = {}, set()
        # `keep.clears("scores")`: the PO's rows stay on the requests the reset keeps
        self.tables.overrides = {r: o for r, o in self.tables.overrides.items() if r in held.requests}
        requests.evidence = [e for e in requests.evidence if e.request_id in held.requests]
        requests.needs = [
            n if n.request_id in held.requests else replace(n, request_id=None) for n in requests.needs
        ]
        requests.rows = [r for r in requests.rows if r.id in held.requests]
        themes.theme_of = {
            r: t for r, t in themes.theme_of.items() if r in held.requests and t in held.themes
        }
        themes.members = {(f, t) for f, t in themes.members if t in held.themes}
        themes.rows = [t for t in themes.rows if t.id in held.themes]

    @property
    def entries(self) -> list[EntryRow]:
        return list(self.tables.entries.values())

    @property
    def events(self) -> list[NewEvent]:
        return list(self.tables.events)


def open_need(
    need_id: int, feedback_id: int, vector: list[float], request_id: int | None, statement: str
) -> OpenNeed:
    """A need as the requests stage reads it."""
    return OpenNeed(
        id=need_id,
        feedback_id=feedback_id,
        position=0,
        kind="feature",
        statement=statement,
        quotes=(f"citation {need_id}",),
        module=None,
        vector=vector,
        suspicious=False,
        account_id=f"acct-{feedback_id}",
        request_id=request_id,
    )
