"""In-memory stand-ins for analysis v2's stores and model (offline, hard rule 7): the SQL stores' semantics,
for the graph tests of every stage. The theme fake reads the request fake's requests and needs, so a pipeline
test sees the requests stage's output grouped into themes; the grounding stage reads the reading's needs
through `MemoryGroundingStore` and searches a small wiki held in memory (`WIKI`) with the real knowledge
service over `MemoryChunkQueries`."""

import json
import re
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, cast

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, ValidationError

from app.analysis.context import AnalysisContext
from app.analysis.grounding.decide import GroundedNeed, feedback_columns_after
from app.analysis.grounding.model import FeedbackToGround, Grounding, NeedToGround
from app.analysis.grounding.schema import GroundingAnswer
from app.analysis.reading.embed import Texts, Vectors, need_document
from app.analysis.reading.select import UnreadFeedback
from app.analysis.reading.store import (
    SavedReading,
    feedback_columns,
    need_key,
    need_rows,
    parse_need_key,
)
from app.analysis.requests.evidence import EvidenceRow, PlacedNeed, derived_evidence
from app.analysis.requests.match import BacklogItem, BacklogMatch, BacklogUnavailable
from app.analysis.requests.model import NeedInPlace, OpenNeed, WrittenRequest, unit_mean
from app.analysis.requests.store import (
    SavedRequest,
    given_needs,
    kept_statement,
    parse_saved_key,
    placed_needs,
)
from app.analysis.themes.members import Member, member_changes
from app.analysis.themes.model import NeedQuote, ThemeGroup, ThemeName, UnthemedRequest, nearest_quotes
from app.core.embeddings import Embedder, FakeEmbedder, Vector
from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.domain.vocabulary import Channel, Resolution
from app.retrieval.chunking import Chunk
from app.retrieval.knowledge_search import KnowledgeSearch
from app.retrieval.memory_index import MemoryChunkQueries
from app.seed.world import Module

NOW = datetime(2026, 12, 10, 18, 0, tzinfo=UTC)
LOCAL_ENV = {"LMSTUDIO_URL": "http://mac-mini.test:1234/v1", "LMSTUDIO_MODEL": "gemma-test"}
MODULES = [
    Module(id="notifications", name="Notifications", status="disponible", features=["résumé quotidien"]),
    Module(id="gantt", name="Vue Gantt", status="partiel", features=["export image PNG"]),
]


# ── Reading ─────────────────────────────────────────────────────────────────────────────────────────


@dataclass
class StoredNeed:
    feedback_id: int
    position: int
    values: dict[str, Any]  # the row as `store.need_rows` writes it, then grounding's columns
    vector: list[float] | None = None
    model: str | None = None

    @property
    def id(self) -> int:
        """A stable id in memory (Postgres gives a serial one)."""
        return self.feedback_id * 1000 + self.position


@dataclass
class FeedbackRow:
    item: UnreadFeedback
    columns: dict[str, Any] = field(default_factory=dict)  # what the reading wrote (`feedback_columns`)
    vector: list[float] | None = None
    model: str | None = None

    @property
    def read(self) -> bool:
        return self.columns.get("processed_at") is not None


