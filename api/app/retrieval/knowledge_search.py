"""The knowledge service (ADR-052, ADR-059): one search over the knowledge index, for every reader of it.

The index (`app/retrieval/knowledge.py`) holds the two public sites cut into sections. Two consumers read it
through this one service, so they cannot disagree on what the documentation says:
- René's chat: `search_wiki`, `search_docs` and `get_object("wiki:123")` (`graphs/assistant_knowledge.py`);
- the analysis's grounding stage (`analysis/grounding`): each need checked against the wiki's sections, the
  sections it rests on kept as evidence (rule 5), so a verdict cites what René's chat can open.

**Search** (`KnowledgeSearch`): one source and one language per search (the caller decides). Two entries:
- `search(text, …)`: the text embedded as a *query* (`embed_query`, EmbeddingGemma's query prompt; the
  sections are documents), then the cosine half; in `hybrid` and `fulltext` modes, the full-text half too
  (the query's words, stemmed by the language's Postgres configuration, any of them, ranked by `ts_rank_cd`),
  fused by Reciprocal Rank Fusion (`fusion.rrf`), so no score scale has to be tuned;
- `nearest(vector, …)`: a query vector the caller already embedded, cosine only.
**The default is `cosine` alone**, by measurement (ADR-052, `make knowledge-eval`, 2026-12-05, 19 gold
queries): recall@5 cosine 100 %, full text 68 %, hybrid 89 %; any-word full text brings noise that pushes
right sections out of the top 5. The other two modes stay for the eval, which re-measures them as the sources
grow. The model server off, the query cannot be embedded: `EmbeddingError`, and the caller says so (René's
tools: ADR-055) or stops (the grounding stage).

**What René searches** (`leave_out`): the docs site keeps version 1's pages under `legacy/` (about half the
docs sections, written before analysis v2: grouping thresholds, steps and screens that are no longer so).
René's search leaves them out at query time (`RENE_LEAVES_OUT`, page-slug prefixes per source, a SQL
condition of both halves), so the current pages fill his top k; the index keeps them (no re-index), and the
console, the knowledge eval and the grounding stage search everything. A legacy section already known by its
id still opens (`section`): leaving out is a search rule, not a deletion.

A hit carries its id, page title, heading, an excerpt (at most `EXCERPT_CHARS` characters by default; a
caller that reads sections whole asks for more), its public URL, its rank and both halves' scores
(`similarity` is 1 - cosine distance; a half not run leaves its fields empty). A release note's date is
computed at search time from the demo clock (`days_ago`, rule 13).

**Finding a section by its heading** (`KnowledgeSearch.headed`, lane E3a): code knows which section states
a rule (a `get_method` topic's section on the method page, its title being the heading) or a module's limits
(the wiki's « <Module> : limites connues »); it looks the section up by its exact heading, never by meaning,
René's leave-outs applied, and cites it by id (`SectionLink`) without reading it.

**Reading one section** (`KnowledgeSearch.section`): a section by its id, whole, with its public URL, its date
if a release note's, and the headings of its page's sections in order: what René's `get_object("wiki:123")`
shows and `GET /knowledge/chunks/{id}` returns. A section's public URL is built in `public_url` only, from the
two sites' configured addresses (rule 14).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Literal, Protocol, get_args

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, Text, cast, func, select
from sqlalchemy.dialects.postgresql import REGCONFIG, TSQUERY
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql import Select

from app.core.embeddings import Embedder, Vector
from app.core.settings import Settings
from app.db.models import TEXT_SEARCH_CONFIG, KnowledgeChunk
from app.retrieval.chunking import TOP, Lang, Source
from app.retrieval.fusion import Fused, rrf

Mode = Literal["hybrid", "cosine", "fulltext"]
MODES: tuple[Mode, ...] = get_args(Mode)
CANDIDATES = 20  # each half's top-k before fusion: well past the 5 a tool shows
MAX_LIMIT = 10
EXCERPT_CHARS = 700
LEGACY = "legacy/"  # the docs site's version 1 pages (`docs/site/src/content/docs/legacy/`, and `fr/legacy/`)
# The page-slug prefixes René's search leaves out, per source: the docs' v1 history, never the wiki's.
RENE_LEAVES_OUT: Mapping[Source, tuple[str, ...]] = {"docs": (LEGACY,)}


@dataclass(frozen=True)
class StoredChunk:
    id: int
    source: Source
    lang: Lang
    page_slug: str
    page_title: str
    anchor: str
    heading: str
    text: str
    url_path: str
    meta: Mapping[str, Any]


class KnowledgeHit(BaseModel):
    """One section found, best first: what B2's tools show and cite (`wiki:<id>`, `doc:<id>`)."""

    model_config = ConfigDict(frozen=True)

    id: int
    source: Source
    lang: Lang
    page_slug: str
    page_title: str
    heading: str
    anchor: str
    excerpt: str  # at most EXCERPT_CHARS characters, or the `excerpt_chars` its caller asked for
    url_path: str  # the page's path on its site (`/produit/module-vue-gantt/`)
    url: str  # the public page, opened at the section's heading
    released_on: date | None  # a release note's date: the demo clock minus its `days_ago`
    score: float  # the fused score (RRF): only its order means something
    cosine_rank: int | None  # rank in each half (from 1); None: not in that half's top CANDIDATES
    text_rank: int | None
    similarity: float | None  # 1 - cosine distance
    text_score: float | None  # ts_rank_cd


