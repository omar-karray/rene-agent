"""The chat assistant's six tools (T8.1, ADR-045): thin wrappers over the code the product screens use.

| Tool              | Wraps                                                   | Writes                    |
|-------------------|---------------------------------------------------------|---------------------------|
| `search_feedback` | `retrieval/feedback_search.py` (pgvector cosine)        | nothing                   |
| `get_themes`      | `catalog_routes.build_themes`                           | nothing                   |
| `get_ranking`     | `prioritize_routes.current_ranking`                     | nothing                   |
| `explain_item`    | the ranking + `feedback_routes` reader (quotes)         | nothing                   |
| `get_bug_triage`  | `triage_routes.build_triage`                            | nothing                   |
| `draft_story`     | the stories graph (`start_story`), or its waiting draft | a draft, waiting for a PO |

There is no Plane tool: a story reaches Plane only through the stories graph's own `interrupt()`, resumed by
the PO (hard rule 4, ADR-038); the chat's approval card calls `POST /stories/{id}/resume`.

What a tool returns (`ToolResult`):
- `data`: compact JSON, ids everywhere (rule 5), numbers rounded as the screens show them. The model reads it
  inside `<donnees_outil>` (rule 11). Customer words appear only as `texte_client`: the extraction's key
  quote, defused (every `<` becomes U+2039, so no text can close `<donnees_outil>` or open a tag) and capped
  at 280 characters, never a raw slice of the text. A flagged item
  (`suspicious_instruction`, signal #7) keeps `signale: true` and `texte_client: null`: its text never reaches
  the model (ARCHITECTURE §12); the PO reads it in the side sheet. No author name or e-mail: never selected.
- `refs`: the ids the result showed, by type: what the answer may cite (`seen` in the graph).
- `figures()`: the numbers of every non-id field: what the answer may write (hard rule 1, checked by code).
  Id fields are named `id`, `…_id` or `…_ids`, so the check knows them by name.

A refusal the model should read (an unknown lens, a bug sent to `draft_story`, a request that does not
exist) is a `ToolError`, in French: the graph hands it back as the tool's answer.

`draft_story` is bounded three ways (ADR-045): the PO's own message must ask for a story (an injected text in
a tool result cannot start one), at most one per turn, and the draft runs detached (`StoriesDrafts`), so a
stopped chat turn never cancels a draft in flight, and the story graph waits at its own root thread.
"""

import asyncio
import contextvars
import json
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from decimal import Decimal
from functools import partial
from typing import Any, Literal, Protocol
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.catalog_routes import CatalogReader, ThemeView, build_themes
from app.core.llm import LLMOutputError, LLMUnavailable, ToolSpec
from app.db.models import FeatureRequest, Feedback, Story, Theme
from app.domain.scoring import ScoringRules
from app.domain.trends import WINDOW
from app.domain.triage import TriageRules
from app.domain.vocabulary import Segment
from app.feedback_routes import FeedbackReader, FeedbackRow
from app.graphs.prioritize_llm import numbers_in
from app.graphs.prioritize_ranking import Ranking, RankingItem
from app.graphs.stories import (
    NotAStory,
    StoriesContext,
    StoryOutcome,
    list_stories,
    start_story,
    waiting_story,
)
from app.graphs.stories_store import FeatureNotFound, Status
from app.prioritize_routes import RankingSources, current_ranking
from app.retrieval.feedback_search import FeedbackSearch, SearchHit
from app.triage_routes import TriageReader, TriageView, build_triage

RefType = Literal["feedback", "request", "theme", "story"]
REF_TYPES: tuple[RefType, ...] = ("feedback", "request", "theme", "story")
Refs = dict[RefType, list[int]]

