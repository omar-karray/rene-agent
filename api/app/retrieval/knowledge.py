"""The knowledge index (TU.4 lane B1, ADR-052): the two public sites, cut into sections, searchable two ways.

**What is indexed, and what never is.** Exactly two folders, both published on a public site (rule 14):
- `seed/docs`, the Cadenza wiki (French), with the wiki site's own file pattern (its README is not a page);
- `docs/site/src/content/docs`, the project's docs site (English at the root, French under `fr/`).
Nothing else: not `docs/*.md` (the brief, tasks, journal, plans and ADR sources are internal), not the dataset
(`seed/data`, `seed/world`), not the prompts. `discover` reads only below those two roots and refuses a file
that resolves outside them (a symlink); a test proves the internal files cannot be reached.

**Indexing** (`plan_index`, then `ChunkStore.write`, run by `app/console/knowledge.py`: by hand, and at API
start-up when the sources moved): every page is cut by `chunking.py`; each chunk is compared with its row
by the natural key `(source, lang, page_slug, anchor)`. A chunk whose `content_hash` changed (or a new one) is
embedded by the configured embedder (the self-hosted model server, or in process; never a cloud API, rule
12, ADR-055); one that only moved (position, URL, meta) is rewritten without a new vector; a row whose section
is gone is deleted; the rest is untouched. Every vector is computed before the one write transaction: a run
whose embedder fails (the model server off) fails, and leaves the index as it was.

**Search** lives in `app/retrieval/knowledge_search.py` (`KnowledgeSearch`, ADR-059): the one service René's
tools and the analysis's grounding stage read the index through.

**State and check.** `read_state` reads and cuts the sources and compares them with the table's hashes,
without the model: the console's Knowledge status and the start-up refresh read it. `knowledge_check`
(`make knowledge-check`, the console's « Knowledge index » check) fails on any stale, missing or orphan row.
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.checks import CheckLine, timed
from app.core.embeddings import Embedder, Vector
from app.db.models import KnowledgeChunk
from app.retrieval.chunking import Chunk, Lang, Page, Source, chunk_page, front_matter
from app.retrieval.knowledge_search import ChunkQueries

Key = tuple[str, str, str, str]  # (source, lang, page_slug, anchor): the table's unique key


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
    """The chunks' vectors as *documents* (rule 12). Blocking: called through `to_thread`."""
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
