"""The chat assistant's six tools (T8.1, ADR-045, ADR-054): thin wrappers over the code the screens use.

| Tool              | Wraps                                                   | Writes                    |
|-------------------|---------------------------------------------------------|---------------------------|
| `search_feedback` | `retrieval/feedback_search.py` (pgvector cosine)        | nothing                   |
| `get_themes`      | `catalog_routes.build_themes`                           | nothing                   |
| `get_ranking`     | `prioritize_routes.current_ranking`                     | nothing                   |
| `get_object`      | one fetcher per type (`assistant_objects`): a request's | nothing                   |
|                   | page with its rank and RICE factors, a theme, a         |                           |
|                   | feedback, a story                                       |                           |
| `get_bug_triage`  | `triage_routes.build_triage`                            | nothing                   |
| `draft_story`     | the stories graph (`start_story`), or its waiting draft | a draft, waiting for a PO |

`get_object(ref)` takes one reference of René's grammar (`assistant_refs`: `request:34`, `fb:397`, `theme:12`,
`story:5`), checked strictly: a reference outside it is an invalid call whose error shows the grammar. It
replaced `explain_item` (TU.4 lane A1): « pourquoi ce rang ? » is `get_object("request:N")`, whose request
view carries the rank, the RICE factors, the size and the rationale, plus its theme, backlog match and
stories. The graph also calls it itself, before the model, for the objects the PO's message names (the
prefetch).

There is no Plane tool: a story reaches Plane only through the stories graph's own `interrupt()`, resumed by
the PO (hard rule 4, ADR-038); the chat's approval card calls `POST /stories/{id}/resume`.

What a tool returns, and how customer words are shown, is `assistant_base`'s (rule 11).

`draft_story` is bounded three ways (ADR-045): the PO's own message must ask for a story (an injected text in
a tool result cannot start one), at most one per turn, and the draft runs detached (`StoriesDrafts`), so a
stopped chat turn never cancels a draft in flight, and the story graph waits at its own root thread.
"""

import asyncio
import contextvars
import json
import re
from collections.abc import Awaitable, Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, Literal
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.backlog_snapshot import SnapshotCache
from app.catalog_routes import CatalogReader, ThemeView, build_themes
from app.core.llm import LLMOutputError, LLMUnavailable, ToolSpec
from app.core.settings import Settings
from app.db.models import CustomerRequest, Feedback, Story, Theme
from app.domain.scoring import ScoringRules
from app.domain.triage import TriageRules
from app.domain.vocabulary import Segment
from app.feedback_routes import FeedbackReader, FeedbackRow, RequestLink, ThemeLink
from app.graphs.assistant_base import (
    OnStep,
    StoryCard,
    ToolEnv,
    ToolError,
    ToolResult,
    customer_text,
    day,
    defuse,
    merge_refs,
    model_text,
)
from app.graphs.assistant_objects import (
    FETCHABLE,
    fetch_object,
    ranked_row,
    ranking_or_refusal,
    story_view,
    theme_refs,
    theme_row,
    triage_refs,
    triage_row,
)
from app.graphs.assistant_refs import ObjectRef, RecordType, parse_ref
from app.graphs.prioritize_ranking import Ranking
from app.graphs.stories import (
    NotAStory,
    StoriesContext,
    StoryOutcome,
    list_stories,
    start_story,
    waiting_story,
)
from app.graphs.stories_store import RequestNotFound
from app.prioritize_routes import RankingSources, current_ranking
from app.request_routes import RequestDetail, RequestSources, StoryRows, build_request_detail
from app.retrieval.feedback_search import FeedbackSearch, SearchHit
from app.triage_routes import TriageReader, TriageView, build_triage
from app.work_items import snapshot_refs

MAX_LIMIT = 10
# The PO asks for a story in their own message: a draft is never started on a text read in a tool result.
# An explicit ask: a write verb, then « story » / « user story » within four words (« Rédige la story de… »,
# « Peux-tu rédiger une user story pour… »); neither « Rédige un résumé » nor « Quelles stories attendent ».
STORY_INTENT = re.compile(
    r"\b(?:r[ée]dig\w*|[ée]cri(?:s|re|vez)|draft\w*|formalis\w*)\b"
    r"(?:\W+\w+){0,4}?\W+(?:user\W+)?stor(?:y|ies)\b",
    re.IGNORECASE,
)


def asks_for_story(text: str) -> bool:
    return STORY_INTENT.search(text) is not None


# ── Arguments (validated: an invalid call gets one retry through an error message) ─────────────────


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _clamp(value: int) -> int:
    return max(1, min(value, MAX_LIMIT))