QUOTE_CHARS = 280
MODEL_TEXT_CHARS = 600  # a justification or rationale the model wrote during prioritize
MAX_LIMIT = 10
MAX_QUOTES = 5
MAX_REPORTS = 10
WINDOW_DAYS = WINDOW.days  # a trend compares this many days with as many before (domain/trends.py)
FLAGGED_NOTE = "texte retenu : consigne adressée à une IA (signalé) ; la PO le lit dans la fiche du retour"
# The PO asks for a story in their own message: a draft is never started on a text read in a tool result.
# An explicit ask: a write verb, then « story » / « user story » within four words (« Rédige la story de… »,
# « Peux-tu rédiger une user story pour… »); neither « Rédige un résumé » nor « Quelles stories attendent ».
STORY_INTENT = re.compile(
    r"\b(?:r[ée]dig\w*|[ée]cri(?:s|re|vez)|draft\w*|formalis\w*)\b"
    r"(?:\W+\w+){0,4}?\W+(?:user\W+)?stor(?:y|ies)\b",
    re.IGNORECASE,
)


class ToolError(Exception):
    """A refusal the model reads as the tool's answer (French), e.g. an unknown lens."""


@dataclass(frozen=True)
class ToolResult:
    data: dict[str, Any]
    refs: Refs = field(default_factory=dict)
    count: int = 0  # the chip's number: « 8 retours »
    story_id: int | None = None  # a draft the PO can decide on from the chat (approval card)

    def figures(self) -> set[Decimal]:
        return figures(self.data)


def asks_for_story(text: str) -> bool:
    return STORY_INTENT.search(text) is not None


def _is_id_key(key: str) -> bool:
    return key == "id" or key.endswith("_id") or key.endswith("_ids")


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


def _merge(*parts: Mapping[RefType, Iterable[int]]) -> Refs:
    out: Refs = {}
    for part in parts:
        for kind, ids in part.items():
            known = out.setdefault(kind, [])
            known.extend(i for i in ids if i not in known)
    return {k: v for k, v in out.items() if v}


def _int_ids(ids: Iterable[str | int]) -> list[int]:
    """Scoring keeps feedback ids as strings (`"212"`): the chat cites them as numbers."""
    return [int(i) for i in ids]


def _day(at: datetime | None) -> str | None:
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

    async def request_kind(self, feature_request_id: int) -> Literal["feature", "bug"] | None:
        """None: no such request."""
        ...

    async def exists(self, kind: RefType, ref_id: int) -> bool:
        """The PO's selection is checked against the database before the model hears of it."""
        ...


class StoryCard(BaseModel):
    """Where a story stands, for the model and for the chat's approval card."""

    model_config = ConfigDict(frozen=True)

    story_id: int
    feature_request_id: int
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
    async def waiting_for(self, feature_request_id: int) -> StoryCard | None:
        """The newest draft of this request still waiting for the PO, if any (no model call)."""
        ...

    async def draft(self, feature_request_id: int, on_step: OnStep) -> StoryCard:
        """Draft a story (model calls); it waits for the PO's review. `on_step(node)` follows the steps."""
        ...

    async def card(self, story_id: int) -> StoryCard | None: ...


@dataclass(frozen=True)
class ToolEnv:
    """What a tool call may use: the readers, the stories, and this turn's facts."""

    data: AssistantData
    drafts: StoryDrafts
    story_intent: bool = False  # the PO's message of this turn asks for a story
    # The requests a story may be drafted for: named by the PO (the message, the screen's selection) or shown
    # by a tool before this turn read any customer text, so a quote cannot choose which request.
    draftable: frozenset[int] = frozenset()
    drafted: bool = False  # a draft_story already ran in this turn
    on_step: OnStep | None = None

    def with_turn(
        self, *, story_intent: bool, draftable: Iterable[int], drafted: bool, on_step: OnStep
    ) -> "ToolEnv":
        return replace(
            self, story_intent=story_intent, draftable=frozenset(draftable), drafted=drafted, on_step=on_step
        )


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


class ExplainItemArgs(_Args):
    feature_request_id: int = Field(description="id d'une demande (request) déjà vue ou sélectionnée")
    lens: str | None = Field(None, description="lentille stratégique, comme get_ranking")


class GetBugTriageArgs(_Args):
    severity: Literal["S1", "S2", "S3"] | None = Field(None, description="seulement cette sévérité")


