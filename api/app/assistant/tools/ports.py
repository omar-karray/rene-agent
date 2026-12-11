"""Declares the ports the tools read and write through, and the value objects they return.

The live adapters are in `tools/live.py`; the tests pass fakes.
"""

from collections.abc import Awaitable, Callable, Collection, Sequence
from datetime import datetime
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from app.analysis.grounding.views import GroundedNeedView
from app.analysis.views import NeedView
from app.assistant.refs import Known, ObjectRef, RecordType
from app.backlog.links import BacklogIndex
from app.changes.ops.base import OperationArgs
from app.changes.service import Decision, ProposalView
from app.domain.changes import Target
from app.domain.method import MethodRules
from app.domain.vocabulary import Segment
from app.prioritization.overrides.model import Override
from app.prioritization.views import PlanView, PreviewRequest, PreviewView
from app.retrieval.chunking import Lang, Source
from app.retrieval.feedback_search import SearchHit
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSection, SectionLink
from app.screens.catalog import RequestRow, ThemeView
from app.screens.feed import AccountRow, CountGroup, Cursor, FeedCount, FeedFilters, FeedRow
from app.screens.feedback import FeedbackRow, RequestLink, ThemeLink
from app.screens.requests import RequestDetail
from app.screens.triage import TriageView
from app.seed.world import Module
from app.stories.store import Status, StoryRow