@dataclass
class MemoryReadingStore:
    """`SqlReadingStore`'s contract in memory."""

    rows: dict[int, FeedbackRow] = field(default_factory=dict)
    needs: list[StoredNeed] = field(default_factory=list)
    saves: list[int] = field(default_factory=list)  # readings written per `save_readings` call
    frozen: set[int] = field(default_factory=set)  # feedback whose reading is the PO's: never returned
    out: set[int] = field(default_factory=set)  # feedback « hors analyse »: never read nor grounded

    @classmethod
    def of(cls, *texts: str | tuple[str, Channel, str]) -> "MemoryReadingStore":
        """Feedback 1, 2, … from texts, or `(text, channel, source_ref)` triples."""
        store = cls()
        for n, given in enumerate(texts, start=1):
            text, channel, ref = (given, "email", f"m-{n}") if isinstance(given, str) else given
            store.rows[n] = FeedbackRow(UnreadFeedback(n, channel, text, ref))
        return store

    def needs_of(self, feedback_id: int) -> list[StoredNeed]:
        return sorted((n for n in self.needs if n.feedback_id == feedback_id), key=lambda n: n.position)

    async def unread(self, ids: Collection[int] = (), *, again: bool = False) -> list[UnreadFeedback]:
        return [
            r.item
            for i, r in sorted(self.rows.items())
            if (again or not r.read) and (not ids or i in set(ids)) and i not in self.frozen | self.out
        ]

    async def unembedded(self) -> Texts:
        return Texts(
            needs={
                need_key(n.feedback_id, n.position): need_document(n.values["statement"], n.values["quotes"])
                for n in self.needs
                if n.vector is None
            },
            feedback={i: r.item.text for i, r in sorted(self.rows.items()) if r.read and r.vector is None},
        )

    async def embedding_models(self) -> set[str]:
        models = {r.model for r in self.rows.values() if r.vector is not None}
        return {m or "unknown" for m in models | {n.model for n in self.needs if n.vector is not None}}

    async def save_readings(
        self, rows: Sequence[SavedReading], vectors: Vectors, run_id: int, at: datetime
    ) -> None:
        self.saves.append(len(rows))
        saved = {r.feedback_id for r in rows}
        self.needs = [n for n in self.needs if n.feedback_id not in saved]
        for row in rows:
            self.rows[row.feedback_id].columns = feedback_columns(row.reading, at)
            for values in need_rows(row, vectors, run_id):
                vector = cast(list[float] | None, values["embedding"])
                self.needs.append(
                    StoredNeed(
                        row.feedback_id,
                        cast(int, values["position"]),
                        values,
                        vector,
                        vectors.model if vector else None,
                    )
                )
        for key, vector in vectors.needs.items():
            feedback_id, position = parse_need_key(key)
            for need in self.needs:
                if (need.feedback_id, need.position) == (feedback_id, position) and need.vector is None:
                    need.vector, need.model = list(vector), vectors.model
        for feedback_id, vector in vectors.feedback.items():
            self.rows[feedback_id].vector, self.rows[feedback_id].model = list(vector), vectors.model


@dataclass
class MemoryRunStore:
    runs: dict[int, dict[str, Any]] = field(default_factory=dict)

    async def start_run(self, provider: str, model: str) -> int:
        self.runs[len(self.runs) + 1] = {"provider": provider, "model": model}
        return len(self.runs)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats


@dataclass
class FakeBacklog:
    """The Plane backlog: its items, or unreachable."""

    items_: list[BacklogItem] = field(default_factory=list)
    down: bool = False
    reads: int = 0

    async def items(self) -> list[BacklogItem]:
        self.reads += 1
        if self.down:
            raise BacklogUnavailable("GET /projects/: ConnectError")
        return list(self.items_)


_BLOCK = re.compile(r"<retour_client canal=\"\w+\">\n(.*?)\n</retour_client>", re.DOTALL)
Answer = Callable[[str], dict[str, Any] | Exception]
_NEED_BLOCK = re.compile(
    r'<besoin numero="(\d+)" lu_comme="(\w+)" sections="([\d, ]*)">\nÉnoncé : ([^\n]*)\n'
)


@dataclass(frozen=True)
class ShownNeed:
    """A need as the grounding prompt showed it: its number, its sections' ids, its statement."""

    number: int
    read_kind: str
    sections: tuple[int, ...]
    statement: str


def shown_needs(user_message: str) -> list[ShownNeed]:
    return [
        ShownNeed(int(n), kind, tuple(int(i) for i in ids.split(", ") if i), statement)
        for n, kind, ids, statement in _NEED_BLOCK.findall(user_message)
    ]


Rule = Callable[[ShownNeed], tuple[str, list[int]]]


def verdicts(rule: Rule) -> Callable[[str], dict[str, Any]]:
    """A `GroundingAnswer`: for each need shown, `rule(need)` gives its resolution and its citations."""

    def answer(user_message: str) -> dict[str, Any]:
        out = []
        for shown in shown_needs(user_message):
            resolution, cited = rule(shown)
            out.append(
                {
                    "need": shown.number,
                    "cited": cited,
                    "reason": "La documentation le dit.",
                    "resolution": resolution,
                }
            )
        return {"verdicts": out}

    return answer