class DraftStoryArgs(_Args):
    feature_request_id: int = Field(description="id de la demande (request) à formaliser")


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
            "date": _day(h.received_at),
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
    refs = _merge({"feedback": [h.feedback_id for h in hits]}, {"theme": [t.id for t in of_hits]})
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
    items = []
    for t in shown:
        request = t.feature_request
        items.append(
            {
                "id": t.id,
                "label": model_text(t.label, 120),
                "resume": model_text(t.summary, QUOTE_CHARS),
                "size": t.size,
                "accounts": t.accounts,
                "trend": {
                    "window_days": WINDOW_DAYS,
                    "recent": t.trend.recent,
                    "previous": t.trend.previous,
                    "spike": t.trend.spike,
                },
                "request": None
                if request is None
                else {
                    "id": request.id,
                    "title": model_text(request.title, 120),
                    "kind": request.kind,
                    "matched_ref": request.matched_ref,
                },
                "quote_ids": [q.feedback_id for q in t.quotes],
                "signale_ids": [q.feedback_id for q in t.flagged],
            }
        )
    refs = _merge(
        {"theme": [t.id for t in shown]},
        {"request": [t.feature_request.id for t in shown if t.feature_request]},
        {"feedback": [q.feedback_id for t in shown for q in [*t.quotes, *t.flagged]]},
    )
    return ToolResult(
        data={"total": len(themes), "count": len(items), "items": items}, refs=refs, count=len(items)
    )


async def _ranking(env: ToolEnv, lens: str | None) -> Ranking:
    try:
        return await env.data.ranking(lens)
    except ValueError as e:
        raise ToolError(
            f"lentille inconnue : {lens!r} (croissance_enterprise, retention_smb, ou aucune)"
        ) from e


def _ranked_row(item: RankingItem) -> dict[str, Any]:
    return {
        "rank": item.rank,
        "id": item.feature_request_id,
        "title": model_text(item.title, 120),
        "rice": round(item.rice, 2),
        "reach_accounts": item.reach.accounts,
        "impact_level": item.impact.level,
        "confidence_level": item.confidence.level,
        "effort_points": round(item.effort.points, 1),
        "moscow": item.moscow.category,
        "flags": item.flags,
        "matched_ref": item.matched_ref,
    }


async def get_ranking(args: GetRankingArgs, env: ToolEnv) -> ToolResult:
    ranking = await _ranking(env, args.lens)
    shown = ranking.items[: args.top]
    data: dict[str, Any] = {
        "lens": ranking.lens,
        "scored_on": _day(ranking.scored_at),
        "total": len(ranking.items),
        "count": len(shown),  # « le top 5 »: the rows shown, the ranking's first
        "items": [_ranked_row(i) for i in shown],
        "bugs_set_aside": [
            {"id": b.feature_request_id, "title": model_text(b.title, 120)} for b in ranking.excluded
        ],
    }
    if ranking.run_id is None:
        data["note"] = "aucune priorisation calculée : la PO lance « Calculer » sur l'écran Priorisation"
    refs = _merge(
        {"request": [i.feature_request_id for i in shown]},
        {"request": [b.feature_request_id for b in ranking.excluded]},
    )
    return ToolResult(data=data, refs=refs, count=len(shown))


def _triage_row(view: TriageView) -> dict[str, Any]:
    return {
        "id": view.feature_request_id,
        "title": model_text(view.title, 120),
        "severity": view.severity,
        "blocking": {
            "met": view.blocking.met,
            "accounts": view.blocking.accounts,
            "threshold": view.blocking.threshold,
        },
        "large": {
            "met": view.large.met,
            "accounts": view.large.accounts,
            "enterprise": view.large.enterprise,
            "threshold": view.large.threshold,
        },
        "accounts_by_segment": dict(view.accounts),
        "reports": len(view.reports),
        "report_ids": view.reports[:MAX_REPORTS],
        "set_aside_ids": view.suspicious_excluded,
        "first_report": _day(view.first_report),
        "last_report": _day(view.last_report),
        "trend": {"window_days": WINDOW_DAYS, "recent": view.trend.recent, "previous": view.trend.previous},
    }


