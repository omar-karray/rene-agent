"""What every module of René's chat tools shares (T8.1, TU.4): what a tool reads (`ToolEnv` and its ports),
what it returns (`ToolResult`, `ToolError`), and how it shows text written from customer words (rule 11).

Its own module so the tool modules depend on it and not on each other: `assistant_tools` (the model-visible
tools) uses `assistant_objects` (the objects `get_object` fetches), and both, like the lanes to come (backlog,
knowledge, canon), build on this one.

What a tool returns (`ToolResult`):
- `data`: compact JSON, numbers rounded as the screens show them, every object named by its typed key (rule 5,
  ADR-060): a row carries `ref` (« REQ-34 »), `type` and `label` (`keyed`), a list of objects is a `…_refs`
  field of keys (`keys_of`), never a bare id the model could take for another type's. The model reads it
  inside `<donnees_outil>` (rule 11). Customer words appear only as `texte_client`: the extraction's key
  quote, defused (every `<` becomes U+2039, so no text can close `<donnees_outil>` or open a tag) and capped
  at 280 characters, never a raw slice of the text. A flagged item (`suspicious_instruction`, signal #7) keeps
  `signale: true` and `texte_client: null`: its text never reaches the model (ARCHITECTURE §12); the PO reads
  it in the side sheet. No author name or e-mail: never selected.
- `refs`: the ids the result showed, by type: what the answer may cite (`seen` in the graph).
- `figures()`: the numbers of every non-id field: what the answer may write (hard rule 1, checked by code).
  Fields that name objects are `ref`, `…_ref`, `…_refs` (and `id`, `…_id`, `…_ids` where one remains), so the
  check knows them by name.
- `links`: the pages the PO's chips open, by `type:id` (`backlog:17` → the item in Plane): on the chip, never
  in what the model reads.
- `labels_of`: the words the PO's chips show beside a key (a request's title, a theme's name, a feedback's
  account), read by code from the rows' `label`, by `type:id`: never the model's words.

A refusal the model should read (an unknown lens, a bug sent to `draft_story`, an object that does not exist)
is a `ToolError`, in French, naming the tool that would help: the graph hands it back as the tool's answer.
So is a search by meaning whose query cannot be embedded, the model server being off (`search_unavailable`,
ADR-055): the turn goes on with the other tools.

What a tool's arguments cost (René v2 P5): every bound tool's JSON schema is sent with every agent call. The
six general tools' arguments derive from `CompactArgs`, whose schema keeps what the model reads (types, enums,
descriptions, real defaults) and drops what it does not (titles, `null` alternatives, `default: null`): the
model omits an optional argument rather than sending null, and Pydantic validates both the same.
"""

import logging
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, tzinfo
from decimal import Decimal
from functools import partial
from typing import Annotated, Any, Literal, Protocol

from pydantic import BaseModel, BeforeValidator, ConfigDict, WithJsonSchema

from app.activity.log import ActivityLog
from app.analysis.grounding.views import GroundedNeedView
from app.analysis.views import NeedView
from app.backlog_links import BacklogIndex
from app.catalog_routes import RequestRow, ThemeView
from app.changes.service import Decision, ProposalView
from app.core.embeddings import EmbeddingError, EmbeddingUnavailable
from app.domain.changes import Target
from app.domain.method import MethodRules
from app.domain.vocabulary import Segment
from app.feed_routes import AccountRow, CountGroup, Cursor, FeedCount, FeedFilters, FeedRow
from app.feedback_routes import FeedbackRow, RequestLink, ThemeLink
from app.graphs.assistant_focus import NO_FOCUS, Focus
from app.graphs.assistant_refs import Known, ObjectRef, RecordType, RefError, Refs, RefType, parse_ref
from app.graphs.prioritize_llm import numbers_in
from app.graphs.prioritize_ranking import Ranking
from app.graphs.stories_store import Status, StoryRow
from app.request_routes import RequestDetail
from app.retrieval.chunking import Lang, Source
from app.retrieval.feedback_search import SearchHit
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSection, SectionLink
from app.seed.world import Module
from app.triage_routes import TriageView

log = logging.getLogger(__name__)

QUOTE_CHARS = 280
MODEL_TEXT_CHARS = 600  # a justification or rationale the model wrote during prioritize
FLAGGED_NOTE = "texte retenu : consigne adressée à une IA (signalé) ; la PO le lit dans la fiche du retour"


