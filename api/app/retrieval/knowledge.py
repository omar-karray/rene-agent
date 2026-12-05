"""The knowledge index (TU.4 lane B1, ADR-052): the two public sites, cut into sections, searchable two ways.

**What is indexed, and what never is.** Exactly two folders, both published on a public site (rule 14):
- `seed/docs`, the Cadenza wiki (French), with the wiki site's own file pattern (its README is not a page);
- `docs/site/src/content/docs`, the project's docs site (English at the root, French under `fr/`).
Nothing else: not `docs/*.md` (the brief, tasks, journal, plans and ADR sources are internal), not the dataset
(`seed/data`, `seed/world`), not the prompts. `discover` reads only below those two roots and refuses a file
that resolves outside them (a symlink); a test proves the internal files cannot be reached.

**Indexing** (`plan_index`, then `ChunkStore.write`, run by `app/console_knowledge.py`: by hand, and at API
start-up when the sources moved): every page is cut by `chunking.py`; each chunk is compared with its row
by the natural key `(source, lang, page_slug, anchor)`. A chunk whose `content_hash` changed (or a new one) is
embedded in process (rule 12: no text leaves the container); one that only moved (position, URL, meta) is
rewritten without a new vector; a row whose section is gone is deleted; the rest is untouched. One
transaction: a failed run leaves the index as it was.

**Search** (`KnowledgeSearch.search`): one source and one language per search (the caller decides the
language: B2's tools). Two halves, each a top-`CANDIDATES` list:
- cosine: the query embedded as a *query* (`embed_query`), nearest chunks by cosine distance (HNSW);
- full text: the query's words, stemmed by the language's Postgres configuration, any of them (OR), ranked by
  `ts_rank_cd` on the generated `tsv` (title and heading weigh more than the text).
In `hybrid` mode the two are fused by Reciprocal Rank Fusion (`fusion.rrf`), so no score scale has to be
tuned. **The default is `cosine` alone**, by measurement (ADR-052, `make knowledge-eval`, 2026-12-05, 19 gold
queries): recall@5 cosine 100 %, full text 68 %, hybrid 89 %; any-word full text brings noise that pushes
right sections out of the top 5. The other two modes stay for the eval, which re-measures them as the sources
grow.

A hit carries its id, page title, heading, an excerpt of at most `EXCERPT_CHARS` characters, its public URL
and both halves' ranks and scores (a half not run leaves them empty). A release note's date is computed at
search time from the demo clock (`days_ago`, rule 13).

**State and check.** `read_state` reads and cuts the sources and compares them with the table's hashes,
without the model: the console's Knowledge status and the start-up refresh read it. `knowledge_check`
(`make knowledge-check`, the console's « Knowledge index » check) fails on any stale, missing or orphan row.
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol, get_args

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Text, cast, delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import REGCONFIG, TSQUERY, insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql import Select

from app.core.checks import CheckLine, timed
from app.core.embeddings import Embedder, Vector
from app.core.settings import Settings
from app.db.models import TEXT_SEARCH_CONFIG, KnowledgeChunk
from app.retrieval.chunking import TOP, Chunk, Lang, Page, Source, chunk_page, front_matter
from app.retrieval.fusion import rrf

Key = tuple[str, str, str, str]  # (source, lang, page_slug, anchor): the table's unique key
Mode = Literal["hybrid", "cosine", "fulltext"]
MODES: tuple[Mode, ...] = get_args(Mode)
CANDIDATES = 20  # each half's top-k before fusion: well past the 5 a tool shows
MAX_LIMIT = 10
EXCERPT_CHARS = 700


class KnowledgeSourceError(Exception):
    """A source folder is missing, or a file would be read from outside the two public roots."""


# ── Sources: the two public sites, and nothing else ─────────────────────────────────────────────────


@dataclass(frozen=True)
class SourceRoot:
    source: Source
    root: str  # relative to the repository (`/repo` in copilot-api, which mounts docs/ and seed/ read-only)
    patterns: tuple[str, ...]


SOURCES = (
    # the wiki site's own pattern (seed/site/src/wiki-source.mjs WIKI_PATTERN): numbered books and pages
    SourceRoot("wiki", "seed/docs", ("[0-9][0-9]-*/[0-9][0-9]-*.md",)),
    SourceRoot("docs", "docs/site/src/content/docs", ("**/*.md", "**/*.mdx")),
)
_NUMBERED = re.compile(r"^\d{2}-")


def discover(repo_dir: Path) -> list[tuple[SourceRoot, Path, Path]]:
    """(source, its root, a page file) for every page, sorted; fails closed on a file outside its root."""
    found: list[tuple[SourceRoot, Path, Path]] = []
    for source in SOURCES:
        root = (repo_dir / source.root).resolve()
        if not root.is_dir():
            raise KnowledgeSourceError(f"{source.root} not found under {repo_dir}")
        paths = {p.resolve() for pattern in source.patterns for p in root.glob(pattern) if p.is_file()}
        for path in sorted(paths):
            if not path.is_relative_to(root):
                raise KnowledgeSourceError(f"{path} resolves outside {source.root}: refused")
            found.append((source, root, path))
    return found


def read_page(source: SourceRoot, root: Path, path: Path) -> Page:
    """Who a file is on its public site: language, page slug and URL path."""
    text = path.read_text(encoding="utf-8")
    relative = path.relative_to(root)
    if source.source == "wiki":  # 02-produit/03-vue-gantt.md → /produit/module-vue-gantt/ (wiki-source.mjs)
        slug = front_matter(text)[0].get("slug")
        if not isinstance(slug, str) or not slug:
            raise KnowledgeSourceError(f"{source.root}/{relative}: front matter has no slug")
        book = _NUMBERED.sub("", relative.parts[0])
        return Page("wiki", "fr", slug, f"/{book}/{slug}/", text)
    parts = list(relative.with_suffix("").parts)  # fr/product/assistant.mdx → /fr/product/assistant/
    lang: Lang = "fr" if parts[0] == "fr" else "en"
    parts = parts[1:] if lang == "fr" else parts
    if parts and parts[-1] == "index":
        parts = parts[:-1]
    slug = "/".join(parts)
    url_path = "/" + ("fr/" if lang == "fr" else "") + (f"{slug}/" if slug else "")
    return Page("docs", lang, slug or "index", url_path, text)


def read_pages(repo_dir: Path) -> list[Page]:
    return [read_page(source, root, path) for source, root, path in discover(repo_dir)]


def build_chunks(pages: Sequence[Page]) -> list[Chunk]:
    return [chunk for page in pages for chunk in chunk_page(page)]


# ── Indexing: what changes, decided in code ─────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Stored:
    """What the indexer compares in a row (the vector and the text are covered by `content_hash`)."""

    content_hash: str
    position: int
    url_path: str
    meta: Mapping[str, Any]


@dataclass(frozen=True)
class IndexPlan:
    add: tuple[Chunk, ...]  # no row yet: embedded and inserted
    change: tuple[Chunk, ...]  # its text, heading or title changed: embedded again
    refresh: tuple[Chunk, ...]  # same text, moved or relabelled: rewritten, vector kept
    remove: tuple[Key, ...]  # a row whose section is gone
    unchanged: int

    @property
    def to_embed(self) -> tuple[Chunk, ...]:
        return self.add + self.change

    @property
    def stale(self) -> int:
        return len(self.change) + len(self.refresh)


def plan_index(chunks: Sequence[Chunk], stored: Mapping[Key, Stored]) -> IndexPlan:
    keys = [c.key for c in chunks]
    if len(set(keys)) != len(keys):
        raise ValueError("two chunks share a key: the index would keep only one")
    add: list[Chunk] = []
    change: list[Chunk] = []
    refresh: list[Chunk] = []
    for chunk in chunks:
        row = stored.get(chunk.key)
        if row is None:
            add.append(chunk)
        elif row.content_hash != chunk.content_hash:
            change.append(chunk)
        elif (row.position, row.url_path, dict(row.meta)) != (
            chunk.position,
            chunk.url_path,
            dict(chunk.meta),
        ):
            refresh.append(chunk)
    remove = tuple(sorted(set(stored) - set(keys)))
    unchanged = len(chunks) - len(add) - len(change) - len(refresh)
    return IndexPlan(tuple(add), tuple(change), tuple(refresh), remove, unchanged)


@dataclass(frozen=True)
class IndexState:
    """The index against its sources now: what a rebuild would do, read without doing it (no model)."""

    pages: int
    sections: int  # chunks the sources give now
    rows: int  # rows in the table
    stale: int  # changed (to embed again) or only moved (rewritten, vector kept)
    missing: int  # no row yet
    orphan: int  # a row whose section is gone
    to_embed: int  # vectors a rebuild would compute: missing and changed

    @property
    def up_to_date(self) -> bool:
        return not (self.stale or self.missing or self.orphan)


def index_state(pages: int, chunks: Sequence[Chunk], stored: Mapping[Key, Stored]) -> IndexState:
    plan = plan_index(chunks, stored)
    return IndexState(
        pages=pages,
        sections=len(chunks),
        rows=len(stored),
        stale=plan.stale,
        missing=len(plan.add),
        orphan=len(plan.remove),
        to_embed=len(plan.to_embed),
    )


def read_chunks(repo_dir: Path) -> tuple[int, list[Chunk]]:
    """(pages, their chunks): file reads and chunking, synchronous: async code calls it via `to_thread`."""
    pages = read_pages(repo_dir)
    return len(pages), build_chunks(pages)


async def read_state(repo_dir: Path, store: ChunkStore) -> IndexState:
    """The sources read and cut now, compared with the table's hashes: cheap (no model, no vector read)."""
    pages, chunks = await asyncio.to_thread(read_chunks, repo_dir)
    return index_state(pages, chunks, await store.stored())


