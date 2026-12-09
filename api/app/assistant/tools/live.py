"""Implements the tool ports on the live stack.

`SqlAssistantData` reads through the same readers and builders as the screens: the plan and its what-if
through `prioritization.ranking` (TV.1), what became of a removed request through the change log
(`Changes.fate`); `StoriesDrafts` drafts a story through the stories graph and `ChatProposals` proposes a
change through the `changes` graph, each detached from the chat turn.
"""

import asyncio
import contextvars
from collections.abc import Callable, Collection, Coroutine, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, Literal
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.grounding.views import GroundedNeedView, grounded_needs
from app.analysis.need_reader import need_views
from app.analysis.views import NeedView
from app.assistant.refs import (
    Known,
    ObjectRef,
    RecordType,
    writes_external,
)
from app.assistant.tools.ports import (
    AccountActivity,
    AccountCount,
    CustomerAccount,
    NamedCount,
    OnStep,
    RequestCount,
    RequestFate,
    StoryCard,
    SubjectLeads,
)
from app.assistant.tools.readers.backlog import (
    BACKLOG_WAIT_S,
    backlog_known,
)
from app.assistant.tools.readers.canon import (
    account_requests_query,
    account_themes_query,
    accounts_query,
    canon_known,
    last_feedback_query,
    request_accounts_query,
    with_canon,
)
from app.assistant.tools.readers.counts import (
    subject_requests_query,
    subject_themes_query,
)
from app.assistant.tools.result import (
    ToolError,
)
from app.backlog.links import BacklogIndex, SqlLinkReader
from app.backlog.snapshot import PLANE_WAIT_S, SnapshotCache
from app.backlog.work_items import snapshot_refs
from app.changes.graph import ChangesContext, open_review, resume_review
from app.changes.ops import operation
from app.changes.ops.base import OperationArgs
from app.changes.service import Changes, Decision, ProposalView
from app.core.links import work_item_url
from app.core.settings import Settings
from app.db.models import CustomerRequest, Feedback, FeedbackNeed, Story, Theme
from app.domain.changes import Target
from app.domain.method import MethodRules
from app.domain.vocabulary import Segment
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.overrides.model import Override
from app.prioritization.rules.scoring import ScoringRules
from app.prioritization.rules.triage import TriageRules
from app.prioritization.strategy import get_world
from app.prioritization.views import PlanView, PreviewRequest, PreviewView
from app.retrieval.chunking import Lang, Source
from app.retrieval.feedback_search import FeedbackSearch, SearchHit
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSearch, KnowledgeSection, SectionLink
from app.screens.catalog import CatalogReader, RequestRow, ThemeView, build_themes
from app.screens.feed import AccountRow, CountGroup, Cursor, FeedCount, FeedFilters, FeedRow, SqlFeedReader
from app.screens.feedback import FeedbackReader, FeedbackRow, RequestLink, ThemeLink
from app.screens.requests import RequestDetail, RequestSources, StoryRows, build_request_detail
from app.screens.triage import TriageReader, TriageView, build_triage
from app.seed.world import Module, World
from app.stories.context import StoriesContext
from app.stories.graphs.runner import list_stories, start_story, waiting_story
from app.stories.store import Status, StoryRow
from app.stories.views import StoryOutcome