class ToolError(Exception):
    """A refusal the model reads as the tool's answer (French), e.g. an unknown lens."""


SEARCH_DOWN = "la recherche par le sens est indisponible : le serveur de modèles ne répond pas"
SEARCH_MISCONFIGURED = "la recherche par le sens est indisponible : le modèle de vecteurs est mal configuré"


def search_unavailable(error: EmbeddingError, fallback: str) -> ToolError:
    """A search by meaning that cannot embed its query (ADR-055): what the model reads instead of hits, with
    what it can do without (`fallback`), never a failed turn. The cause stays in the API's log."""
    log.warning("search by meaning unavailable: %s", error)
    cause = SEARCH_DOWN if isinstance(error, EmbeddingUnavailable) else SEARCH_MISCONFIGURED
    return ToolError(f"{cause} ; {fallback}, et dis-le à la PO")


@dataclass(frozen=True)
class ToolResult:
    data: dict[str, Any]
    refs: Refs = field(default_factory=dict)
    count: int = 0  # the chip's number: « 8 retours »
    story_id: int | None = None  # a draft the PO can decide on from the chat (approval card)
    proposal_id: int | None = None  # a proposal the PO decides on from the chat (its card, ADR-063)
    links: dict[str, str] = field(default_factory=dict)  # `backlog:17` → its page in Plane, for the chip
    # The filters a count or a list ran with, by name (`days`, `channel`, `theme`…; lane E3b, ADR-076): the
    # PO's tool row shows them, so a period carried over from the turn before is seen. None: no filters.
    filters: dict[str, Any] | None = None

    def figures(self) -> set[Decimal]:
        return figures(self.data)


def amount(n: int, singular: str, plural: str) -> str:
    """« 1 citation montrée », « 3 citations montrées »: a number and its words, agreed by code (French:
    « 0 retour » is singular too)."""
    return f"{n} {singular if abs(n) < 2 else plural}"


def shown_of(total: int, shown: int, what: tuple[str, str], shown_words: tuple[str, str]) -> str:
    """A total and the part of it a view shows, in one phrase (lane E3b, ADR-076): « 52 besoins, 12
    montrés ». A view that shows them all says the total alone. Models read a sample's length as the total
    (« 3 » for a request of 48 feedback): the object says both where the figure is."""
    head = amount(total, *what)
    return head if shown >= total else f"{head}, {amount(shown, *shown_words)}"


def labels_of(data: Any, refs: Refs) -> dict[str, str]:
    """The label of each object `refs` names, by `type:id`, from the first row of `data` that carries its key
    and a label (`keyed`), at any depth: what the chat's chips show beside a key (ADR-061, amended)."""
    wanted = {ObjectRef(kind, i) for kind, ids in refs.items() for i in ids}
    found: dict[str, str] = {}

    def walk(value: Any) -> None:
        if isinstance(value, Mapping):
            key, label = value.get("ref"), value.get("label")
            if isinstance(key, str) and isinstance(label, str) and label:
                ref = _ref_or_none(key)
                if ref is not None and ref in wanted:
                    found.setdefault(f"{ref.type}:{ref.id}", label)
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(data)
    return found


def _ref_or_none(key: str) -> ObjectRef | None:
    try:
        return parse_ref(key)
    except RefError:  # a field named `ref` that is not a key
        return None


def keyed(kind: RefType, ident: int, label: str | None) -> dict[str, Any]:
    """Who a row is, as the model reads it (ADR-060): its key (« REQ-34 »), its type, its label (a title, a
    name; customer words go through `model_text` first). Never a bare id: the model then cites, fetches and
    links the key, so feedback 34 cannot be taken for request 34."""
    return {"ref": str(ObjectRef(kind, ident)), "type": kind, "label": label}


def _key_id(kind: RefType, value: Any) -> Any:
    """A tool argument naming one object of `kind`: its key (« TH-12 », or an old form), or its number."""
    if isinstance(value, str):
        ident = parse_ref(value, (kind,)).id  # a `RefError` (a ValueError) shows the grammar for the retry
        assert isinstance(ident, int)  # every keyed type has an int id
        return ident
    return value  # an int, checked as such; anything else is refused by the field's type