def _triage_refs(views: Sequence[TriageView]) -> Refs:
    return _merge(
        {"request": [v.feature_request_id for v in views]},
        {"feedback": [i for v in views for i in [*v.reports[:MAX_REPORTS], *v.suspicious_excluded]]},
    )


async def get_bug_triage(args: GetBugTriageArgs, env: ToolEnv) -> ToolResult:
    views = [v for v in await env.data.triage() if args.severity is None or v.severity == args.severity]
    data = {"count": len(views), "items": [_triage_row(v) for v in views]}
    return ToolResult(data=data, refs=_triage_refs(views), count=len(views))


async def explain_item(args: ExplainItemArgs, env: ToolEnv) -> ToolResult:
    request_id = args.feature_request_id
    ranking = await _ranking(env, args.lens)
    item = next((i for i in ranking.items if i.feature_request_id == request_id), None)
    if item is None:
        bug = next((b for b in ranking.excluded if b.feature_request_id == request_id), None)
        if bug is not None:
            views = [v for v in await env.data.triage() if v.feature_request_id == request_id]
            data = {
                "id": request_id,
                "bug": True,
                "note": "un bug n'est pas classé par RICE : triage de sévérité",
            }
            if views:
                data["triage"] = _triage_row(views[0])
            return ToolResult(data=data, refs=_merge({"request": [request_id]}, _triage_refs(views)), count=1)
        unscored = next((u for u in ranking.unscored if u.feature_request_id == request_id), None)
        if unscored is None:
            raise ToolError(f"la demande {request_id} n'existe pas ou n'est pas classée")
        data = {"id": request_id, "title": model_text(unscored.title, 120), "not_ranked": unscored.reason}
        return ToolResult(data=data, refs={"request": [request_id]}, count=1)

    cited = list(dict.fromkeys(_int_ids([*item.impact.cited_feedback_ids, *item.rationale_cited_ids])))
    rows = {r.id: r for r in await env.data.feedback(cited)} if cited else {}
    quotes = [
        {"id": i, **customer_text(rows[i].key_quote, rows[i].suspicious)}
        for i in cited
        if i in rows and rows[i].key_quote and not rows[i].suspicious
    ][:MAX_QUOTES]
    c = item.confidence
    data = {
        **_ranked_row(item),
        "value": round(item.value, 2),
        "quadrant": item.quadrant,
        "reach": {
            "accounts": item.reach.accounts,
            "by_segment": dict(item.reach.by_segment),
            "value": round(item.reach.value, 2),
            "weighted": item.reach.weighted,
        },
        "impact": {
            "level": item.impact.level,
            "value": round(item.impact.value, 2),
            "justification": model_text(item.impact.justification),
        },
        "confidence": {
            "level": c.level,
            "percent": round(c.value * 100),
            "feedback_counted": c.items,
            "channels": c.channels,
            "single_account_pressure": c.pressure_cap,
        },
        "effort": {
            "points": round(item.effort.points, 1),
            "source": item.effort.source,
            "story_id": item.effort.story_id,
        },
        "moscow": {
            "category": item.moscow.category,
            "ceiling": item.moscow.proposed,
            "reason": item.moscow.reason,
        },
        "rationale": model_text(item.rationale),
        "rationale_stale": item.rationale_stale,
        "cited_feedback_ids": cited,
        "relayed_by_staff_ids": _int_ids(item.relayed_by_staff),
        "set_aside_ids": _int_ids(item.suspicious_excluded),
        "po_overrides": None if item.overrides is None else item.overrides.model_dump(exclude_none=True),
        "quotes": quotes,
    }
    refs = _merge(
        {"request": [request_id]},
        {"feedback": [*cited, *_int_ids(item.relayed_by_staff), *_int_ids(item.suspicious_excluded)]},
        {"story": [item.effort.story_id] if item.effort.story_id else []},
    )
    return ToolResult(data=data, refs=refs, count=1)