class SearchFeedbackArgs(_Args):
    query: str = Field(min_length=1, max_length=200, description="mots ou phrase à chercher, en français")
    theme_id: int | None = Field(None, description="limiter à un thème (id d'un thème déjà vu)")
    segment: Segment | None = Field(None, description="limiter à un segment de clients")
    limit: int = Field(8, description="nombre de retours, 10 au plus")

    _cap = field_validator("limit")(_clamp)


class GetThemesArgs(_Args):
    spikes_only: bool = Field(False, description="seulement les thèmes en hausse (pic)")
    limit: int = Field(8, description="nombre de thèmes, 10 au plus, les plus gros d'abord")

    _cap = field_validator("limit")(_clamp)


class GetRankingArgs(_Args):
    lens: str | None = Field(None, description="lentille stratégique : croissance_enterprise, retention_smb")
    top: int = Field(5, description="nombre de demandes, 10 au plus, dans l'ordre du classement")

    _cap = field_validator("top")(_clamp)


class GetObjectArgs(_Args):
    ref: str = Field(
        min_length=3,
        max_length=60,
        description="référence d'un objet déjà vu, nommé par la PO ou sélectionné à l'écran : request:34 "
        "(demande), fb:397 (retour), theme:12 (thème), story:5 (story)",
    )
    lens: str | None = Field(
        None, description="pour une demande seulement : lentille stratégique, comme get_ranking"
    )

    @field_validator("ref")
    @classmethod
    def _grammar(cls, value: str) -> str:
        return str(parse_ref(value, FETCHABLE))  # a `RefError` (a ValueError) shows the grammar for the retry

    def object(self) -> ObjectRef:
        return parse_ref(self.ref, FETCHABLE)


class GetBugTriageArgs(_Args):
    severity: Literal["S1", "S2", "S3"] | None = Field(None, description="seulement cette sévérité")


class DraftStoryArgs(_Args):
    request_id: int = Field(description="id de la demande (request) à formaliser")


# ── The tools ───────────────────────────────────────────────────────────────────────────────────────


SEARCH_EXCERPT = (
    "les retours les plus proches de la recherche, pas tous : cet extrait n'est pas un total ; le nombre "
    "de retours d'un thème est son `size`"
)


async def search_feedback(args: SearchFeedbackArgs, env: ToolEnv) -> ToolResult:
    hits = await env.data.search(args.query, theme_id=args.theme_id, segment=args.segment, limit=args.limit)
    items = [
        {
            "id": h.feedback_id,
            "canal": h.channel,
            "segment": h.segment,
            "compte": model_text(h.account_name, 120),
            "date": day(h.received_at),
            "kind": h.kind,
            "urgence": h.urgency,
            "relaye_par_equipe": h.internal_author,
            "theme_ids": list(h.theme_ids),
            **customer_text(h.key_quote, h.suspicious),
        }
        for h in hits
    ]
    # The hits are an excerpt, capped by `limit`: live, the model read « count: 8 » as « we have 8 feedback on
    # the Gantt » (the theme holds 32), and a note saying so did not stop it. So the data carries no excerpt
    # size at all (an « 8 retours » is then refused by the number check) and gives the real size of each
    # theme the hits belong to: a total the answer writes comes from code.
    hit_themes = {t for h in hits for t in h.theme_ids}
    of_hits = [t for t in (await env.data.themes() if hit_themes else []) if t.id in hit_themes]
    themes = [{"id": t.id, "label": model_text(t.label, 120), "size": t.size} for t in of_hits]
    refs = merge_refs({"feedback": [h.feedback_id for h in hits]}, {"theme": [t.id for t in of_hits]})
    return ToolResult(
        data={
            "extrait": SEARCH_EXCERPT,
            "items": items,
            "themes": themes,
        },
        refs=refs,
        count=len(items),
    )


async def get_themes(args: GetThemesArgs, env: ToolEnv) -> ToolResult:
    themes = [t for t in await env.data.themes() if t.trend.spike or not args.spikes_only]
    shown = themes[: args.limit]
    items = [theme_row(t) for t in shown]
    return ToolResult(
        data={"total": len(themes), "count": len(items), "items": items},
        refs=theme_refs(shown),
        count=len(items),
    )


