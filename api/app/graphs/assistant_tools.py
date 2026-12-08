"""The chat assistant's tools (T8.1, ADR-045, ADR-054): thin wrappers over the code the screens use.

This is the « classic » set, bound by default. René v2 P5 adds a second surface over the same readers, the six
general tools (`assistant_six`); `ASSISTANT_TOOLS` picks the set a turn binds (`assistant_toolsets`, ADR-068).

| Tool             | Wraps                                                   | Writes                    |
|-------------------|---------------------------------------------------------|---------------------------|
| `search_feedback` | `retrieval/feedback_search.py` (pgvector cosine)        | nothing                   |
| `count_feedback`  | `feed_routes` counts, as Flux (`assistant_counts`)      | nothing                   |
| `get_themes`      | `catalog_routes.build_themes`                           | nothing                   |
| `get_ranking`     | `prioritize_routes.current_ranking`                     | nothing                   |
| `get_object`      | one fetcher per type (`assistant_objects`): a request's | nothing                   |
|                   | page with its rank and RICE factors, a theme, a         |                           |
|                   | feedback, a story, a backlog item, a wiki or docs       |                           |
|                   | section, an account, a module                           |                           |
| `search_backlog`  | the backlog snapshot + `BacklogIndex` (`assistant_backlog`) | nothing               |
| `search_wiki`     | the knowledge index, the Cadenza wiki (`assistant_knowledge`) | nothing             |
| `search_docs`     | the knowledge index, René's docs site (`assistant_knowledge`) | nothing             |
| `get_product_modules` | the canon's modules, `product.yaml` (`assistant_canon`) | nothing                 |
| `list_accounts`   | René's accounts + the canon's health, counted as Flux   | nothing                   |
|                   | counts (`assistant_canon`)                              |                           |
| `get_bug_triage`  | `triage_routes.build_triage`                            | nothing                   |
| `get_method`      | `domain/method.py`: the rules and numbers the code      | nothing                   |
|                   | applies, with a computed example (`assistant_method`)   |                           |
| `get_activity`    | the activity feed (`assistant_activity`, ADR-064)       | nothing                   |
| `draft_story`     | the stories graph (`start_story`), or its waiting draft | a draft, waiting for a PO |
| `propose_rename`  | `changes.Changes.propose_rename` and the `changes` graph | a proposal, waiting for  |
|                   | (bound only with `ASSISTANT_WRITES`, `assistant_changes`) | the PO (ADR-063)        |

`get_object(ref)` takes one reference of René's grammar (`assistant_refs`, ADR-060): a typed key (`REQ-<n>`,
`FB-<n>`, `TH-<n>`, `US-<n>`, `CAD-<n>`, `ACC-<n>`), a section (`wiki:<n>`, `doc:<n>`) or a module
(`module:gantt`), the old `type:id` forms as aliases; checked strictly: a reference outside it is an invalid
call whose error shows the grammar. The other tools take a theme or a request by its key too (`theme`,
`request`), and every row they return carries `ref`, `type` and `label` (`assistant_base.keyed`).
`get_object` replaced `explain_item` (TU.4 lane A1): « pourquoi ce rang ? » is `get_object("REQ-<n>")`, whose
request view carries the rank, the RICE factors, the size and the rationale, plus its theme, backlog match and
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
from typing import Any, Literal, cast
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.grounding.views import GroundedNeedView, grounded_needs
from app.analysis.views import NeedView
from app.backlog_links import BacklogIndex, SqlLinkReader
from app.backlog_snapshot import PLANE_WAIT_S, SnapshotCache
from app.catalog_routes import CatalogReader, RequestRow, ThemeView, build_themes
from app.core.embeddings import EmbeddingError
from app.core.links import work_item_url
from app.core.llm import LLMOutputError, LLMUnavailable, ToolSpec
from app.core.settings import Settings
from app.db.models import CustomerRequest, Feedback, Story, Theme
from app.domain.method import MethodRules
from app.domain.scoring import ScoringRules
from app.domain.triage import TriageRules
from app.domain.vocabulary import Segment
from app.feed_routes import AccountRow, CountGroup, Cursor, FeedCount, FeedFilters, FeedRow, SqlFeedReader
from app.feedback_routes import FeedbackReader, FeedbackRow, RequestLink, ThemeLink
from app.graphs.assistant_activity import SPEC as GET_ACTIVITY
from app.graphs.assistant_activity import get_activity
from app.graphs.assistant_backlog import BACKLOG_WAIT_S, SearchBacklogArgs, backlog_known, search_backlog
from app.graphs.assistant_base import (
    AccountActivity,
    AccountCount,
    CustomerAccount,
    NamedCount,
    OnStep,
    RequestCount,
    RequestKey,
    StoryCard,
    SubjectLeads,
    ThemeKey,
    ToolEnv,
    ToolError,
    ToolResult,
    customer_text,
    day,
    defuse,
    keyed,
    keys_of,
    merge_refs,
    model_text,
    search_unavailable,
)
from app.graphs.assistant_canon import (
    GetProductModulesArgs,
    ListAccountsArgs,
    account_requests_query,
    account_themes_query,
    accounts_query,
    canon_known,
    get_product_modules,
    last_feedback_query,
    list_accounts,
    request_accounts_query,
    with_canon,
)
from app.graphs.assistant_changes import ProposeRenameArgs, propose_rename
from app.graphs.assistant_counts import (
    CountFeedbackArgs,
    count_feedback,
    subject_requests_query,
    subject_themes_query,
)
from app.graphs.assistant_knowledge import SearchKnowledgeArgs, search_docs, search_wiki
from app.graphs.assistant_method import GetMethodArgs, get_method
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
from app.graphs.assistant_refs import (
    Known,
    ObjectRef,
    RecordType,
    RefError,
    RefType,
    parse_ref,
    writes_external,
)
from app.graphs.prioritize_ranking import Ranking
from app.graphs.stories import (
    NotAStory,
    StoriesContext,
    StoryOutcome,
    list_stories,
    start_story,
    waiting_story,
)
from app.graphs.stories_store import RequestNotFound, Status, StoryRow
from app.need_reader import need_views
from app.prioritize_routes import RankingSources, current_ranking
from app.request_routes import RequestDetail, RequestSources, StoryRows, build_request_detail
from app.retrieval.chunking import Lang, Source
from app.retrieval.feedback_search import FeedbackSearch, SearchHit
from app.retrieval.knowledge_search import KnowledgeHit, KnowledgeSearch, KnowledgeSection, SectionLink
from app.seed.world import Module
from app.strategy_routes import get_world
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
    theme: ThemeKey | None = Field(None, description="limiter à un thème : sa clé TH-<n> (un thème déjà vu)")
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
        description="clé d'un objet déjà vu, nommé par la PO ou sélectionné à l'écran : REQ-<n> (demande), "
        "FB-<n> (retour), TH-<n> (thème), US-<n> (story), CAD-<n> (élément du backlog), ACC-<n> (compte), "
        "wiki:<n> ou doc:<n> (une section rendue par search_wiki ou search_docs), module:gantt (un module du "
        "produit) ; <n> : le numéro qu'un outil a rendu",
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
    request: RequestKey = Field(description="clé de la demande à formaliser, REQ-<n>")


# ── The tools ───────────────────────────────────────────────────────────────────────────────────────


SEARCH_EXCERPT = (
    "les retours les plus proches de la recherche, pas tous : cet extrait n'est pas un total ; le nombre "
    "de retours d'un thème est son `size`"
)


async def search_feedback(args: SearchFeedbackArgs, env: ToolEnv) -> ToolResult:
    try:
        hits = await env.data.search(args.query, theme_id=args.theme, segment=args.segment, limit=args.limit)
    except EmbeddingError as e:
        raise search_unavailable(e, "get_themes et count_feedback lisent les retours sans elle") from e
    items = [
        {
            # A feedback has no title: its label is its account, the name the PO knows it by.
            **keyed("feedback", h.feedback_id, model_text(h.account_name, 120)),
            "canal": h.channel,
            "segment": h.segment,
            "date": day(h.received_at),
            "kind": h.kind,
            "urgence": h.urgency,
            "relaye_par_equipe": h.internal_author,
            "theme_refs": keys_of("theme", h.theme_ids),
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
    themes = [{**keyed("theme", t.id, model_text(t.label, 120)), "size": t.size} for t in of_hits]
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
        "bugs_set_aside": [
            keyed("request", b.request_id, model_text(b.title, 120)) for b in ranking.excluded
        ],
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
        # lane E3b: the chat shows the stored draft whole, by code (s35: medium rewrote it in its own words)
        "carte": "la story s'affiche en entier sous ta réponse, telle qu'enregistrée : présente-la en une ou "
        "deux phrases par sa clé, sans la réécrire",
    }


async def draft_story(args: DraftStoryArgs, env: ToolEnv) -> ToolResult:
    request_id = args.request
    key = ObjectRef("request", request_id)
    if not env.story_intent:
        raise ToolError("la PO n'a pas demandé de story dans son message : n'en rédige pas, réponds-lui")
    if env.drafted:
        raise ToolError("une seule story par message : réponds avec celle déjà rédigée")
    if request_id not in env.draftable:
        raise ToolError(
            f"la demande {key} n'a été ni nommée par la PO ni vue avant la lecture des retours clients : "
            "trouve sa clé avec get_ranking, ou demande à la PO laquelle"
        )
    kind = await env.data.request_kind(request_id)
    if kind is None:
        raise ToolError(f"la demande {key} n'existe pas")
    if kind == "bug":
        raise ToolError(
            f"la demande {key} est un bug : il passe par le triage de sévérité, pas par une story"
        )
    existing = await env.drafts.waiting_for(request_id)
    if existing is not None:
        card = existing
    else:
        try:
            card = await env.drafts.draft(request_id, env.on_step or _no_step)
        except NotAStory as e:
            raise ToolError(f"la demande {key} regroupe surtout des bugs : triage, pas de story") from e
        except RequestNotFound as e:
            raise ToolError(f"la demande {key} n'existe pas") from e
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
    # longer trusted to pick a request for a story (`ToolEnv.draftable`), nor to move the focus.
    customer_text: bool = False
    # The objects it returns, for the focus (`assistant_focus.after_tool`): its `refs` of this type, in order
    # (not the relations it also shows); "argument": the one object its `ref` argument names, read whole (its
    # data is the object's view: its card); "target": the object its `ref` argument names, acted on (its data
    # is not the object's: no card); "items": the rows of its `items`, by their key, whatever their type (the
    # six general tools, René v2 P5); None: a count, a rule, a catalogue, no object of its own.
    returns: RefType | Literal["argument", "target", "items"] | None = None

    @property
    def name(self) -> str:
        return self.spec.name

    def subjects(self, args: BaseModel, result: ToolResult) -> list[ObjectRef]:
        """The objects this call returned (the focus's « single object » or « list »)."""
        kind = self.returns
        if kind is None:
            return []
        if kind == "argument" or kind == "target":
            ref = getattr(args, "ref", None)
            assert isinstance(ref, str)  # a tool naming its object by argument has a `ref` (already checked)
            return [parse_ref(ref)]
        if kind == "items":
            return row_refs(result.data)
        return [ObjectRef(kind, i) for i in result.refs.get(kind, [])]


def row_refs(data: Mapping[str, Any]) -> list[ObjectRef]:
    """The objects a result's `items` rows are, by their key, in order, each once (a need's row is keyed by
    its feedback: two needs of one feedback are one object)."""
    items = data.get("items")
    found: list[ObjectRef] = []
    for row in items if isinstance(items, list) else []:
        key = row.get("ref") if isinstance(row, Mapping) else None
        try:
            ref = parse_ref(key) if isinstance(key, str) else None
        except RefError:
            ref = None
        if ref is not None and ref not in found:
            found.append(ref)
    return found


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "search_feedback",
                "Ce que disent les clients sur un sujet (« quels retours sur le Gantt ? ») : cherche des "
                "retours par le sens d'une phrase écrite avec les mots du sujet, en français ; filtres "
                "facultatifs thème et segment. Rend les retours les plus proches avec leur citation clé : un "
                "extrait, pas un total.",
                SearchFeedbackArgs,
            ),
            search_feedback,
            customer_text=True,
            returns="feedback",
        ),
        Tool(
            ToolSpec(
                "count_feedback",
                "Combien de retours (« combien d'e-mails sur 30 jours ? », « combien de bugs "
                "enterprise ? ») : le code compte, comme la page Flux, total et comptes distincts ; filtres "
                "facultatifs thème, canal, type, segment, compte (nom ou ACC-<n>), N derniers jours, sujet "
                "(les retours dont le texte contient ce mot, avec les thèmes et demandes où ils sont) ; "
                "group_by répartit par canal, type ou segment. Garde le filtre d'une question précédente "
                "seulement si la question la prolonge (« et pour les PME ? ») ; la PO voit les filtres "
                "utilisés. Tout nombre de retours vient d'ici, jamais d'un comptage à la main.",
                CountFeedbackArgs,
            ),
            count_feedback,
        ),
        Tool(
            ToolSpec(
                "get_themes",
                "Les grands sujets des retours, les plus gros d'abord (« qu'est-ce qui monte ? » : "
                "spikes_only) : taille, comptes, tendance (14 derniers jours contre les 14 d'avant, pic), "
                "demandes liées, retours cités, retours signalés.",
                GetThemesArgs,
            ),
            get_themes,
            customer_text=True,
            returns="theme",
        ),
        Tool(
            ToolSpec(
                "get_ranking",
                "Le classement RICE actuel des demandes (calculé par le code), avec MoSCoW, et les bugs "
                "mis de côté. Facultatif : une lentille stratégique.",
                GetRankingArgs,
            ),
            get_ranking,
            returns="request",
        ),
        Tool(
            ToolSpec(
                "get_object",
                "Lit un objet par sa clé : une demande (REQ-<n> : rang, score RICE et ses facteurs, MoSCoW, "
                "explication, retours cités, thème, backlog, stories ; pour un bug, son triage), un retour "
                "(FB-<n>), un thème (TH-<n>), une story (US-<n>), un élément du backlog Plane "
                "(CAD-<n> : état, demandes et retours derrière lui), une section du wiki (wiki:<n>) ou de la "
                "documentation (doc:<n>) en entier, un compte client (ACC-<n> : offre, sièges, MRR, santé, "
                "retours, thèmes et demandes), un module du produit (module:gantt : statut, fonctionnalités, "
                "limites). L'outil de « pourquoi ce rang ? » et « où en est REQ-<n> ? » ; une clé vient d'un "
                "outil, de la PO ou de l'écran, sinon trouve-la d'abord (get_ranking, get_themes).",
                GetObjectArgs,
            ),
            get_object,
            customer_text=True,
            returns="argument",
        ),
        Tool(
            ToolSpec(
                "search_backlog",
                "Cherche dans le backlog Plane par mots (« a-t-on déjà un élément sur l'export ? ») ou par "
                "référence (CAD-<n>) : état, créé par René ou non, demandes liées, nombre de "
                "retours derrière chaque élément ; rend aussi les stories rédigées par René en attente de "
                "validation par la PO (pas encore dans Plane), avec leur total. Un élément précis (CAD-<n>, "
                "BL-<n>) se lit avec get_object et sa clé CAD-<n>, jamais US- ni REQ-.",
                SearchBacklogArgs,
            ),
            search_backlog,
            customer_text=True,  # an intake ticket is a customer's text
            returns="backlog",
        ),
        Tool(
            ToolSpec(
                "search_wiki",
                "Ce que dit le wiki produit de Cadenza (« le Gantt exporte-t-il en PDF ? », « qu'est-ce "
                "qui est sorti dans la 4.12 ? ») : vision et OKR, modules et leurs limites, PRD, notes de "
                "version, "
                "offres et SLA, FAQ ; les sections les plus proches, avec leur texte, à lire en entier avec "
                "get_object et wiki:<n>. Il décrit, il ne compte rien ; ce n'est pas le backlog (CAD-… : "
                "search_backlog).",
                SearchKnowledgeArgs,
            ),
            search_wiki,
            customer_text=True,  # text the model reads, not code's figures (TOOLS_PLAN §3)
            returns="wiki",
        ),
        Tool(
            ToolSpec(
                "search_docs",
                "La documentation de René : comment marchent son application et sa console (écrans, "
                "boutons, actions, réglages), et le pourquoi de sa méthode (RICE, MoSCoW, sévérité des bugs, "
                "thèmes, tendances, retours signalés) : les sections les plus proches, à lire en entier avec "
                "get_object et doc:<n>. Pour une règle ou un chiffre exact de la méthode, get_method "
                "d'abord.",
                SearchKnowledgeArgs,
            ),
            search_docs,
            customer_text=True,
            returns="doc",
        ),
        Tool(
            ToolSpec(
                "get_product_modules",
                "Les modules du produit Cadenza tels que le catalogue les décrit : statut (disponible, "
                "partiel, absent) et limites connues (« quels modules sont partiels ? ») ; avec module (clé "
                "gantt ou nom), un seul module et ses fonctionnalités. Les retours ne sont pas rattachés aux "
                "modules : pour les compter, passe par un thème.",
                GetProductModulesArgs,
            ),
            get_product_modules,
        ),
        Tool(
            ToolSpec(
                "list_accounts",
                "Liste les comptes clients (des entreprises, jamais des personnes) : segment, offre, sièges, "
                "MRR, santé, retours au total et sur les N derniers jours (comptés par le code) ; filtres "
                "segment, offre, santé, nom ; tri par retours, recents, sieges ou mrr. Un compte précis "
                "se lit avec get_object et sa clé ACC-<n>.",
                ListAccountsArgs,
            ),
            list_accounts,  # company names and counts: no customer words
            returns="account",
        ),
        Tool(
            ToolSpec(
                "get_bug_triage",
                "Les bugs triés par sévérité (S1 à S3) : comptes bloqués, comptes touchés, rapports, "
                "tendance.",
                GetBugTriageArgs,
            ),
            get_bug_triage,
            returns="request",
        ),
        Tool(
            ToolSpec(
                "get_method",
                "La méthode de René telle que le code l'applique : règle, formule, seuils et paramètres "
                "exacts (lus dans le code), exemple calculé. Sujets : RICE et ses facteurs, MoSCoW et "
                "capacité, lentilles, tri des bugs (S1 à S3), thèmes, pics, demandes, backlog, estimation, "
                "INVEST, retours signalés, validation avant Plane. Sans sujet : la liste. Ses règles et ses "
                "chiffres font foi : pour un seuil, une formule ou un barème, cet outil avant search_docs "
                "(qui en donne la prose) ; deux sujets, deux appels. Comment René analyse et classe, jamais "
                "comment marchent l'application ou la console (écrans, boutons, actions : search_docs).",
                GetMethodArgs,
            ),
            get_method,
        ),
        Tool(GET_ACTIVITY, get_activity),  # what happened, who did it (ADR-064): no object of its own
        Tool(
            ToolSpec(
                "draft_story",
                "Rédige la user story d'une demande (ou rend le brouillon qui attend déjà) : elle attend la "
                "validation de la PO. Seulement si la PO demande une story dans son message, pour une "
                "demande nommée ou sélectionnée par elle, ou trouvée par get_ranking avant toute recherche.",
                DraftStoryArgs,
            ),
            draft_story,
            returns="story",
        ),
    )
}
TOOL_SPECS: tuple[ToolSpec, ...] = tuple(t.spec for t in TOOLS.values())