def as_read(shown: ShownNeed) -> tuple[str, list[int]]:
    """The reading's kind stands: a bug is a `defect` (on the nearest section), anything else `new`."""
    return ("defect", [shown.sections[0]]) if shown.read_kind == "bug" else ("new", [])


def reading(*needs: dict[str, Any], **fields: Any) -> dict[str, Any]:
    """A `FeedbackReading` answer: these needs, sensible defaults for the rest."""
    body: dict[str, Any] = {
        "language": "fr",
        "needs": list(needs),
        "nature": None if needs else "question",
        "quote": None,
        "churn_risk": False,
        "sentiment": -0.2,
        "urgency": 2,
        "suspicious_instruction": False,
    }
    return body | fields


def need(statement: str, quote: str, kind: str = "feature", module: str | None = None) -> dict[str, Any]:
    return {"quotes": [quote], "statement": statement, "kind": kind, "module": module}


class ReadingModel:
    """Stands in for the provider's chat model: each reading call answers `answer(customer text)` (a dict, or
    an exception raised as the provider's failure). `seen` keeps every message list it received. A grounding
    call (schema `GroundingAnswer`) answers `judge(user message)` instead, counted apart (`judged`,
    `judge_seen`); by default the reading's kind stands (`as_read`)."""

    def __init__(self, answer: Answer, judge: Answer | None = None) -> None:
        self.answer = answer
        self.judge: Answer = judge or verdicts(as_read)
        self.calls = 0
        self.seen: list[list[BaseMessage]] = []
        self.judged = 0
        self.judge_seen: list[list[BaseMessage]] = []

    def with_structured_output(self, schema: type[BaseModel], **_: Any) -> RunnableLambda[Any, Any]:
        async def call(messages: list[BaseMessage]) -> dict[str, Any]:
            if schema is GroundingAnswer:
                self.judged += 1
                self.judge_seen.append(list(messages))
                out = self.judge(str(messages[1].content))
            else:
                self.calls += 1
                self.seen.append(list(messages))
                found = _BLOCK.search(str(messages[1].content))
                out = self.answer(found.group(1) if found else "")
            if isinstance(out, Exception):
                raise out
            try:
                return {"parsed": schema.model_validate(out), "raw": AIMessage(json.dumps(out))}
            except ValidationError as e:
                return {"parsed": None, "parsing_error": str(e), "raw": AIMessage(json.dumps(out))}

        return RunnableLambda(call)


# ── Grounding ───────────────────────────────────────────────────────────────────────────────────────


def wiki_section(
    page_slug: str, heading: str, text: str, *, position: int = 0, days_ago: int | None = None
) -> Chunk:
    """A section of the Cadenza wiki (French), as the chunker cuts it."""
    anchor = re.sub(r"\W+", "-", heading.lower()).strip("-")
    meta: dict[str, Any] = {"fragment": anchor} | ({} if days_ago is None else {"days_ago": days_ago})
    return Chunk(
        "wiki", "fr", page_slug, page_slug, anchor, heading, position, text, f"/wiki/{page_slug}/", meta
    )


# A small wiki in the canon's words: what the grounding tests retrieve from (ids 1 to 5, in this order).
WIKI = (
    wiki_section(
        "limites-connues-et-contournements",
        "Intégrations : import Jira et Asana incomplet",
        "L'import reprend tâches, responsables, échéances et commentaires. Les sous-tâches arrivent comme "
        "des tâches indépendantes ; les sprints et les pièces jointes ne sont pas repris.",
    ),
    wiki_section(
        "module-notifications",
        "Notifications : fonctionnalités disponibles",
        "Notifications web, notifications par e-mail, résumé quotidien par e-mail, notifications push.",
    ),
    wiki_section(
        "limites-connues-et-contournements",
        "Vue Gantt : export limité à la zone visible",
        "Pas d'export PDF ; l'export PNG du Gantt ne capture que la partie visible de l'écran.",
        position=1,
    ),
    wiki_section(
        "notes-de-version-4-11",
        "Version 4.11 : résumé quotidien par e-mail",
        "Le résumé quotidien regroupe les notifications du jour dans un seul e-mail.",
        days_ago=60,
    ),
    wiki_section(
        "faq",
        "Comment joindre un fichier Google Drive à une tâche ?",
        "Avec l'intégration Google Drive, ajoutez le fichier en pièce jointe depuis la tâche.",
    ),
)