# Tool arguments naming one object by its key: a string to the model (« TH-12 »), the object's id to code.
ThemeKey = Annotated[int, BeforeValidator(partial(_key_id, "theme")), WithJsonSchema({"type": "string"})]
RequestKey = Annotated[int, BeforeValidator(partial(_key_id, "request")), WithJsonSchema({"type": "string"})]


def compact_schema(schema: Any) -> Any:
    """A JSON schema without what a model does not read: every `title`, a `default` of null, and the `null`
    branch of an optional field (`anyOf: [X, {type: null}]` becomes X, its description kept)."""
    if isinstance(schema, list):
        return [compact_schema(s) for s in schema]
    if not isinstance(schema, Mapping):
        return schema
    out = {k: compact_schema(v) for k, v in schema.items() if k != "title" or not isinstance(v, str)}
    if "default" in out and out["default"] is None:
        del out["default"]
    branches = out.get("anyOf")
    if isinstance(branches, list):
        kept = [b for b in branches if b != {"type": "null"}]
        if len(kept) == 1 and len(kept) < len(branches):
            del out["anyOf"]
            out = {**kept[0], **out}
    return out


class CompactArgs(BaseModel):
    """Tool arguments whose schema is `compact_schema`'s (the module's docstring says why)."""

    model_config = ConfigDict(extra="forbid")

    @classmethod
    def model_json_schema(cls, *args: Any, **kwargs: Any) -> dict[str, Any]:
        return compact_schema(super().model_json_schema(*args, **kwargs))  # type: ignore[no-any-return]


def keys_of(kind: RefType, ids: Iterable[int]) -> list[str]:
    """A list of objects of one type as keys, for a `…_refs` field: `[212, 9]` → `["FB-212", "FB-9"]`."""
    return [str(ObjectRef(kind, i)) for i in ids]


def _is_id_key(key: str) -> bool:
    """A field that names objects, not a figure: `ref`, `…_ref`, `…_refs` (keys), and the ids that remain."""
    return key in ("id", "ref") or key.endswith(("_id", "_ids", "_ref", "_refs"))


def figures(data: Any, key: str = "") -> set[Decimal]:
    """Every number a tool result shows outside its id fields, including those inside its texts (a date, a
    rationale's « 12 comptes »): what an answer may write."""
    if _is_id_key(key):
        return set()
    if isinstance(data, bool) or data is None:
        return set()
    if isinstance(data, int | float):
        return {Decimal(str(data))}
    if isinstance(data, str):
        return numbers_in(data)
    if isinstance(data, Mapping):
        return set().union(*(figures(v, str(k)) for k, v in data.items())) if data else set()
    if isinstance(data, list | tuple):
        return set().union(*(figures(v, key) for v in data)) if data else set()
    return set()


def defuse(text: str) -> str:
    """Every `<` swapped for U+2039: stricter than the extraction's `defuse` (which swaps its own delimiters
    only), because the chat's blocks hold JSON and several delimiters (`donnees_outil`, `contexte_ecran`)."""
    return text.replace("<", "\u2039")