class PageSection(BaseModel):
    """A section of a page by its id and heading: what a reader may open next."""

    model_config = ConfigDict(frozen=True)

    id: int
    heading: str


class KnowledgeSection(BaseModel):
    """One section read whole (lane B2): what `get_object("wiki:123")` shows and `GET /knowledge/chunks/{id}`
    returns. Published text only: both sources are public sites (rule 14)."""

    model_config = ConfigDict(frozen=True)

    id: int
    source: Source
    lang: Lang
    page_slug: str
    page_title: str
    heading: str
    anchor: str
    text: str
    url_path: str  # the page's path on its site (`/produit/module-vue-gantt/`)
    url: str  # the public page, opened at the section's heading
    released_on: date | None  # a release note's date: the demo clock minus its `days_ago`
    page_sections: tuple[PageSection, ...]  # every section of its page, in the page's order, itself included


class SectionLink(BaseModel):
    """A section found by its heading (`KnowledgeSearch.headed`): what a tool cites (`doc:<id>`, `wiki:<id>`)
    and the chip opens, without its text."""

    model_config = ConfigDict(frozen=True)

    id: int
    source: Source
    page_slug: str
    page_title: str
    heading: str
    url: str  # the public page, opened at the section's heading


class ChunkQueries(Protocol):
    async def nearest(
        self, vector: Vector, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        """(id, cosine distance), closest first; no section whose page slug starts with a `leave_out`."""
        ...

    async def matching(
        self, query: str, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        """(id, full-text rank), best first; only chunks holding at least one of the query's words, none whose
        page slug starts with a `leave_out`."""
        ...

    async def fetch(self, ids: Sequence[int]) -> dict[int, StoredChunk]: ...

    async def page(self, source: Source, lang: Lang, page_slug: str) -> list[tuple[int, str]]:
        """(id, heading) of every section of one page, in the page's order."""
        ...

    async def headed(
        self,
        source: Source,
        lang: Lang,
        headings: Collection[str],
        *,
        page_slug: str | None = None,
        leave_out: Sequence[str] = (),
    ) -> list[int]:
        """The ids of the sections whose heading is one of `headings` (on `page_slug` only, when given), none
        whose page slug starts with a `leave_out`, by page then position."""
        ...


def scope(source: Source, lang: Lang, leave_out: Sequence[str] = ()) -> list[ColumnElement[bool]]:
    """One source, one language, and no page whose slug starts with a `leave_out` prefix."""
    c = KnowledgeChunk
    return [
        c.source == source,
        c.lang == lang,
        *(c.page_slug.not_like(f"{p}%") for p in leave_out),  # a prefix holds no LIKE wildcard
    ]


def nearest_query(
    vector: Vector, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
) -> Select[Any]:
    distance = KnowledgeChunk.embedding.cosine_distance(vector)
    return (
        select(KnowledgeChunk.id, distance)
        .where(*scope(source, lang, leave_out))
        .order_by(distance, KnowledgeChunk.id)
        .limit(k)
    )


def any_word(query: str, lang: Lang) -> Any:
    """The query's words, stemmed and stripped of stop words by the language's configuration, joined by OR.

    `plainto_tsquery` alone joins them by AND: a question in plain words (« peut-on exporter le Gantt ? »)
    would then match only a section holding every word. Its output is rewritten `&` → `|` and cast back as is
    (not re-parsed, so the stems are not stemmed twice). The ranking rewards sections holding more of them.
    """
    words = func.plainto_tsquery(cast(TEXT_SEARCH_CONFIG[lang], REGCONFIG), query)
    return cast(func.replace(cast(words, Text), "&", "|"), TSQUERY)


def matching_query(
    query: str, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
) -> Select[Any]:
    terms = any_word(query, lang)
    rank = func.ts_rank_cd(KnowledgeChunk.tsv, terms)
    return (
        select(KnowledgeChunk.id, rank)
        .where(*scope(source, lang, leave_out), KnowledgeChunk.tsv.op("@@")(terms))
        .order_by(rank.desc(), KnowledgeChunk.id)
        .limit(k)
    )


def page_query(source: Source, lang: Lang, page_slug: str) -> Select[int, str]:
    c = KnowledgeChunk
    return (
        select(c.id, c.heading)
        .where(c.source == source, c.lang == lang, c.page_slug == page_slug)
        .order_by(c.position, c.id)
    )


def headed_query(
    source: Source,
    lang: Lang,
    headings: Collection[str],
    *,
    page_slug: str | None = None,
    leave_out: Sequence[str] = (),
) -> Select[int]:
    c = KnowledgeChunk
    on_page = [c.page_slug == page_slug] if page_slug is not None else []
    return (
        select(c.id)
        .where(*scope(source, lang, leave_out), c.heading.in_(list(headings)), *on_page)
        .order_by(c.page_slug, c.position, c.id)
    )


class SqlChunkQueries:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def nearest(
        self, vector: Vector, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        statement = nearest_query(vector, source, lang, k, leave_out=leave_out)
        async with self._sessions() as session:
            rows = (await session.execute(statement)).tuples()
            return [(i, float(d)) for i, d in rows]

    async def matching(
        self, query: str, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        statement = matching_query(query, source, lang, k, leave_out=leave_out)
        async with self._sessions() as session:
            rows = (await session.execute(statement)).tuples()
            return [(i, float(r)) for i, r in rows]

    async def fetch(self, ids: Sequence[int]) -> dict[int, StoredChunk]:
        c = KnowledgeChunk
        columns = (
            c.id,
            c.source,
            c.lang,
            c.page_slug,
            c.page_title,
            c.anchor,
            c.heading,
            c.text,
            c.url_path,
            c.meta,
        )
        async with self._sessions() as session:
            rows = (await session.execute(select(*columns).where(c.id.in_(ids)))).tuples()
            return {row[0]: StoredChunk(*row) for row in rows}

    async def page(self, source: Source, lang: Lang, page_slug: str) -> list[tuple[int, str]]:
        async with self._sessions() as session:
            return list((await session.execute(page_query(source, lang, page_slug))).tuples())

    async def headed(
        self,
        source: Source,
        lang: Lang,
        headings: Collection[str],
        *,
        page_slug: str | None = None,
        leave_out: Sequence[str] = (),
    ) -> list[int]:
        if not headings:
            return []
        statement = headed_query(source, lang, headings, page_slug=page_slug, leave_out=leave_out)
        async with self._sessions() as session:
            return list((await session.scalars(statement)).all())


def excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    """The text, or its first words up to `limit` characters, ellipsis included."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    space = cut.rfind(" ")
    return (cut[:space] if space > limit // 2 else cut).rstrip() + "…"


def public_url(settings: Settings, source: Source, url_path: str, fragment: str) -> str:
    base = (settings.cadenza_wiki_url if source == "wiki" else settings.docs_site_url).rstrip("/")
    return base + url_path + ("" if fragment == TOP else f"#{fragment}")


def released_on(meta: Mapping[str, Any], now: datetime) -> date | None:
    days = meta.get("days_ago")
    return (now - timedelta(days=days)).date() if isinstance(days, int) else None


class KnowledgeSearch:
    """The one search over the knowledge index (the module's note): René's tools and the grounding stage."""

    def __init__(
        self,
        queries: ChunkQueries,
        embedder: Callable[[], Embedder],
        settings: Settings,
        clock: Callable[[], datetime],
        leave_out: Mapping[Source, Sequence[str]] | None = None,
    ) -> None:
        """`leave_out`: page-slug prefixes per source this search never returns (René's: `RENE_LEAVES_OUT`);
        None: every section."""
        self._queries = queries
        self._embedder = embedder
        self._settings = settings
        self._clock = clock
        self._leave_out = {s: tuple(p) for s, p in (leave_out or {}).items()}

    async def search(
        self,
        query: str,
        *,
        source: Source,
        lang: Lang,
        limit: int = 5,
        mode: Mode = "cosine",
        excerpt_chars: int = EXCERPT_CHARS,
    ) -> list[KnowledgeHit]:
        """The sections nearest `query` (a text, embedded here as a query), best first."""
        near: list[tuple[int, float]] = []
        words: list[tuple[int, float]] = []
        out = self._leave_out.get(source, ())
        if mode in ("hybrid", "cosine"):
            vector = await asyncio.to_thread(self._embedder().embed_query, query)  # blocking: off the loop
            near = await self._queries.nearest(vector, source, lang, CANDIDATES, leave_out=out)
        if mode in ("hybrid", "fulltext"):
            words = await self._queries.matching(query, source, lang, CANDIDATES, leave_out=out)
        return await self._hits(near, words, limit, excerpt_chars)

    async def nearest(
        self,
        vector: Vector,
        *,
        source: Source,
        lang: Lang,
        limit: int = 5,
        excerpt_chars: int = EXCERPT_CHARS,
    ) -> list[KnowledgeHit]:
        """The sections nearest a query vector the caller embedded (`Embedder.embed_query`), best first."""
        out = self._leave_out.get(source, ())
        near = await self._queries.nearest(vector, source, lang, CANDIDATES, leave_out=out)
        return await self._hits(near, [], limit, excerpt_chars)

    async def _hits(
        self, near: list[tuple[int, float]], words: list[tuple[int, float]], limit: int, excerpt_chars: int
    ) -> list[KnowledgeHit]:
        """The halves fused by rank (one half alone keeps its own order), cut to `limit`, read back."""
        limit = max(1, min(limit, MAX_LIMIT))
        fused = rrf({"cosine": [i for i, _ in near], "text": [i for i, _ in words]})[:limit]
        rows = await self._queries.fetch([f.id for f in fused])
        distance, rank = dict(near), dict(words)
        now = self._clock()
        return [
            self._hit(f, row, distance, rank, now, excerpt_chars)
            for f in fused
            if (row := rows.get(f.id)) is not None  # a row deleted by a re-index between the two queries
        ]

    def _hit(
        self,
        f: Fused,
        row: StoredChunk,
        distance: Mapping[int, float],
        rank: Mapping[int, float],
        now: datetime,
        excerpt_chars: int,
    ) -> KnowledgeHit:
        return KnowledgeHit(
            id=f.id,
            source=row.source,
            lang=row.lang,
            page_slug=row.page_slug,
            page_title=row.page_title,
            heading=row.heading,
            anchor=row.anchor,
            excerpt=excerpt(row.text, excerpt_chars),
            url_path=row.url_path,
            url=self._url(row),
            released_on=released_on(row.meta, now),
            score=round(f.score, 6),
            cosine_rank=f.ranks.get("cosine"),
            text_rank=f.ranks.get("text"),
            similarity=round(1 - distance[f.id], 4) if f.id in distance else None,
            text_score=round(rank[f.id], 4) if f.id in rank else None,
        )

    async def section(self, section_id: int) -> KnowledgeSection | None:
        """The section `section_id`, whole, with its page's headings; None: no such section (or re-indexed
        away)."""
        row = (await self._queries.fetch([section_id])).get(section_id)
        if row is None:
            return None
        page = await self._queries.page(row.source, row.lang, row.page_slug)
        return KnowledgeSection(
            id=row.id,
            source=row.source,
            lang=row.lang,
            page_slug=row.page_slug,
            page_title=row.page_title,
            heading=row.heading,
            anchor=row.anchor,
            text=row.text,
            url_path=row.url_path,
            url=self._url(row),
            released_on=released_on(row.meta, self._clock()),
            page_sections=tuple(PageSection(id=i, heading=h) for i, h in page),
        )

    async def headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        """The sections whose heading is exactly one of `headings` (on `page_slug` only, when given), this
        search's leave-outs applied, by page then position: a section code names, cited without being read."""
        out = self._leave_out.get(source, ())
        ids = await self._queries.headed(source, lang, headings, page_slug=page_slug, leave_out=out)
        rows = await self._queries.fetch(ids)
        return [
            SectionLink(
                id=row.id,
                source=row.source,
                page_slug=row.page_slug,
                page_title=row.page_title,
                heading=row.heading,
                url=self._url(row),
            )
            for i in ids
            if (row := rows.get(i)) is not None  # re-indexed away between the two queries
        ]

    def _url(self, row: StoredChunk) -> str:
        return public_url(self._settings, row.source, row.url_path, str(row.meta.get("fragment", TOP)))