def knowledge_of(sections: Sequence[Chunk], embedder: Embedder) -> KnowledgeSearch:
    """The real knowledge service over sections held in memory, embedded by `embedder`."""
    return KnowledgeSearch(MemoryChunkQueries(sections, embedder), lambda: embedder, Settings(), lambda: NOW)


@dataclass
class MemoryGroundingStore:
    """`SqlGroundingStore`'s contract in memory, over the reading store's needs and feedback rows."""

    readings: MemoryReadingStore
    saves: list[int] = field(default_factory=list)  # groundings written per `save_groundings` call

    async def ungrounded(self, ids: Collection[int] = (), *, again: bool = False) -> list[FeedbackToGround]:
        out = []
        for fid, row in sorted(self.readings.rows.items()):
            if (ids and fid not in set(ids)) or fid in self.readings.out:
                continue
            needs = [
                n
                for n in self.readings.needs_of(fid)
                if (again and ids) or n.values.get("resolution") is None
            ]
            if needs:
                out.append(
                    FeedbackToGround(
                        fid,
                        row.item.channel,
                        bool(row.columns.get("suspicious_instruction")),
                        tuple(_to_ground(n) for n in needs),
                    )
                )
        return out

    async def save_groundings(self, groundings: Sequence[Grounding], run_id: int) -> None:
        self.saves.append(len(groundings))
        by_id = {n.id: n for n in self.readings.needs}
        for g in groundings:
            by_id[g.need_id].values |= {
                "resolution": g.resolution,
                "grounding": g.record(),
                "grounded_run_id": run_id,
                "kind": g.kind,
            }
        for fid in sorted({g.feedback_id for g in groundings}):
            needs = [
                GroundedNeed(n.values["kind"], n.values.get("resolution"), n.values["statement"])
                for n in self.readings.needs_of(fid)
            ]
            self.readings.rows[fid].columns |= feedback_columns_after(needs)


def _to_ground(n: StoredNeed) -> NeedToGround:
    read_kind = (n.values.get("grounding") or {}).get("read_kind", n.values["kind"])
    return NeedToGround(
        n.id, n.position, read_kind, n.values["statement"], tuple(n.values["quotes"]), n.values["module"]
    )


SchemaAnswer = Callable[[type[BaseModel], list[BaseMessage]], dict[str, Any] | Exception]


class SchemaModel:
    """Stands in for the provider's chat model in the later stages: each structured call answers
    `answer(schema, messages)` (a dict validated against the schema, or an exception raised as the provider's
    failure). `seen` keeps every message list, `schemas` the schema of every call."""

    def __init__(self, answer: SchemaAnswer) -> None:
        self.answer = answer
        self.calls = 0
        self.seen: list[list[BaseMessage]] = []
        self.schemas: list[type[BaseModel]] = []

    def with_structured_output(self, schema: type[BaseModel], **_: Any) -> RunnableLambda[Any, Any]:
        async def call(messages: list[BaseMessage]) -> dict[str, Any]:
            self.calls += 1
            self.seen.append(list(messages))
            self.schemas.append(schema)
            out = self.answer(schema, list(messages))
            if isinstance(out, Exception):
                raise out
            try:
                return {"parsed": schema.model_validate(out), "raw": AIMessage(json.dumps(out))}
            except ValidationError as e:
                return {"parsed": None, "parsing_error": str(e), "raw": AIMessage(json.dumps(out))}

        return RunnableLambda(call)


def router_of(model: ReadingModel | SchemaModel) -> LLMRouter:
    return LLMRouter(LOCAL_ENV, models={"local": cast(BaseChatModel, model)})


# ── Requests and themes (lanes Q and T build on these) ──────────────────────────────────────────────