async def get_ranking(args: GetRankingArgs, env: ToolEnv) -> ToolResult:
    ranking = await ranking_or_refusal(env, args.lens)
    shown = ranking.items[: args.top]
    data: dict[str, Any] = {
        "lens": ranking.lens,
        "scored_on": day(ranking.scored_at),
        "total": len(ranking.items),
        "count": len(shown),  # « le top 5 »: the rows shown, the ranking's first
        "items": [ranked_row(i) for i in shown],
        "bugs_set_aside": [{"id": b.request_id, "title": model_text(b.title, 120)} for b in ranking.excluded],
    }
    if ranking.run_id is None:
        data["note"] = "aucune priorisation calculée : la PO lance « Calculer » sur l'écran Priorisation"
    refs = merge_refs(
        {"request": [i.request_id for i in shown]},
        {"request": [b.request_id for b in ranking.excluded]},
    )
    return ToolResult(data=data, refs=refs, count=len(shown))


async def get_bug_triage(args: GetBugTriageArgs, env: ToolEnv) -> ToolResult:
    views = [v for v in await env.data.triage() if args.severity is None or v.severity == args.severity]
    data = {"count": len(views), "items": [triage_row(v) for v in views]}
    return ToolResult(data=data, refs=triage_refs(views), count=len(views))


async def get_object(args: GetObjectArgs, env: ToolEnv) -> ToolResult:
    return await fetch_object(args.object(), env, args.lens)


def _card_data(card: StoryCard, existing: bool) -> dict[str, Any]:
    return {
        **story_view(card),
        "existing_draft": existing,
        "next": "la PO valide, modifie ou rejette ; rien ne part dans Plane sans sa validation",
    }


async def draft_story(args: DraftStoryArgs, env: ToolEnv) -> ToolResult:
    request_id = args.request_id
    if not env.story_intent:
        raise ToolError("la PO n'a pas demandé de story dans son message : n'en rédige pas, réponds-lui")
    if env.drafted:
        raise ToolError("une seule story par message : réponds avec celle déjà rédigée")
    if request_id not in env.draftable:
        raise ToolError(
            f"la demande {request_id} n'a été ni nommée par la PO ni vue avant la lecture des retours "
            "clients : "
            "trouve son id avec get_ranking, ou demande à la PO laquelle"
        )
    kind = await env.data.request_kind(request_id)
    if kind is None:
        raise ToolError(f"la demande {request_id} n'existe pas")
    if kind == "bug":
        raise ToolError(
            f"la demande {request_id} est un bug : il passe par le triage de sévérité, pas par une story"
        )
    existing = await env.drafts.waiting_for(request_id)
    if existing is not None:
        card = existing
    else:
        try:
            card = await env.drafts.draft(request_id, env.on_step or _no_step)
        except NotAStory as e:
            raise ToolError(
                f"la demande {request_id} regroupe surtout des bugs : triage, pas de story"
            ) from e
        except RequestNotFound as e:
            raise ToolError(f"la demande {request_id} n'existe pas") from e
        except (LLMUnavailable, LLMOutputError) as e:
            raise ToolError(
                "la rédaction de la story a échoué (modèle injoignable ou réponse invalide)"
            ) from e
    refs = merge_refs(
        {"story": [card.story_id]}, {"request": [request_id]}, {"feedback": list(card.evidence_ids)}
    )
    return ToolResult(data=_card_data(card, existing is not None), refs=refs, count=1, story_id=card.story_id)


async def _no_step(_: str) -> None:
    return None


# ── The registry ────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Tool:
    spec: ToolSpec
    run: Callable[[Any, ToolEnv], Awaitable[ToolResult]]
    # Its data holds customer words (quotes, summaries, justifications): after it, the turn's ids are no
    # longer trusted to pick a request for a story (`ToolEnv.draftable`).
    customer_text: bool = False

    @property
    def name(self) -> str:
        return self.spec.name


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "search_feedback",
                "Cherche des retours clients par le sens d'une phrase (recherche sémantique), avec filtres "
                "facultatifs : thème, segment. Rend les retours les plus proches avec leur citation clé.",
                SearchFeedbackArgs,
            ),
            search_feedback,
            customer_text=True,
        ),
        Tool(
            ToolSpec(
                "get_themes",
                "Liste les thèmes de retours, les plus gros d'abord : taille, comptes, tendance (14 derniers "
                "jours contre les 14 d'avant, pic), demande liée, retours cités, retours signalés.",
                GetThemesArgs,
            ),
            get_themes,
            customer_text=True,
        ),
        Tool(
            ToolSpec(
                "get_ranking",
                "Le classement RICE actuel des demandes (calculé par le code), avec MoSCoW, et les bugs "
                "mis de côté. Facultatif : une lentille stratégique.",
                GetRankingArgs,
            ),
            get_ranking,
        ),
        Tool(
            ToolSpec(
                "get_object",
                "Lit un objet par sa référence : une demande (request:34 : rang, score RICE et ses facteurs, "
                "MoSCoW, explication, retours cités, thème, backlog, stories ; pour un bug, son triage), un "
                "retour (fb:397), un thème (theme:12), une story (story:5).",
                GetObjectArgs,
            ),
            get_object,
            customer_text=True,
        ),
        Tool(
            ToolSpec(
                "get_bug_triage",
                "Les bugs triés par sévérité (S1 à S3) : comptes bloqués, comptes touchés, rapports, "
                "tendance.",
                GetBugTriageArgs,
            ),
            get_bug_triage,
        ),
        Tool(
            ToolSpec(
                "draft_story",
                "Rédige la user story d'une demande (ou rend le brouillon qui attend déjà) : elle attend la "
                "validation de la PO. Seulement si la PO demande une story dans son message, pour une "
                "demande nommée ou sélectionnée par elle, ou trouvée par get_ranking avant toute recherche.",
                DraftStoryArgs,
            ),
            draft_story,
        ),
    )
}
TOOL_SPECS: tuple[ToolSpec, ...] = tuple(t.spec for t in TOOLS.values())


