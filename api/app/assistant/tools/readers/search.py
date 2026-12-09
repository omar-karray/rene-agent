"""The v2 set's `search` (ADR-068): one search over every corpus René reads, each through the search the v1
set runs, so the two sets find the same things:

- `feedback`: by meaning (`search_feedback`, pgvector), with the size of the themes the hits belong to: the
  hits are an excerpt, never a count (`extrait`);
- `backlog`: the Plane snapshot by words (`find_backlog`, the ranking `search_backlog` uses);
- `wiki`, `docs`: the knowledge base by meaning (`search_wiki`, `search_docs`), with their notes (English
  fallback, the docs' public wording);
- `request`, `theme`: by words, the score `search_backlog` ranks with (`word_score`: a word in the title
  weighs more than one in the text), best first, then the largest. Both lists are small (dozens) and their
  titles are René's own words: no embedding is needed to find « export » in them.

Every row is an item (`readers/items.py`). A filter the scope does not have is refused (French `ToolError`),
as `list_items` does; `limit` is capped per scope at what the search it wraps allows.
"""

from collections.abc import Callable, Sequence
from typing import Any, Literal

from pydantic import Field, field_validator

from app.assistant.tools import args
from app.assistant.tools.args import CompactArgs, ThemeKey
from app.assistant.tools.env import ToolEnv
from app.assistant.tools.readers import backlog, knowledge
from app.assistant.tools.readers.backlog import StateGroup, find_backlog, word_score
from app.assistant.tools.readers.feedback import SearchFeedbackArgs, search_feedback
from app.assistant.tools.readers.items import items_refs, row_item
from app.assistant.tools.readers.knowledge import SearchKnowledgeArgs, search_docs, search_wiki
from app.assistant.tools.readers.lists import request_row
from app.assistant.tools.readers.objects import theme_row
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.domain.vocabulary import Segment
from app.screens.catalog import RequestRow, ThemeView

Scope = Literal["feedback", "request", "theme", "backlog", "wiki", "docs"]

DEFAULT_LIMIT = 5
LIMITS: dict[Scope, int] = {  # each scope's cap: the cap of the search it wraps
    "feedback": args.MAX_LIMIT,
    "request": 8,
    "theme": 8,
    "backlog": backlog.MAX_ITEMS,
    "wiki": knowledge.LIMIT,
    "docs": knowledge.LIMIT,
}
SCOPE_FILTERS: dict[Scope, tuple[str, ...]] = {
    "feedback": ("theme", "segment"),
    "request": (),
    "theme": (),
    "backlog": ("state", "by_rene"),
    "wiki": (),
    "docs": (),
}
FILTER_NAMES = ("theme", "segment", "state", "by_rene")
NOTHING_NAMED = "aucun {what} ne contient ces mots : essaie un mot plus court, ou list_items(type={type})"


class SearchArgs(CompactArgs):
    query: str = Field(min_length=1, max_length=200, description="les mots du sujet, en français")
    scope: Scope = Field(
        description="feedback (par le sens), request, theme, backlog (Plane), wiki (le wiki interne de "
        "Cadenza : produit, offres, OKR, modules ; « le wiki »), docs (la documentation de René, la tienne : "
        "app, console, méthode ; « ta doc »)"
    )
    theme: ThemeKey | None = Field(None, description="feedback : seulement ce thème, clé TH-<n>")
    segment: Segment | None = Field(None, description="feedback : seulement ce segment")
    state: StateGroup | None = Field(None, description="backlog : seulement cet état")
    by_rene: bool | None = Field(
        None, description="backlog : true, seulement les éléments que René a créés (stories validées)"
    )
    limit: int = Field(DEFAULT_LIMIT, description="résultats, 10 au plus")

    @field_validator("limit")
    @classmethod
    def _floor(cls, value: int) -> int:
        return max(1, value)

    def capped_limit(self) -> int:
        """The limit asked, within the cap of the search the scope wraps."""
        return min(self.limit, LIMITS[self.scope])