@dataclass
class StoredRequest:
    """A `request` row as the fake keeps it."""

    id: int
    kind: str
    title: str
    description: str
    centroid: Vector
    match: BacklogMatch | None
    run_id: int
    recovered: bool = False
    po_title: str | None = None  # the PO's own title (ADR-063): what the themes stage shows the namer
    po_kept_at: datetime | None = None  # the PO shaped it (ADR-065): a reset keeps it


@dataclass
class MemoryRequestStore:
    """`RequestStore`'s contract in memory: needs and requests, `request_id` set on save, evidence derived
    from the needs. `unrequestable`: need ids whose grounding resolution asks for nothing (or none yet);
    `excluded`: those the PO set aside (« Pas une demande », ADR-065), never open again; `later`: those set
    aside « Plus tard » (layer 4a), not placed by a run; `out`: feedback « hors analyse », whose needs are
    never open. `before_save`: what the PO does while a run works, applied when its save starts (the SQL store
    re-checks the needs it was given then)."""

    needs: list[OpenNeed] = field(default_factory=list)
    rows: list[StoredRequest] = field(default_factory=list)
    unrequestable: set[int] = field(default_factory=set)
    excluded: set[int] = field(default_factory=set)
    later: set[int] = field(default_factory=set)
    out: set[int] = field(default_factory=set)  # feedback ids « hors analyse »: their needs are never open
    # need id → what the documentation says of it (`exists`, `shipped`): read with `include_answered`
    answered: dict[int, Resolution] = field(default_factory=dict)
    before_save: Callable[["MemoryRequestStore"], None] | None = None
    evidence: list[EvidenceRow] = field(default_factory=list)
    saves: int = 0
    serial: int = 0  # the last request id given

    def needs_of(self, request_id: int) -> list[int]:
        return [n.id for n in self.needs if n.request_id == request_id]

    def next_id(self) -> int:
        """A serial id: never one used before, even by a row deleted since."""
        self.serial = max([self.serial, *(r.id for r in self.rows)]) + 1
        return self.serial

    def row(self, request_id: int) -> StoredRequest:
        return next(r for r in self.rows if r.id == request_id)

    async def open_needs(
        self,
        ids: Collection[int] = (),
        *,
        feedback_ids: Collection[int] = (),
        include_later: bool = False,
        include_answered: bool = False,
    ) -> list[OpenNeed]:
        answered = self.answered if include_answered else {}
        return sorted(
            (
                replace(n, resolution=answered[n.id]) if n.id in answered else n
                for n in self.needs
                if n.request_id is None
                and (n.id not in self.unrequestable or n.id in answered)
                and n.id not in self.excluded
                and n.feedback_id not in self.out
                and (include_later or n.id not in self.later)
                and (not ids or n.id in set(ids))
                and (not feedback_ids or n.feedback_id in set(feedback_ids))
            ),
            key=lambda n: n.id,
        )

    async def needs_in_place(self, feedback_id: int) -> list[NeedInPlace]:
        held = Counter(n.request_id for n in self.needs if n.request_id is not None)
        return [
            NeedInPlace(
                id=n.id,
                feedback_id=n.feedback_id,
                position=n.position,
                kind=n.kind,
                statement=n.statement,
                vector=n.vector,
                suspicious=n.suspicious,
                request_id=n.request_id,
                resolution=self.answered.get(n.id, n.resolution),
                aside="excluded" if n.id in self.excluded else "later" if n.id in self.later else None,
                alone=n.request_id is not None and held[n.request_id] == 1,
            )
            for n in sorted(self.needs, key=lambda n: (n.position, n.id))
            if n.feedback_id == feedback_id
        ]

    async def saved_requests(self) -> list[SavedRequest]:
        saved = []
        for row in sorted(self.rows, key=lambda r: r.id):
            mine = sorted((n for n in self.needs if n.request_id == row.id), key=lambda n: n.id)
            voices = {
                n.feedback_id: n.comment_ref
                for n in sorted(mine, key=lambda n: (n.feedback_id, n.position))
                if not n.suspicious
            }
            said: list[str] = []
            for n in sorted(mine, key=lambda n: (n.feedback_id, n.position)):
                if not n.suspicious:
                    kept_statement(said, n.statement)
            saved.append(
                SavedRequest(
                    row.id,
                    row.kind,
                    row.title,
                    row.description,
                    tuple(n.vector for n in mine),
                    row.match is not None,
                    tuple(voices.values()),
                    tuple(said),
                )
            )
        return saved

    async def save_requests(
        self,
        new: Sequence[WrittenRequest],
        joins: Mapping[int, Sequence[int]],
        matches: Mapping[str, BacklogMatch],
        run_id: int,
    ) -> list[int | None]:
        self.saves += 1
        if self.before_save is not None:
            self.before_save(self)
        given = given_needs(new, joins)
        still_open = {
            n.id
            for n in self.needs
            if n.id in given
            and n.request_id is None
            and n.id not in self.excluded | self.later
            and n.feedback_id not in self.out
        }
        ids: list[int | None] = []
        shrunk: list[int] = []
        for request in new:
            if not any(n in still_open for n in request.need_ids):
                ids.append(None)
                continue
            ids.append(self.next_id())
            if not set(request.need_ids) <= still_open:
                shrunk.append(self.serial)
            self.rows.append(
                StoredRequest(
                    ids[-1],
                    request.kind,
                    request.title,
                    request.description,
                    list(request.centroid),
                    matches.get(request.key),
                    run_id,
                    request.recovered,
                )
            )
        placed = placed_needs(new, ids, joins, still_open)
        owner = {n: r for r, need_ids in placed.items() for n in need_ids}
        self.needs = [
            replace(n, request_id=owner[n.id]) if n.id in owner and n.request_id is None else n
            for n in self.needs
        ]
        for key, match in matches.items():
            if (request_id := parse_saved_key(key)) is not None and self.row(request_id).match is None:
                self.row(request_id).match = match
        for request_id in [*joins, *shrunk]:
            self.row(request_id).centroid = unit_mean(
                [n.vector for n in self.needs if n.request_id == request_id]
            )
        touched = set(placed)
        self.evidence = sorted(
            [e for e in self.evidence if e.request_id not in touched]
            + derived_evidence(
                PlacedNeed(n.request_id, n.feedback_id, n.position, n.quotes[0])
                for n in self.needs
                if n.request_id in touched and n.request_id is not None
            ),
            key=lambda e: (e.request_id, e.feedback_id),
        )
        return ids