def embed_chunks(chunks: Sequence[Chunk], embedder: Embedder) -> dict[Key, Vector]:
    """The chunks' vectors as *documents*, in process (rule 12). CPU-bound: called through `to_thread`."""
    vectors = embedder.embed([c.embed_text for c in chunks])
    return {c.key: v for c, v in zip(chunks, vectors, strict=True)}


class ChunkStore(Protocol):
    async def stored(self) -> dict[Key, Stored]: ...

    async def write(self, plan: IndexPlan, vectors: Mapping[Key, Vector]) -> None:
        """Applies the plan in one transaction; `vectors` holds one per chunk of `plan.to_embed`."""
        ...


_KEY_NAMES = ("source", "lang", "page_slug", "anchor")


def _key_columns() -> Any:
    return tuple_(*(getattr(KnowledgeChunk, name) for name in _KEY_NAMES))


def _row(chunk: Chunk) -> dict[str, Any]:
    return {
        "source": chunk.source,
        "lang": chunk.lang,
        "page_slug": chunk.page_slug,
        "page_title": chunk.page_title,
        "anchor": chunk.anchor,
        "heading": chunk.heading,
        "position": chunk.position,
        "text": chunk.text,
        "url_path": chunk.url_path,
        "meta": dict(chunk.meta),
        "content_hash": chunk.content_hash,
    }