@dataclass(frozen=True)
class SqlAssistantData:
    """The tools' reads on the live database, through the same readers and builders as the screens."""

    sessions: async_sessionmaker[AsyncSession]
    searcher: FeedbackSearch
    catalog: CatalogReader
    world: World  # the canon: modules, accounts (read once)
    plans: PrioritizationContext  # the plan and its what-if (TV.1, `prioritization.ranking`)
    changes: Changes  # the change log: what became of a removed request (`fates`)
    triage_reader: TriageReader
    feedback_reader: FeedbackReader
    scoring_rules: ScoringRules
    triage_rules: TriageRules
    story_rows: StoryRows
    snapshot: SnapshotCache  # the backlog snapshot Flux reads (Plane, cached a minute)
    knowledge: KnowledgeSearch  # the wiki and the docs, cut into sections
    settings: Settings
    now: Callable[[], datetime]  # the demo clock (rule 13)

    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]:
        return await self.searcher.search(query, theme_id=theme_id, segment=segment, limit=limit)

    def clock(self) -> datetime:
        return self.now()

    async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        return await SqlFeedReader(self.sessions).tally(filters, by)  # Flux's reader, Flux's `count_query`

    async def accounts(self) -> list[AccountRow]:
        return await SqlFeedReader(self.sessions).accounts()

    async def subject_leads(self, filters: FeedFilters) -> SubjectLeads:
        async with self.sessions() as session:
            themes = (await session.execute(subject_themes_query(filters))).tuples().all()
            requests = (await session.execute(subject_requests_query(filters))).tuples().all()
        return SubjectLeads(
            themes=tuple(NamedCount(id=i, label=label, feedback=n) for i, label, n in themes),
            requests=tuple(
                RequestCount(id=i, title=title, kind=str(kind), feedback=n) for i, title, kind, n in requests
            ),
        )

    async def request_accounts(self, request_id: int) -> list[AccountCount]:
        async with self.sessions() as session:
            rows = (await session.execute(request_accounts_query(request_id))).tuples().all()
        return [
            AccountCount.model_validate({"id": i, "name": name, "segment": str(segment), "feedback": n})
            for i, name, segment, n in rows
        ]

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        return await self.knowledge.search(query, source=source, lang=lang, limit=limit)

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        return await self.knowledge.section(section_id)

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        return await self.knowledge.headed(headings, source=source, lang=lang, page_slug=page_slug)

    async def customer_accounts(self) -> list[CustomerAccount]:
        async with self.sessions() as session:
            rows = (await session.execute(accounts_query())).tuples().all()
        return with_canon(rows, self.world.accounts)

    async def account_activity(self, account_id: str) -> AccountActivity:
        async with self.sessions() as session:
            themes = (await session.execute(account_themes_query(account_id))).tuples().all()
            requests = (await session.execute(account_requests_query(account_id))).tuples().all()
            last_at = (await session.execute(last_feedback_query(account_id))).scalar_one()
        return AccountActivity(
            themes=tuple(NamedCount(id=i, label=label, feedback=n) for i, label, n in themes),
            requests=tuple(
                RequestCount(id=i, title=title, kind=str(kind), feedback=n) for i, title, kind, n in requests
            ),
            last_at=last_at,
        )

    def modules(self) -> Sequence[Module]:
        return self.world.modules

    def method_rules(self) -> MethodRules:
        return MethodRules.of(get_world().strategy)  # the canon, read once

    async def themes(self) -> list[ThemeView]:
        band = self.scoring_rules.confidence.neutral_band
        c = self.catalog
        return build_themes(await c.themes(), await c.members(), await c.requests(), self.now(), band)

    async def plan(self, lens: str | None) -> PlanView:
        return await ranking.plan_view(self.plans, lens)

    async def preview(self, request: PreviewRequest) -> PreviewView:
        return await ranking.preview(self.plans, request)

    async def triage(self) -> list[TriageView]:
        reader = self.triage_reader
        return build_triage(await reader.bugs(), await reader.reports(), self.triage_rules, self.now())

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]:
        return await self.feedback_reader.feedback(ids=ids)

    async def feedback_links(self, feedback_id: int) -> tuple[list[ThemeLink], list[RequestLink]]:
        reader = self.feedback_reader
        return await reader.themes_of(feedback_id), await reader.requests_of(feedback_id)

    async def feedback_needs(self, feedback_id: int) -> list[GroundedNeedView]:
        return await grounded_needs(self.sessions, feedback_id)

    async def request_detail(self, request_id: int, lens: str | None) -> RequestDetail | None:
        sources = RequestSources(
            catalog=self.catalog,
            plan=partial(ranking.plan_view, self.plans),  # `ValueError` on an unknown lens
            reports=self.triage_reader,
            thresholds=self.triage_rules,
            stories=self.story_rows,
            cache=self.snapshot,
            settings=self.settings,
        )
        return await build_request_detail(sources, request_id, lens, self.now())

    async def work_item_refs(self, item_ids: Collection[str]) -> dict[str, str]:
        return await snapshot_refs(self.snapshot, item_ids)

    async def backlog(self) -> BacklogIndex | None:
        snapshot = await self.snapshot.within(BACKLOG_WAIT_S)
        if snapshot is None:
            return None
        return BacklogIndex(snapshot, await SqlLinkReader(self.sessions).link_rows())

    def work_item_url(self, ref: str) -> str:
        return work_item_url(ref, self.settings)

    async def known(self, question: str) -> Known:
        # Plane is read only for a question that writes a seed key (« BL-<n> »): no other turn waits on it.
        # The accounts' names are one small query, the modules' the canon in memory.
        snapshot = await self.snapshot.within(PLANE_WAIT_S) if writes_external(question) else None
        known = backlog_known(self.settings.plane_project, snapshot)
        return canon_known(known, await self.accounts(), self.modules())

    async def request_kind(self, request_id: int) -> Literal["feature", "bug"] | None:
        async with self.sessions() as session:
            kind = await session.scalar(select(CustomerRequest.kind).where(CustomerRequest.id == request_id))
        return None if kind is None else ("bug" if str(kind) == "bug" else "feature")

    async def related(self, ref: ObjectRef) -> frozenset[ObjectRef]:
        if ref.type not in ("request", "theme"):
            return frozenset()
        modules = select(FeedbackNeed.module).distinct().where(FeedbackNeed.module.is_not(None))
        async with self.sessions() as session:
            if ref.type == "request":
                theme = await session.scalar(
                    select(CustomerRequest.theme_id).where(CustomerRequest.id == ref.id)
                )
                keys = (await session.scalars(modules.where(FeedbackNeed.request_id == ref.id))).all()
                about = [] if theme is None else [ObjectRef("theme", theme)]
            else:
                in_theme = select(CustomerRequest.id).where(CustomerRequest.theme_id == ref.id)
                keys = (await session.scalars(modules.where(FeedbackNeed.request_id.in_(in_theme)))).all()
                about = []
        return frozenset([*about, *(ObjectRef("module", k) for k in keys if k)])

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        table = {
            "feedback": Feedback.id,
            "request": CustomerRequest.id,
            "theme": Theme.id,
            "story": Story.id,
        }[kind]
        async with self.sessions() as session:
            return await session.scalar(select(table).where(table == ref_id)) is not None

    async def requests(self) -> list[RequestRow]:
        return await self.catalog.requests()  # the Demandes page's reader

    async def need_rows(
        self, *, feedback_ids: Collection[int] = (), request_ids: Collection[int] = ()
    ) -> list[NeedView]:
        async with self.sessions() as session:
            return await need_views(session, feedback_ids=feedback_ids, request_ids=request_ids)

    async def feed_page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        return await SqlFeedReader(self.sessions).page(filters, after, limit)  # Flux's reader, Flux's order

    async def stories(self, status: Status | None) -> list[StoryRow]:
        return await self.story_rows.list_stories(status)

    async def fates(self, refs: Sequence[ObjectRef]) -> dict[ObjectRef, RequestFate]:
        found: dict[ObjectRef, RequestFate] = {}
        for ref in dict.fromkeys(r for r in refs if r.type == "request" and isinstance(r.id, int)):
            fate = await self.changes.fate(Target("request", int(ref.id)))
            if fate is not None:
                into = None if fate.into is None else fate.into.id
                found[ref] = RequestFate(operation=fate.operation, into=into)
        return found


