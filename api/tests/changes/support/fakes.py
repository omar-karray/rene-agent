"""The PO's changes in memory (offline): a `ChangeStore` over the analysis fakes' requests, themes and needs
(`tests/analysis/support/fakes.py`), so a test can apply the PO's changes, reset, and run the analysis again
on the same rows. Its transaction commits on success and rolls everything back when the block raises, with
`change_log`'s unique keys (`proposal_id`, `undoes_id`).

`MemoryChangeStore(namings)` seeds requests and themes from their texts alone, for the tests that only rename.
`reset(forget_po=…)` is « Reset analysis » at scope `grouping` with `changes/keep.kept`'s cascade, as
`console.reset.SqlResetStore.clear` runs it in SQL.
"""

import copy
from collections.abc import AsyncIterator, Collection
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from app.analysis.requests.evidence import PlacedNeed, derived_evidence
from app.analysis.requests.match import BacklogMatch
from app.analysis.requests.model import OpenNeed, unit_mean
from app.analysis.themes.members import member_changes
from app.changes.keep import NeedFacts, kept
from app.changes.store import AlreadyLogged, ChangeTx, EntryRow, NewEntry, NewProposal, ProposalRow
from app.domain.activity import NewEvent
from app.domain.changes import (
    FeedbackState,
    Naming,
    NeedState,
    RequestRow,
    RequestState,
    Target,
    ThemeState,
)
from app.domain.vocabulary import ProposalStatus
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


def _row(stored: StoredRequest, theme_id: int | None) -> RequestRow:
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
            row=_row(stored, self._themes.theme_of.get(request_id)),
            need_ids=tuple(sorted(self._requests.needs_of(request_id))),
            stories=self.t.stories.get(request_id, 0),
            po_priority=request_id in self.t.po_priorities or not override.empty,
            override=override,
            deleted_stories=self.t.deleted_stories.get(request_id, ()),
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
        )

    async def need(self, need_id: int, *, lock: bool = False) -> NeedState | None:
        found = next((n for n in self._requests.needs if n.id == need_id), None)
        if found is None:
            return None
        return NeedState(
            id=found.id,
            feedback_id=found.feedback_id,
            request_id=found.request_id,
            excluded=found.id in self._requests.excluded,
            statement=found.statement,
            later=found.id in self.t.later,
        )

    async def feedback(self, feedback_id: int, *, lock: bool = False) -> FeedbackState | None:
        """A feedback exists here while one of its needs does (the fakes hold needs, not feedback rows)."""
        needs = tuple(sorted(n.id for n in self._requests.needs if n.feedback_id == feedback_id))
        if not needs:
            return None
        return FeedbackState(
            id=feedback_id, excluded=feedback_id in self.t.out, frozen=False, flagged=False, need_ids=needs
        )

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

    async def set_priority(self, request_id: int, override: Override) -> None:
        self.t.overrides[request_id] = override

    async def reserve_request_id(self) -> int:
        return self._requests.next_id()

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

    async def refresh(self, request_ids: Collection[int]) -> None:
        present = sorted({i for i in request_ids if self._stored(i) is not None})
        for request_id in present:
            vectors = [n.vector for n in self._requests.needs if n.request_id == request_id]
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
            requests.excluded = set()
        held = kept(
            {t.id for t in themes.rows if t.po_kept_at is not None},
            {r.id: (r.po_kept_at is not None, themes.theme_of.get(r.id)) for r in requests.rows},
            {n.id: NeedFacts(n.feedback_id, n.request_id, n.id in requests.excluded) for n in requests.needs},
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