def upsert(rows: Sequence[Mapping[str, Any]]) -> Any:
    """Insert, or overwrite the row of the same natural key: a section keeps its id across re-indexes."""
    statement = insert(KnowledgeChunk).values(list(rows))
    fresh = {name: statement.excluded[name] for name in rows[0] if name not in _KEY_NAMES}
    return statement.on_conflict_do_update(
        index_elements=list(_KEY_NAMES), set_=fresh | {"indexed_at": func.now()}
    )


class SqlChunkStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def stored(self) -> dict[Key, Stored]:
        c = KnowledgeChunk
        query = select(
            c.source, c.lang, c.page_slug, c.anchor, c.content_hash, c.position, c.url_path, c.meta
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return {(s, la, p, a): Stored(h, pos, url, meta) for s, la, p, a, h, pos, url, meta in rows}

    async def write(self, plan: IndexPlan, vectors: Mapping[Key, Vector]) -> None:
        c = KnowledgeChunk
        async with self._sessions() as session, session.begin():
            if plan.remove:
                await session.execute(delete(c).where(_key_columns().in_(plan.remove)))
            if plan.to_embed:
                await session.execute(
                    upsert([_row(ch) | {"embedding": vectors[ch.key]} for ch in plan.to_embed])
                )
            for chunk in plan.refresh:
                await session.execute(
                    update(c)
                    .where(_key_columns() == chunk.key)
                    .values(
                        position=chunk.position,
                        url_path=chunk.url_path,
                        meta=dict(chunk.meta),
                        indexed_at=func.now(),
                    )
                )


# ── Search ──────────────────────────────────────────────────────────────────────────────────────────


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
    excerpt: str  # at most EXCERPT_CHARS characters
    url: str  # the public page, opened at the section's heading
    released_on: date | None  # a release note's date: the demo clock minus its `days_ago`
    score: float  # the fused score (RRF): only its order means something
    cosine_rank: int | None  # rank in each half (from 1); None: not in that half's top CANDIDATES
    text_rank: int | None
    similarity: float | None  # 1 - cosine distance
    text_score: float | None  # ts_rank_cd


class ChunkQueries(Protocol):
    async def nearest(self, vector: Vector, source: Source, lang: Lang, k: int) -> list[tuple[int, float]]:
        """(id, cosine distance), closest first."""
        ...

    async def matching(self, query: str, source: Source, lang: Lang, k: int) -> list[tuple[int, float]]:
        """(id, full-text rank), best first; only chunks holding at least one of the query's words."""
        ...

    async def fetch(self, ids: Sequence[int]) -> dict[int, StoredChunk]: ...


def nearest_query(vector: Vector, source: Source, lang: Lang, k: int) -> Select[Any]:
    distance = KnowledgeChunk.embedding.cosine_distance(vector)
    return (
        select(KnowledgeChunk.id, distance)
        .where(KnowledgeChunk.source == source, KnowledgeChunk.lang == lang)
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


def matching_query(query: str, source: Source, lang: Lang, k: int) -> Select[Any]:
    terms = any_word(query, lang)
    rank = func.ts_rank_cd(KnowledgeChunk.tsv, terms)
    return (
        select(KnowledgeChunk.id, rank)
        .where(
            KnowledgeChunk.source == source, KnowledgeChunk.lang == lang, KnowledgeChunk.tsv.op("@@")(terms)
        )
        .order_by(rank.desc(), KnowledgeChunk.id)
        .limit(k)
    )


class SqlChunkQueries:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def nearest(self, vector: Vector, source: Source, lang: Lang, k: int) -> list[tuple[int, float]]:
        async with self._sessions() as session:
            rows = (await session.execute(nearest_query(vector, source, lang, k))).tuples()
            return [(i, float(d)) for i, d in rows]

    async def matching(self, query: str, source: Source, lang: Lang, k: int) -> list[tuple[int, float]]:
        async with self._sessions() as session:
            rows = (await session.execute(matching_query(query, source, lang, k))).tuples()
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
    def __init__(
        self,
        queries: ChunkQueries,
        embedder: Callable[[], Embedder],
        settings: Settings,
        clock: Callable[[], datetime],
    ) -> None:
        self._queries = queries
        self._embedder = embedder
        self._settings = settings
        self._clock = clock

    async def search(
        self, query: str, *, source: Source, lang: Lang, limit: int = 5, mode: Mode = "cosine"
    ) -> list[KnowledgeHit]:
        limit = max(1, min(limit, MAX_LIMIT))
        near: list[tuple[int, float]] = []
        words: list[tuple[int, float]] = []
        if mode in ("hybrid", "cosine"):
            vector = await asyncio.to_thread(self._embedder().embed_query, query)  # CPU-bound: off the loop
            near = await self._queries.nearest(vector, source, lang, CANDIDATES)
        if mode in ("hybrid", "fulltext"):
            words = await self._queries.matching(query, source, lang, CANDIDATES)
        fused = rrf({"cosine": [i for i, _ in near], "text": [i for i, _ in words]})[:limit]
        rows = await self._queries.fetch([f.id for f in fused])
        distance, rank = dict(near), dict(words)
        now = self._clock()
        return [
            KnowledgeHit(
                id=f.id,
                source=row.source,
                lang=row.lang,
                page_slug=row.page_slug,
                page_title=row.page_title,
                heading=row.heading,
                anchor=row.anchor,
                excerpt=excerpt(row.text),
                url=public_url(self._settings, row.source, row.url_path, str(row.meta.get("fragment", TOP))),
                released_on=released_on(row.meta, now),
                score=round(f.score, 6),
                cosine_rank=f.ranks.get("cosine"),
                text_rank=f.ranks.get("text"),
                similarity=round(1 - distance[f.id], 4) if f.id in distance else None,
                text_score=round(rank[f.id], 4) if f.id in rank else None,
            )
            for f in fused
            if (row := rows.get(f.id)) is not None  # a row deleted by a re-index between the two queries
        ]


# ── Check ───────────────────────────────────────────────────────────────────────────────────────────


class IndexStale(Exception):
    pass


def describe(chunks: Sequence[Chunk]) -> str:
    """« wiki fr 251, docs en 290, docs fr 312 »: chunks by source and language, the wiki first."""
    counts = Counter(f"{chunk.source} {chunk.lang}" for chunk in chunks)
    return ", ".join(f"{name} {counts[name]}" for name in sorted(counts, key=lambda n: (n[:4] != "wiki", n)))


async def knowledge_check(repo_dir: Path, store: ChunkStore, queries: ChunkQueries) -> list[CheckLine]:
    """sources (the pages read now), freshness (the table against them), full text (one probe query)."""
    found: dict[str, tuple[int, list[Chunk]]] = {}

    async def sources() -> str:
        pages, chunks = found["sources"] = read_chunks(repo_dir)
        roots = " and ".join(s.root for s in SOURCES)
        return f"{pages} pages, {len(chunks)} chunks ({describe(chunks)}), only under {roots}"

    async def freshness() -> str:
        if "sources" not in found:
            raise IndexStale("the sources could not be read")
        state = index_state(*found["sources"], await store.stored())
        detail = f"{state.rows} rows: {state.stale} stale, {state.missing} missing, {state.orphan} orphan"
        if not state.up_to_date:
            raise IndexStale(
                f"{detail}; rebuild it (make knowledge-index, or Rebuild on the console's Knowledge card)"
            )
        return detail + ", in step with the sources"

    async def full_text() -> str:
        hits = await queries.matching("Gantt", "wiki", "fr", 3)
        if not hits:
            raise IndexStale("« Gantt » finds no wiki section by full text")
        return f"« Gantt » finds {len(hits)} wiki sections by full text (french configuration)"

    return [
        await timed("sources", sources),
        await timed("freshness", freshness),
        await timed("full text", full_text),
    ]
