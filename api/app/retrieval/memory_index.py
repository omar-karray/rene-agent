"""The knowledge index in memory, cosine only: the sources cut as the indexer cuts them, embedded once.

For what runs outside the stack's database: the grounding evals on the host (`evals/analysis/grounding.py`,
`make eval CASES=1`) and the offline tests. Same chunks (`knowledge.read_chunks`), same document text
(`Chunk.embed_text`, `knowledge.embed_chunks`) and same embedder as the index in Postgres, and Postgres
scans exactly at this size (ADR-052): the same sections come back in the same order, so what is measured
here is what the stack retrieves (provided the index is in step with the sources: `make knowledge-check`).

Ids are the chunks' order, from 1: they name a section within one run only (the database's ids are stable
across re-indexes, these are not), so an eval reports sections by `page_slug#anchor`. No full-text half: the
search's default is cosine alone (ADR-052); `matching` answers nothing.
"""

import asyncio
from collections.abc import Collection, Sequence

from app.core.embeddings import Embedder, Vector
from app.retrieval.chunking import Chunk, Lang, Source
from app.retrieval.knowledge import embed_chunks
from app.retrieval.knowledge_search import StoredChunk


class MemoryChunkQueries:
    """`ChunkQueries` over chunks held in memory (see the module's note)."""

    def __init__(self, chunks: Sequence[Chunk], embedder: Embedder) -> None:
        self.chunks = {n: chunk for n, chunk in enumerate(chunks, start=1)}
        self._embedder = embedder
        self._vectors: dict[int, Vector] | None = None

    async def vectors(self) -> dict[int, Vector]:
        """Every chunk's vector as a document, computed once (the model server's errors propagate)."""
        if self._vectors is None:
            chunks = list(self.chunks.values())
            by_key = await asyncio.to_thread(embed_chunks, chunks, self._embedder)
            self._vectors = {n: by_key[chunk.key] for n, chunk in self.chunks.items()}
        return self._vectors

    def id_of(self, page_slug: str, anchor: str) -> int | None:
        found = (n for n, c in self.chunks.items() if (c.page_slug, c.anchor) == (page_slug, anchor))
        return next(found, None)

    async def nearest(
        self, vector: Vector, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        vectors = await self.vectors()
        scored = [
            (n, 1 - sum(a * b for a, b in zip(vectors[n], vector, strict=True)))
            for n, chunk in self.chunks.items()
            if chunk.source == source
            and chunk.lang == lang
            and not chunk.page_slug.startswith(tuple(leave_out))
        ]
        return sorted(scored, key=lambda s: (s[1], s[0]))[:k]

    async def matching(
        self, query: str, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        return []

    async def fetch(self, ids: Sequence[int]) -> dict[int, StoredChunk]:
        return {n: _stored(n, self.chunks[n]) for n in ids if n in self.chunks}

    async def page(self, source: Source, lang: Lang, page_slug: str) -> list[tuple[int, str]]:
        found = [
            (c.position, n, c.heading)
            for n, c in self.chunks.items()
            if (c.source, c.lang, c.page_slug) == (source, lang, page_slug)
        ]
        return [(n, heading) for _, n, heading in sorted(found)]

    async def headed(
        self,
        source: Source,
        lang: Lang,
        headings: Collection[str],
        *,
        page_slug: str | None = None,
        leave_out: Sequence[str] = (),
    ) -> list[int]:
        found = [
            (c.page_slug, c.position, n)
            for n, c in self.chunks.items()
            if (c.source, c.lang) == (source, lang)
            and c.heading in headings
            and page_slug in (None, c.page_slug)
            and not c.page_slug.startswith(tuple(leave_out))
        ]
        return [n for _, _, n in sorted(found)]


def _stored(n: int, c: Chunk) -> StoredChunk:
    return StoredChunk(
        n, c.source, c.lang, c.page_slug, c.page_title, c.anchor, c.heading, c.text, c.url_path, c.meta
    )