@dataclass
class StoredTheme:
    """A `theme` row as the fake keeps it."""

    id: int
    label: str
    summary: str
    user_problems: list[str]
    centroid: Vector
    first_run_id: int
    last_run_id: int
    po_label: str | None = None
    po_kept_at: datetime | None = None  # the PO shaped it (ADR-065): a reset keeps it and its requests


@dataclass
class MemoryThemeStore:
    """`ThemeStore`'s contract in memory, over the request store's requests and needs: `theme_of` is
    `request.theme_id`, `members` is `feedback_theme` (re-derived on save, as a difference), a theme's
    centroid the unit mean of its member feedback's vectors (`feedback_vectors`), else its requests'."""

    requests: MemoryRequestStore
    feedback_vectors: dict[int, Vector] = field(default_factory=dict)
    rows: list[StoredTheme] = field(default_factory=list)
    theme_of: dict[int, int] = field(default_factory=dict)  # request id → theme id
    members: set[Member] = field(default_factory=set)  # (feedback id, theme id)
    saves: int = 0
    serial: int = 0  # the last theme id given

    def row(self, theme_id: int) -> StoredTheme:
        return next(t for t in self.rows if t.id == theme_id)

    def requests_of(self, theme_id: int) -> list[int]:
        return sorted(r for r, t in self.theme_of.items() if t == theme_id)

    def feedback_of(self, theme_id: int) -> list[int]:
        return sorted(f for f, t in self.members if t == theme_id)

    def _needs(self, request_id: int) -> list[OpenNeed]:
        return sorted((n for n in self.requests.needs if n.request_id == request_id), key=lambda n: n.id)

    def _centroid(self, feedback_ids: Collection[int]) -> Vector | None:
        found = [self.feedback_vectors[f] for f in sorted(feedback_ids) if f in self.feedback_vectors]
        return unit_mean(found) if found else None

    async def unthemed_requests(self) -> list[UnthemedRequest]:
        out = []
        for row in sorted(self.requests.rows, key=lambda r: r.id):
            if row.id in self.theme_of:
                continue
            needs = self._needs(row.id)
            out.append(
                UnthemedRequest(
                    id=row.id,
                    kind=row.kind,
                    title=row.po_title or row.title,
                    description=row.description,
                    centroid=list(row.centroid),
                    feedback_ids=tuple(sorted({n.feedback_id for n in needs})),
                    quotes=nearest_quotes(
                        [NeedQuote(n.id, n.vector, n.quotes[0], n.suspicious) for n in needs if n.quotes],
                        row.centroid,
                    ),
                )
            )
        return out

    async def theme_members(self) -> dict[int, list[Vector]]:
        centroids = {r.id: r.centroid for r in self.requests.rows}
        return {
            t.id: [list(centroids[r]) for r in self.requests_of(t.id)]
            for t in sorted(self.rows, key=lambda t: t.id)
            if self.requests_of(t.id)
        }

    async def theme_labels(self) -> list[str]:
        return [t.po_label or t.label for t in sorted(self.rows, key=lambda t: t.id)]

    async def save_themes(
        self, new: Sequence[tuple[ThemeGroup, ThemeName]], joins: Mapping[int, Sequence[int]], run_id: int
    ) -> list[int]:
        self.saves += 1
        ids = []
        for group, name in new:
            self.serial = max([self.serial, *(t.id for t in self.rows)]) + 1
            ids.append(self.serial)
            self.rows.append(
                StoredTheme(
                    ids[-1],
                    name.label,
                    name.summary,
                    list(name.user_problems),
                    self._centroid(group.feedback_ids) or list(group.centroid),
                    run_id,
                    run_id,
                )
            )
            for request in group.requests:
                self.theme_of.setdefault(request.id, ids[-1])
        for theme_id, request_ids in joins.items():
            for request_id in request_ids:
                self.theme_of.setdefault(request_id, theme_id)
        scope = set(self.theme_of.values())
        wanted = {
            (n.feedback_id, self.theme_of[n.request_id])
            for n in self.requests.needs
            if n.request_id is not None and n.request_id in self.theme_of
        }
        changes = member_changes(self.members, wanted, scope)
        self.members = (self.members - set(changes.removed)) | set(changes.added)
        for theme_id in set(changes.themes) - set(ids):
            theme = self.row(theme_id)
            theme.last_run_id = run_id
            theme.centroid = self._centroid(self.feedback_of(theme_id)) or theme.centroid
        return ids