def check(args: SearchArgs) -> None:
    """Refuses a filter the scope does not have (French `ToolError`), as `list_items` does."""
    allowed = SCOPE_FILTERS[args.scope]
    for name in FILTER_NAMES:
        if getattr(args, name) is not None and name not in allowed:
            raise ToolError(
                f"le filtre {name} ne s'applique pas à scope={args.scope} ; ses filtres : "
                f"{', '.join(allowed) or 'aucun'}"
            )


def by_words[T](
    query: str, rows: Sequence[T], text: Callable[[T], tuple[str, str]], size: Callable[[T], int]
) -> list[T]:
    """The rows holding a query word, best score first, then the largest (code, rule 1)."""
    scored = [(word_score(query, *text(r)), r) for r in rows]
    return [r for s, r in sorted(scored, key=lambda sr: (-sr[0], -size(sr[1]))) if s > 0]


def _reshaped(result: ToolResult, scope: Scope) -> ToolResult:
    """A v1 search's result with its rows as items, its notes kept."""
    items = [row_item(r) for r in result.data["items"]]
    data = {"scope": scope, **{k: v for k, v in result.data.items() if k != "items"}, "items": items}
    return ToolResult(data=data, refs=result.refs, count=len(items), links=result.links)


def _found(scope: Scope, rows: list[dict[str, Any]], total: int, note: str | None) -> ToolResult:
    """A search by words' result: its rows as items, the total found, `note` when nothing is."""
    items = [row_item(r) for r in rows]
    data: dict[str, Any] = {"scope": scope, "total": total, "count": len(items), "items": items}
    if note is not None and not items:
        data["note"] = note
    return ToolResult(data=data, refs=items_refs(items), count=len(items))


async def _requests(args: SearchArgs, env: ToolEnv, limit: int) -> ToolResult:
    """The requests whose title or description holds a query word (`by_words`)."""

    def text(r: RequestRow) -> tuple[str, str]:
        return r.title, r.description

    found = by_words(args.query, await env.data.requests(), text, lambda r: r.evidence_count)
    rows = [request_row(r) for r in found[:limit]]
    return _found("request", rows, len(found), NOTHING_NAMED.format(what="titre de demande", type="request"))


async def _themes(args: SearchArgs, env: ToolEnv, limit: int) -> ToolResult:
    """The themes whose label or summary holds a query word (`by_words`)."""

    def text(t: ThemeView) -> tuple[str, str]:
        return t.label, t.summary

    found = by_words(args.query, await env.data.themes(), text, lambda t: t.size)
    rows = [theme_row(t) for t in found[:limit]]
    return _found("theme", rows, len(found), NOTHING_NAMED.format(what="thème", type="theme"))


async def _backlog(args: SearchArgs, env: ToolEnv, limit: int) -> ToolResult:
    """The backlog snapshot's items found by words (`find_backlog`), with their links."""
    found = await find_backlog(env, args.query, args.state, args.by_rene)
    items = [row_item(r) for r in found.rows[:limit]]
    data: dict[str, Any] = {
        "scope": "backlog",
        "total": len(found.items),
        "count": len(items),
        "items": items,
    }
    if not items:
        data["note"] = backlog.NOTHING_FOUND
    refs = merge_refs(items_refs(items), found.refs(0, limit))
    return ToolResult(data=data, refs=refs, count=len(items), links=found.links(env, 0, limit))


async def search(args: SearchArgs, env: ToolEnv) -> ToolResult:
    """The scope's search, its rows as items."""
    check(args)
    limit = args.capped_limit()
    match args.scope:
        case "feedback":
            asked = SearchFeedbackArgs(query=args.query, theme=args.theme, segment=args.segment, limit=limit)
            return _reshaped(await search_feedback(asked, env), "feedback")
        case "wiki":
            return _reshaped(
                await search_wiki(SearchKnowledgeArgs(query=args.query, limit=limit), env), "wiki"
            )
        case "docs":
            return _reshaped(
                await search_docs(SearchKnowledgeArgs(query=args.query, limit=limit), env), "docs"
            )
        case "backlog":
            return await _backlog(args, env, limit)
        case "request":
            return await _requests(args, env, limit)
        case "theme":
            return await _themes(args, env, limit)