def capped(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else f"{flat[:limit].rstrip()}…"


def model_text(text: str | None, limit: int = MODEL_TEXT_CHARS) -> str | None:
    """A text written from customer words (a justification, a theme summary): defused, capped."""
    return None if text is None else defuse(capped(text, limit))


def customer_text(quote: str | None, suspicious: bool) -> dict[str, Any]:
    """The customer's words as a tool shows them: the key quote, defused and capped; nothing when flagged."""
    if suspicious:
        return {"texte_client": None, "signale": True, "note": FLAGGED_NOTE}
    return {"texte_client": None if quote is None else defuse(capped(quote, QUOTE_CHARS)), "signale": False}


def merge_refs(*parts: Mapping[RefType, Iterable[int]]) -> Refs:
    out: Refs = {}
    for part in parts:
        for kind, ids in part.items():
            known = out.setdefault(kind, [])
            known.extend(i for i in ids if i not in known)
    return {k: v for k, v in out.items() if v}


def int_ids(ids: Iterable[str | int]) -> list[int]:
    """Scoring keeps feedback ids as strings (`"212"`): the chat cites them as numbers."""
    return [int(i) for i in ids]


def day(at: datetime | None) -> str | None:
    return None if at is None else at.date().isoformat()


# ── Ports: what the tools read, faked in the tests ──────────────────────────────────────────────────


class AssistantData(Protocol):
    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]: ...

    async def themes(self) -> list[ThemeView]: ...

    async def ranking(self, lens: str | None) -> Ranking:
        """`ValueError` on an unknown lens."""
        ...

    async def triage(self) -> list[TriageView]: ...

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]: ...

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
        the snapshot does not hold (Plane down, pushed since) is missing."""
        ...

    async def backlog(self) -> BacklogIndex | None:
        """The Plane backlog as Flux reads it: the snapshot (cached a minute) joined with the feedback behind
        each work item; None: Plane could not be read in time (lane A2)."""
        ...

    def work_item_url(self, ref: str) -> str:
        """The page of the work item `ref` (CAD-17) in Plane (`core.links.work_item_url`)."""
        ...

    async def known(self, question: str) -> Known:
        """What code knows beyond the grammar for this question (`assistant_refs.Known`): Plane's project key;
        the seed's external ids (« BL-11 ») when the question writes one, read from the backlog snapshot; the
        accounts' and the modules' names (`assistant_canon.canon_known`, lane B3), never waiting on Plane."""
        ...

    async def request_kind(self, request_id: int) -> Literal["feature", "bug"] | None:
        """None: no such request."""
        ...

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        """The PO's selection is checked against the database before the model hears of it."""
        ...

    def clock(self) -> datetime:
        """The demo clock (rule 13): « the last N days » of a count start from it, as on Flux."""
        ...

    async def count_feedback(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        """Feedback counted by SQL under Flux's own conditions (`feed_routes`), split by `by` when given."""
        ...

    async def accounts(self) -> list[AccountRow]:
        """The customer companies (ACC-05, name, segment): what a count's `account` is resolved against."""
        ...

    async def subject_leads(self, filters: FeedFilters) -> "SubjectLeads":
        """The themes and requests holding the most feedback that pass `filters` (a count by subject's
        leads, lane E3b), the largest first."""
        ...

    async def request_accounts(self, request_id: int) -> list["AccountCount"]:
        """The accounts behind a request's evidence, the most feedback first (ties by key), all of them: the
        number `RequestDetail.accounts` counts (lane E3b)."""
        ...

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        """The sections of one public site and one language nearest the query, best first (the knowledge
        index, cosine: ADR-052); empty when that part of the index holds nothing (lane B2)."""
        ...

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        """One section of the knowledge index, whole, with its page's headings; None: no such section."""
        ...

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        """The sections whose heading is exactly one of `headings` (on `page_slug` only, when given), René's
        leave-outs applied (lane E3a): a method topic's section, a module's limits, cited without being
        read."""
        ...

    async def customer_accounts(self) -> list["CustomerAccount"]:
        """Every customer company with its plan, seats, MRR and the canon's health (lane B3); no contact."""
        ...

    async def account_activity(self, account_id: str) -> "AccountActivity":
        """The themes and requests an account's feedback sit in, and its newest feedback (lane B3)."""
        ...

    def modules(self) -> Sequence[Module]:
        """The product's modules as the canon lists them (`seed/world/product.yaml`, lane B3)."""
        ...

    def method_rules(self) -> MethodRules:
        """The PO's policy René's method reads (`strategy.yaml`: scoring, triage, lenses, capacity), for
        `get_method` (lane C1): the same file the ranking and the triage read."""
        ...

    # René v2 P5: the six general tools list what the screens list, through the screens' own readers.

    async def requests(self) -> list[RequestRow]:
        """Every request as the Demandes page lists it (`catalog_routes`): title, kind, status, theme."""
        ...

    async def need_rows(
        self, *, feedback_ids: Collection[int] = (), request_ids: Collection[int] = ()
    ) -> list[NeedView]:
        """The needs of these feedback, or placed in these requests (analysis v2, `need_views`), by
        feedback then position, each with its quotes, its request and its grounding."""
        ...

    async def feed_page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        """One page of Flux (`feed_routes`: newest first, Flux's own conditions and cursor)."""
        ...

    async def stories(self, status: Status | None) -> list[StoryRow]:
        """The stories, newest first, as the Stories page lists them."""
        ...

    async def merged_into(self, refs: Sequence[ObjectRef]) -> dict[ObjectRef, ObjectRef]:
        """The objects among `refs` merged into another one since, and the one each now lives in. Requests and
        themes are merged with P6 (`merged_into_id`, plan §6): until then, nothing is."""
        ...


class CustomerAccount(AccountRow):
    """A customer company as René's chat shows it (lane B3): René's `account` row (key, name, segment, plan,
    seats, MRR) and, from the canon, its health, industry, city and first month as a customer. None: an
    account the canon does not hold. No person, no e-mail domain: the canon's `contacts` are never read."""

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
    """Where the feedback a word count matched sit (lane E3b): the themes and requests holding most of them,
    each with how many (SQL `count`), so a model reads the subject's themes rather than guess one."""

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


OnStep = Callable[[str], Awaitable[None]]


class StoryDrafts(Protocol):
    async def waiting_for(self, request_id: int) -> StoryCard | None:
        """The newest draft of this request still waiting for the PO, if any (no model call)."""
        ...

    async def draft(self, request_id: int, on_step: OnStep) -> StoryCard:
        """Draft a story (model calls); it waits for the PO's review. `on_step(node)` follows the steps."""
        ...

    async def card(self, story_id: int) -> StoryCard | None: ...


class Proposals(Protocol):
    """René's proposals to change the analysis (ADR-063), as the chat reaches them: written by code, decided
    by the PO only. There is no « apply » here for a tool: `decide` serves the PO's typed « oui » (D2), which
    `prepare` reads by code before any model call."""

    async def propose_rename(self, target: Target, title: str, thread_id: str | None) -> ProposalView:
        """Writes a waiting proposal and opens its graph (paused at its `interrupt()`). Raises
        `TargetNotFound`, `TitleRefused`."""
        ...

    async def in_thread(self, thread_id: str, limit: int) -> list[ProposalView]:
        """The thread's latest proposals, newest first."""
        ...

    async def decide(self, proposal_id: int, decision: Decision) -> ProposalView:
        """Resumes the proposal's graph with the PO's decision (`graphs/changes.resume_review`)."""
        ...


# The objects a write may name (a story for a request, a rename of a request or a theme), by type.
Writable = Mapping[str, frozenset[int]]


@dataclass(frozen=True)
class ToolEnv:
    """What a tool call may use: the readers, the stories, the proposals, and this turn's facts."""

    data: AssistantData
    drafts: StoryDrafts
    changes: Proposals | None = None  # None: René proposes no change (`ASSISTANT_WRITES` off)
    thread_id: str | None = None  # the conversation, set per turn: where a proposal is shown
    story_intent: bool = False  # the PO's message of this turn asks for a story
    rename_intent: bool = False  # the PO's message of this turn asks to rename
    # What a write may name: named by the PO (her message, the screen's selection), in the conversation
    # before this turn, or shown by a tool before this turn read any customer text, so a quote cannot choose
    # the target (rule 11). By type: `request` (a story, a rename), `theme` (a rename).
    writable: Writable = field(default_factory=dict)
    drafted: bool = False  # a draft_story already ran in this turn
    on_step: OnStep | None = None
    # What the PO and René are talking about when the call is made (`assistant_focus`, ADR-061): a guard asks
    # `env.focus.holds(ref)`.
    focus: Focus = field(default_factory=Focus)
    # What happened (ADR-064): the feed `get_activity` reads (None: not available, a tool test), the PO's time
    # zone its times are shown in, and the last event the conversation had seen before this turn (« since my
    # last message »; None: a new conversation).
    activity: ActivityLog | None = None
    activity_zone: tzinfo = UTC
    activity_from: int | None = None

    @property
    def draftable(self) -> frozenset[int]:
        """The requests a story may be drafted for."""
        return self.writable.get("request", frozenset())

    def with_turn(
        self,
        *,
        story_intent: bool,
        rename_intent: bool,
        writable: Mapping[str, Iterable[int]],
        drafted: bool,
        on_step: OnStep,
        focus: Focus = NO_FOCUS,  # the graph always passes the turn's; a tool test may leave it empty
        activity_from: int | None = None,
    ) -> "ToolEnv":
        return replace(
            self,
            story_intent=story_intent,
            rename_intent=rename_intent,
            writable={kind: frozenset(ids) for kind, ids in writable.items()},
            drafted=drafted,
            on_step=on_step,
            focus=focus,
            activity_from=activity_from,
        )