class _StepWatcher(AsyncCallbackHandler):
    """Tells the chat which step of the stories graph runs (« Rédaction de la story : estimation »)."""

    run_inline = True

    def __init__(self, on_step: OnStep) -> None:
        super().__init__()
        self._on_step = on_step

    async def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: Any,
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        node = (metadata or {}).get("langgraph_node")
        if node is not None and kwargs.get("name") == node:
            await self._on_step(str(node))


# Drafts in flight, by request: kept from the garbage collector, and joined by a second ask (module-wide: the
# API builds one `StoriesDrafts` per request).
_drafting: dict[int, asyncio.Task[StoryOutcome]] = {}


def _forget(request_id: int, task: "asyncio.Task[StoryOutcome]") -> None:
    """Drops a finished draft from `_drafting`, unless a newer one for the request replaced it."""
    if _drafting.get(request_id) is task:
        del _drafting[request_id]


class StoriesDrafts:
    """`StoryDrafts` on the stories graph itself.

    A draft runs as its own task, created in an empty context: the stories graph then starts as a root
    graph with its own thread and checkpointer, not as a subgraph of the chat's graph (LangGraph would
    otherwise read the chat's run config from the context, and the story's `interrupt()` would pause the chat
    turn). The chat awaits it through `asyncio.shield`: stopping the turn leaves the draft running to the PO's
    review.
    """

    def __init__(self, context: StoriesContext) -> None:
        self._context = context

    async def waiting_for(self, request_id: int) -> StoryCard | None:
        """The newest draft of this request paused at the PO's review, if any."""
        for item in await list_stories(self._context, "draft"):  # newest first
            if item.request_id == request_id and item.waiting:
                return await self.card(item.story_id)
        return None

    async def draft(self, request_id: int, on_step: OnStep) -> StoryCard:
        """Joins a draft of this request still in flight (a stopped turn's, asked again) rather than start a
        second story; otherwise starts one."""
        loop = asyncio.get_running_loop()
        task = _drafting.get(request_id)
        if task is None or task.done() or task.get_loop() is not loop:
            run = start_story(self._context, request_id, watchers=[_StepWatcher(on_step)])
            task = loop.create_task(run, context=contextvars.Context())
            _drafting[request_id] = task
            task.add_done_callback(partial(_forget, request_id))
        outcome = await asyncio.shield(task)
        card = await self.card(outcome.story_id)
        if card is None:  # pragma: no cover  (the row was just written)
            raise ToolError("la story rédigée est introuvable")
        return card

    async def card(self, story_id: int) -> StoryCard | None:
        """Where the story stands, read from its record and its graph; None: no such story."""
        try:
            record, waiting = await waiting_story(self._context, story_id)
        except LookupError:
            return None
        invest = record.invest
        return StoryCard(
            story_id=record.id,
            request_id=record.request_id,
            status=record.status,
            waiting=waiting,
            title=record.story.title,
            persona_id=record.story.persona_id,
            evidence_ids=tuple(int(i) for i in record.story.evidence_ids),
            points=record.points,
            invest_passed=getattr(invest, "passed", None),
            plane_issue_id=record.plane_issue_id,
        )