def render_result(name: str, data: Mapping[str, Any]) -> str:
    """The tool's answer as the model reads it: JSON inside `<donnees_outil>` (rule 11). The name may be one
    the model made up (an unknown tool): only word characters stay; no `<` survives in the data."""
    safe = re.sub(r"[^\w-]", "_", name)[:64]
    return f'<donnees_outil nom="{safe}">\n{defuse(json.dumps(data, ensure_ascii=False))}\n</donnees_outil>'


def summary_line(name: str, count: int, refs: Mapping[str, Sequence[int]]) -> str:
    """One line per tool result, for an older exchange and the code-written fallback answer."""
    ids = " ; ".join(f"{kind} {', '.join(map(str, values[:8]))}" for kind, values in refs.items() if values)
    return f"{name} : {count} résultat{'s' if count != 1 else ''}" + (f" ({ids})" if ids else "")


# ── Live adapters ───────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SqlAssistantData:
    """The tools' reads on the live database, through the same readers and builders as the screens."""

    sessions: async_sessionmaker[AsyncSession]
    searcher: FeedbackSearch
    catalog: CatalogReader
    ranking_sources: RankingSources
    triage_reader: TriageReader
    feedback_reader: FeedbackReader
    scoring_rules: ScoringRules
    triage_rules: TriageRules
    story_rows: StoryRows
    snapshot: SnapshotCache  # the backlog snapshot Flux reads (Plane, cached a minute)
    settings: Settings
    now: Callable[[], datetime]  # the demo clock (rule 13)

    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]:
        return await self.searcher.search(query, theme_id=theme_id, segment=segment, limit=limit)

    async def themes(self) -> list[ThemeView]:
        band = self.scoring_rules.confidence.neutral_band
        c = self.catalog
        return build_themes(await c.themes(), await c.members(), await c.requests(), self.now(), band)

    async def ranking(self, lens: str | None) -> Ranking:
        return await current_ranking(self.ranking_sources, lens)

    async def triage(self) -> list[TriageView]:
        reader = self.triage_reader
        return build_triage(await reader.bugs(), await reader.reports(), self.triage_rules, self.now())

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]:
        return await self.feedback_reader.feedback(ids=ids)

    async def feedback_links(self, feedback_id: int) -> tuple[list[ThemeLink], list[RequestLink]]:
        reader = self.feedback_reader
        return await reader.themes_of(feedback_id), await reader.requests_of(feedback_id)

    async def request_detail(self, request_id: int, lens: str | None) -> RequestDetail | None:
        sources = RequestSources(
            catalog=self.catalog,
            ranking=partial(current_ranking, self.ranking_sources),  # `ValueError` on an unknown lens
            reports=self.triage_reader,
            thresholds=self.triage_rules,
            stories=self.story_rows,
            cache=self.snapshot,
            settings=self.settings,
        )
        return await build_request_detail(sources, request_id, lens, self.now())

    async def work_item_refs(self, item_ids: Collection[str]) -> dict[str, str]:
        return await snapshot_refs(self.snapshot, item_ids)

    async def request_kind(self, request_id: int) -> Literal["feature", "bug"] | None:
        async with self.sessions() as session:
            kind = await session.scalar(select(CustomerRequest.kind).where(CustomerRequest.id == request_id))
        return None if kind is None else ("bug" if str(kind) == "bug" else "feature")

    async def exists(self, kind: RecordType, ref_id: int) -> bool:
        table = {
            "feedback": Feedback.id,
            "request": CustomerRequest.id,
            "theme": Theme.id,
            "story": Story.id,
        }[kind]
        async with self.sessions() as session:
            return await session.scalar(select(table).where(table == ref_id)) is not None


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