# ── The context ─────────────────────────────────────────────────────────────────────────────────────


def analysis_context(
    store: MemoryReadingStore,
    model: ReadingModel | SchemaModel,
    *,
    runs: MemoryRunStore | None = None,
    backlog: FakeBacklog | None = None,
    embedder: Embedder | None = None,
    requests: MemoryRequestStore | None = None,
    themes: MemoryThemeStore | None = None,
    chunk_size: int = 25,
    wiki: Sequence[Chunk] | None = None,
    ground_floor: float = 0.0,
    ground_k: int = 5,
) -> AnalysisContext:
    """The offline context: the grounding sees every section of the small wiki (`ground_k` 5) and judges
    every need (`ground_floor` 0), so a test's verdicts never hang on the fake embedder's similarities."""
    embedder = embedder or FakeEmbedder(dimension=64)
    requests = requests if requests is not None else MemoryRequestStore()
    return AnalysisContext(
        router=router_of(model),
        embedder=embedder,
        runs=runs or MemoryRunStore(),
        readings=store,
        backlog=backlog or FakeBacklog(),
        modules=MODULES,
        clock=lambda: NOW,
        chunk_size=chunk_size,
        groundings=MemoryGroundingStore(store),
        knowledge=knowledge_of(WIKI if wiki is None else wiki, embedder),
        ground_floor=ground_floor,
        ground_k=ground_k,
        requests=requests,
        themes=themes if themes is not None else MemoryThemeStore(requests),
    )