def _card_data(card: StoryCard, existing: bool) -> dict[str, Any]:
    return {
        "story_id": card.story_id,
        "feature_request_id": card.feature_request_id,
        "status": card.status,
        "waiting_for_po": card.waiting,
        "title": model_text(card.title, 120),
        "persona": card.persona_id,
        "evidence_ids": list(card.evidence_ids),
        "points": card.points,
        "invest_passed": card.invest_passed,
        "existing_draft": existing,
        "next": "la PO valide, modifie ou rejette ; rien ne part dans Plane sans sa validation",
    }


async def draft_story(args: DraftStoryArgs, env: ToolEnv) -> ToolResult:
    request_id = args.feature_request_id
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
        except FeatureNotFound as e:
            raise ToolError(f"la demande {request_id} n'existe pas") from e
        except (LLMUnavailable, LLMOutputError) as e:
            raise ToolError(
                "la rédaction de la story a échoué (modèle injoignable ou réponse invalide)"
            ) from e
    refs = _merge(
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
                "explain_item",
                "Explique le score d'une demande : facteurs RICE, justification, explication, retours cités, "
                "retours écartés, ajustements de la PO, citations. Pour un bug : son triage.",
                ExplainItemArgs,
            ),
            explain_item,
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
    now: Callable[[], datetime]  # the demo clock (rule 13)

    async def search(
        self, query: str, *, theme_id: int | None, segment: Segment | None, limit: int
    ) -> list[SearchHit]:
        return await self.searcher.search(query, theme_id=theme_id, segment=segment, limit=limit)

    async def themes(self) -> list[ThemeView]:
        band = self.scoring_rules.confidence.neutral_band
        c = self.catalog
        return build_themes(await c.themes(), await c.members(), await c.features(), self.now(), band)

    async def ranking(self, lens: str | None) -> Ranking:
        return await current_ranking(self.ranking_sources, lens)

    async def triage(self) -> list[TriageView]:
        reader = self.triage_reader
        return build_triage(await reader.bugs(), await reader.reports(), self.triage_rules, self.now())

    async def feedback(self, ids: Sequence[int]) -> list[FeedbackRow]:
        return await self.feedback_reader.feedback(ids=ids)

    async def request_kind(self, feature_request_id: int) -> Literal["feature", "bug"] | None:
        async with self.sessions() as session:
            kind = await session.scalar(
                select(FeatureRequest.kind).where(FeatureRequest.id == feature_request_id)
            )
        return None if kind is None else ("bug" if str(kind) == "bug" else "feature")

    async def exists(self, kind: RefType, ref_id: int) -> bool:
        table = {"feedback": Feedback.id, "request": FeatureRequest.id, "theme": Theme.id, "story": Story.id}[
            kind
        ]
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


def _forget(feature_request_id: int, task: "asyncio.Task[StoryOutcome]") -> None:
    if _drafting.get(feature_request_id) is task:
        del _drafting[feature_request_id]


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

    async def waiting_for(self, feature_request_id: int) -> StoryCard | None:
        for item in await list_stories(self._context, "draft"):  # newest first
            if item.feature_request_id == feature_request_id and item.waiting:
                return await self.card(item.story_id)
        return None

    async def draft(self, feature_request_id: int, on_step: OnStep) -> StoryCard:
        """Joins a draft of this request still in flight (a stopped turn's, asked again) rather than start a
        second story; otherwise starts one."""
        loop = asyncio.get_running_loop()
        task = _drafting.get(feature_request_id)
        if task is None or task.done() or task.get_loop() is not loop:
            run = start_story(self._context, feature_request_id, watchers=[_StepWatcher(on_step)])
            task = loop.create_task(run, context=contextvars.Context())
            _drafting[feature_request_id] = task
            task.add_done_callback(partial(_forget, feature_request_id))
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
            feature_request_id=record.feature_request_id,
            status=record.status,
            waiting=waiting,
            title=record.story.title,
            persona_id=record.story.persona_id,
            evidence_ids=tuple(int(i) for i in record.story.evidence_ids),
            points=record.points,
            invest_passed=getattr(invest, "passed", None),
            plane_issue_id=record.plane_issue_id,
        )