# The write tool (ADR-063), bound only when `ASSISTANT_WRITES` is on (D7): it writes a proposal, not a change.
WRITE_TOOLS: dict[str, Tool] = {
    t.name: t
    for t in (
        Tool(
            ToolSpec(
                "propose_rename",
                "Propose à la PO de renommer une demande (REQ-<n>) ou un thème (TH-<n>) : la proposition "
                "s'affiche avec Appliquer, Modifier, Ignorer, et rien ne change sans sa décision. Seulement "
                "si la PO demande un renommage dans son message, pour un objet qu'elle a nommé.",
                ProposeRenameArgs,
            ),
            propose_rename,
            returns="target",  # the request or theme the proposal renames
        ),
    )
}


def render_result(name: str, data: Mapping[str, Any]) -> str:
    """The tool's answer as the model reads it: JSON inside `<donnees_outil>` (rule 11). The name may be one
    the model made up (an unknown tool): only word characters stay; no `<` survives in the data."""
    safe = re.sub(r"[^\w-]", "_", name)[:64]
    return f'<donnees_outil nom="{safe}">\n{defuse(json.dumps(data, ensure_ascii=False))}\n</donnees_outil>'


def summary_line(name: str, count: int, refs: Mapping[str, Sequence[int]]) -> str:
    """One line per tool result, for an older exchange and the code-written fallback answer: what it showed,
    by key (« FB-3, FB-9 ; REQ-12 »)."""
    ids = " ; ".join(
        ", ".join(keys_of(cast(RefType, kind), values[:8])) for kind, values in refs.items() if values
    )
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
    knowledge: KnowledgeSearch  # the wiki and the docs, cut into sections (lane B2)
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
        return with_canon(rows, self.ranking_sources.world.accounts)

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
        return self.ranking_sources.world.modules  # the canon, read once (`prioritize_routes`)

    def method_rules(self) -> MethodRules:
        return MethodRules.of(get_world().strategy)  # the canon, read once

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

    async def feedback_needs(self, feedback_id: int) -> list[GroundedNeedView]:
        return await grounded_needs(self.sessions, feedback_id)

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

    async def backlog(self) -> BacklogIndex | None:
        snapshot = await self.snapshot.within(BACKLOG_WAIT_S)
        if snapshot is None:
            return None
        return BacklogIndex(snapshot, await SqlLinkReader(self.sessions).link_rows())

    def work_item_url(self, ref: str) -> str:
        return work_item_url(ref, self.settings)

    async def known(self, question: str) -> Known:
        # Plane is read only for a question that writes a seed key (« BL-<n> »): no other turn waits on it.
        # The accounts' names are one small query, the modules' the canon in memory (lane B3).
        snapshot = await self.snapshot.within(PLANE_WAIT_S) if writes_external(question) else None
        known = backlog_known(self.settings.plane_project, snapshot)
        return canon_known(known, await self.accounts(), self.modules())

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

    async def merged_into(self, refs: Sequence[ObjectRef]) -> dict[ObjectRef, ObjectRef]:
        return {}  # nothing is merged before P6 (`merged_into_id`, plan §6)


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