class AssistantData(Protocol):
    """Everything the read tools read, each through the reader or builder the matching screen uses."""

    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]:
        """The feedback nearest the query by meaning (pgvector cosine), best first."""
        ...

    async def themes(self) -> list[ThemeView]:
        """The themes as the Thèmes page lists them."""
        ...

    async def plan(self, lens: str | None) -> PlanView:
        """The plan as the Priorisation screen reads it (`prioritization.ranking.plan_view`, TV.1): the
        horizon, the cut line « prochain sprint », the features lane in plan order with their RICE rank, the
        bugs lane, what is not ranked and why. `ValueError` on an unknown lens."""
        ...

    async def preview(self, request: PreviewRequest) -> PreviewView:
        """A what-if over the plan (`prioritization.ranking.preview`): the moves hypothetical overrides would
        make, computed by code, never saved. `ValueError` on an unknown lens or a horizon out of range."""
        ...

    async def triage(self) -> list[TriageView]:
        """The bug triage as its page lists it."""
        ...

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]:
        """These feedback as their sheet reads them; an unknown id is missing."""
        ...

    async def feedback_links(self, feedback_id: int) -> tuple[list[ThemeLink], list[RequestLink]]:
        """The themes and the requests a feedback belongs to, as its sheet lists them."""
        ...

    async def feedback_needs(self, feedback_id: int) -> list[GroundedNeedView]:
        """A feedback's needs in reading order, each with its grounding against the wiki (ADR-059)."""
        ...

    async def request_detail(self, request_id: int, lens: str | None) -> RequestDetail | None:
        """The request as its page reads it (`GET /requests/{id}`); None: no such request. `ValueError` on an
        unknown lens."""
        ...

    async def work_item_refs(self, item_ids: Collection[str]) -> dict[str, str]:
        """The Plane references (CAD-12) of these work items, by Plane id, from the backlog snapshot; an item
        the snapshot does not hold (Plane down, pushed after the snapshot) is missing."""
        ...

    async def backlog(self) -> BacklogIndex | None:
        """The Plane backlog as Flux reads it: the snapshot (cached a minute) joined with the feedback behind
        each work item; None: Plane could not be read in time."""
        ...

    def work_item_url(self, ref: str) -> str:
        """The page of the work item `ref` (CAD-17) in Plane (`core.links.work_item_url`)."""
        ...

    async def known(self, question: str) -> Known:
        """What code knows beyond the grammar for this question (`refs.Known`): Plane's project key; the
        seed's external ids (« BL-11 ») when the question writes one, read from the backlog snapshot; the
        accounts' and the modules' names (`readers/canon.canon_known`), never waiting on Plane."""
        ...

    async def request_kind(self, request_id: int) -> Literal["feature", "bug"] | None:
        """Whether the request is a feature or a bug; None: no such request."""
        ...

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        """Whether the record exists: the PO's selection is checked before the model hears of it."""
        ...

    async def related(self, ref: ObjectRef) -> frozenset[ObjectRef]:
        """What an object is about, by code (ADR-091, owner rule A): a request's theme and the modules its
        needs name; a theme's modules (its requests' needs'); nothing for another type. `prepare` reads the
        screen's object beside a named one when one is about the other."""
        ...

    def clock(self) -> datetime:
        """The demo clock (rule 13): « the last N days » of a count start from it, as on Flux."""
        ...

    async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        """Feedback counted by SQL under Flux's own conditions (`screens.feed`), split by `by` when given."""
        ...

    async def accounts(self) -> list[AccountRow]:
        """The customer companies (ACC-05, name, segment): what a count's `account` is resolved against."""
        ...

    async def subject_leads(self, filters: FeedFilters) -> "SubjectLeads":
        """The themes and requests holding the most feedback that pass `filters` (a count by subject's
        leads), the largest first."""
        ...

    async def request_accounts(self, request_id: int) -> list["AccountCount"]:
        """The accounts behind a request's evidence, the most feedback first (ties by key), all of them: the
        number `RequestDetail.accounts` counts."""
        ...

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        """The sections of one public site and one language nearest the query, best first (the knowledge
        index, cosine: ADR-052); empty when that part of the index holds nothing."""
        ...

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        """One section of the knowledge index, whole, with its page's headings; None: no such section."""
        ...

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        """The sections whose heading is exactly one of `headings` (on `page_slug` only, when given), René's
        leave-outs applied: a method topic's section, a module's limits, cited without being read."""
        ...

    async def customer_accounts(self) -> list["CustomerAccount"]:
        """Every customer company with its plan, seats, MRR and the canon's health; no contact."""
        ...

    async def account_activity(self, account_id: str) -> "AccountActivity":
        """The themes and requests an account's feedback sit in, and its newest feedback."""
        ...

    def modules(self) -> Sequence[Module]:
        """The product's modules as the canon lists them (`seed/world/product.yaml`)."""
        ...

    def method_rules(self) -> MethodRules:
        """The PO's policy René's method reads (`strategy.yaml`: scoring, triage, lenses, capacity), for
        `get_method`: the same file the ranking and the triage read."""
        ...

    # The v2 tools list what the screens list, through the screens' own readers.

    async def requests(self) -> list[RequestRow]:
        """Every request as the Demandes page lists it (`screens.catalog`): title, kind, status, theme."""
        ...

    async def need_rows(
        self, *, feedback_ids: Collection[int] = (), request_ids: Collection[int] = ()
    ) -> list[NeedView]:
        """The needs of these feedback, or placed in these requests (analysis v2, `need_views`), by
        feedback then position, each with its quotes, its request and its grounding."""
        ...

    async def feed_page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        """One page of Flux (`screens.feed`: newest first, Flux's own conditions and cursor)."""
        ...

    async def stories(self, status: Status | None) -> list[StoryRow]:
        """The stories, newest first, as the Stories page lists them."""
        ...

    async def fates(self, refs: Sequence[ObjectRef]) -> dict[ObjectRef, "RequestFate"]:
        """What became of the requests among `refs` that no longer exist, read from the change log
        (`changes.service.Changes.fate`, ADR-065): merged into another (followed to the one that holds its
        needs now), or set aside by the PO (« Pas une demande »). A request that exists, or that the log says
        nothing of, is absent."""
        ...


class RequestFate(BaseModel):
    """What became of a request that no longer exists, as the change log tells it (the web's « fusionnée dans
    REQ-<n> » page): `merge` with the request that holds its needs now, or `delete` (« Pas une demande »)."""

    model_config = ConfigDict(frozen=True)

    operation: Literal["merge", "delete"]
    into: int | None = None  # merged: the request that holds its needs now