class ChatProposals:
    """`Proposals` on the service and the `changes` graph. The graph runs as its own task in an empty
    context: it starts as a root graph with its own thread (`proposal-<id>`), never as a subgraph of the
    chat's turn, whose run config LangGraph would otherwise read from the context (and whose turn the
    proposal's `interrupt()` would pause). The same reason as `StoriesDrafts`."""

    def __init__(self, context: ChangesContext) -> None:
        self._context = context

    @property
    def _changes(self) -> Changes:
        return self._context.changes

    async def propose_rename(self, target: Target, title: str, thread_id: str | None) -> ProposalView:
        """Writes the proposal row, then opens its review graph, detached, up to its `interrupt()`."""
        view = await self._changes.propose_rename(target, title, thread_id=thread_id)
        return await _detached(open_review(self._context, view.id))

    async def propose(self, args: OperationArgs, thread_id: str | None) -> ProposalView:
        """Any other operation's proposal row, then its review graph, the same way."""
        view = await self._changes.propose(args, thread_id=thread_id)
        return await _detached(open_review(self._context, view.id))

    async def propose_priority(
        self, request_id: int, override: Override, thread_id: str | None
    ) -> ProposalView:
        """A `reprioritize` proposal: its Args are read from the operations' registry by name (V3's module,
        `app/changes/ops/reprioritize.py`), with the shape V3 pinned."""
        try:
            args_type = operation("reprioritize").Args
        except KeyError as e:  # pragma: no cover  (only before V3's operation is merged)
            raise ToolError("la repriorisation n'est pas encore disponible") from e
        args = args_type.model_validate(
            {"operation": "reprioritize", "request": request_id, "override": override.model_dump()}
        )
        return await self.propose(args, thread_id)

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        """The thread's latest proposals, newest first."""
        return await self._changes.in_thread(thread_id, limit)

    async def decide(self, proposal_id: int, decision: Decision) -> ProposalView:
        """Resumes the proposal's review graph, detached, with the PO's decision."""
        return await _detached(resume_review(self._context, proposal_id, decision))


async def _detached[T](work: Coroutine[Any, Any, T]) -> T:
    """Runs `work` in an empty context; a stopped chat turn does not cancel it (`shield`)."""
    task = asyncio.get_running_loop().create_task(work, context=contextvars.Context())
    return await asyncio.shield(task)