class CustomerAccount(AccountRow):
    """A customer company as René's chat shows it: René's `account` row (key, name, segment, plan, seats,
    MRR) and, from the canon, its health, industry, city and first month as a customer. None: an account the
    canon does not hold. No person, no e-mail domain: the canon's `contacts` are never read."""

    plan: str
    seats: int
    mrr_eur: int
    health: Literal["vert", "orange", "rouge"] | None = None
    industry: str | None = None
    city: str | None = None
    since: str | None = None  # « 2023-09 »


class NamedCount(BaseModel):
    """A theme an account's feedback sits in, and how many of them (SQL `count`)."""

    model_config = ConfigDict(frozen=True)

    id: int
    label: str
    feedback: int


class RequestCount(BaseModel):
    """A request an account's feedback supports (its evidence), and how many of them (SQL `count`)."""

    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    kind: str
    feedback: int


class AccountActivity(BaseModel):
    """An account's feedback by code: its themes and requests, the largest first, and its newest date."""

    model_config = ConfigDict(frozen=True)

    themes: tuple[NamedCount, ...] = ()
    requests: tuple[RequestCount, ...] = ()
    last_at: datetime | None = None


class AccountCount(AccountRow):
    """An account behind a request's evidence, and how many of its feedback are evidence (SQL `count`)."""

    feedback: int


class SubjectLeads(BaseModel):
    """Where the feedback a word count matched sit: the themes and requests holding most of them, each with
    how many (SQL `count`), so a model reads the subject's themes rather than guess one."""

    model_config = ConfigDict(frozen=True)

    themes: tuple[NamedCount, ...] = ()
    requests: tuple[RequestCount, ...] = ()


class StoryCard(BaseModel):
    """Where a story stands, for the model and for the chat's approval card."""

    model_config = ConfigDict(frozen=True)

    story_id: int
    request_id: int
    status: Status
    waiting: bool  # paused at the PO's review: the card offers to decide
    title: str
    persona_id: str
    evidence_ids: tuple[int, ...]
    points: int | None
    invest_passed: bool | None
    plane_issue_id: str | None = None


OnStep = Callable[[str], Awaitable[None]]  # told the name of each stories-graph step as it starts


class StoryDrafts(Protocol):
    """The stories graph as `draft_story` reaches it. A request may hold several stories (ADR-114)."""

    async def waiting(self, request_id: int) -> list[StoryCard]:
        """The request's drafts still waiting for the PO, newest first (no model call)."""
        ...

    async def draft(self, request_id: int, on_step: OnStep, *, another: bool = False) -> StoryCard:
        """Draft a story (model calls); it waits for the PO's review. `on_step(node)` follows the steps. A
        waiting draft of the request is handed back instead, unless `another` asks for a new one beside it."""
        ...

    async def card(self, story_id: int) -> StoryCard | None:
        """Where the story stands; None: no such story, or the PO deleted it."""
        ...


class Proposals(Protocol):
    """René's proposals to change the analysis (ADR-063, ADR-065), as the chat reaches them: written by code,
    decided by the PO only. There is no « apply » here for a tool: `decide` serves the PO's typed « oui »
    (D2), which `prepare` reads by code before any model call."""

    async def propose_rename(self, target: Target, title: str, thread_id: str | None) -> ProposalView:
        """Writes a waiting proposal and opens its graph (paused at its `interrupt()`). Raises
        `TargetNotFound`, `TitleRefused`."""
        ...

    async def propose(self, args: OperationArgs, thread_id: str | None) -> ProposalView:
        """Any other operation's proposal (merge, move, delete, reprioritize), the same way: the row, then its
        graph up to the `interrupt()`. Raises `TargetNotFound`, `OperationRefused` (with the reason)."""
        ...

    async def propose_priority(
        self, request_id: int, override: Override, thread_id: str | None
    ) -> ProposalView:
        """A `reprioritize` proposal (TV.1): the request's whole override state as the PO would have it, its
        Args `{"operation": "reprioritize", "request": <id>, "override": Override}` (V3's operation); the same
        way as `propose`."""
        ...

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        """The thread's latest proposals, newest first."""
        ...

    async def decide(self, proposal_id: int, decision: Decision) -> ProposalView:
        """Resumes the proposal's graph with the PO's decision (`changes/graph.resume_review`)."""
        ...
