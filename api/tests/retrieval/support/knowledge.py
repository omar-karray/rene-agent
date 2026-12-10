"""Helpers other test files import, first written for `tests/retrieval/test_knowledge.py`."""

import re
from collections.abc import Collection, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.dialects import postgresql

from app.core.embeddings import FakeEmbedder, Vector
from app.core.settings import Settings
from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge import (
    IndexPlan,
    Key,
    Stored,
    _row,
    build_chunks,
    plan_index,
    read_pages,
)
from app.retrieval.knowledge_search import (
    KnowledgeSearch,
    StoredChunk,
)
from tests.support import paths

REPO = paths.REPO


SETTINGS = Settings(cadenza_wiki_url="https://wiki.test/", docs_site_url="https://docs.test")


NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)


GANTT = """---
title: Vue Gantt
book: Produit
slug: module-vue-gantt
---
# Vue Gantt

**Statut : partiel**

## Vue Gantt : rôle du module

La frise chronologique des tâches et des jalons d'un projet.

## Vue Gantt : limites connues

- Export PDF absent ; l'export PNG ne capture que la partie visible de l'écran.
"""


RELEASE = """---
title: Notes de version 4.12
book: Notes de version
slug: notes-de-version-4-12
days_ago: 21
---
# Notes de version 4.12

## Version 4.12 : nouveautés principales

Un nouveau moteur de notifications push pour iOS et Android, et le serveur MCP en bêta.
"""


ASSISTANT = """---
title: The assistant
---
import SystemFilm from '../../../components/SystemFilm.astro';

## The window

A pill, then a window, on every screen.
"""


def write(root: Path, files: Mapping[str, str]) -> None:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> Path:
    """A repository with the two public sources and, beside them, everything that must never be read."""
    secret = "---\ntitle: secret\n---\n## Internal\n\nnot public\n"
    write(
        root,
        {
            "seed/docs/02-produit/03-vue-gantt.md": GANTT,
            "seed/docs/04-notes-de-version/03-version-4-12.md": RELEASE,
            "docs/site/src/content/docs/product/assistant.mdx": ASSISTANT,
            "docs/site/src/content/docs/fr/product/assistant.mdx": ASSISTANT.replace(
                "The window", "La fenêtre"
            ),
            # never indexed: internal docs (rule 14), the dataset, the wiki's and the site's READMEs
            **{f"docs/{name}.md": secret for name in INTERNAL},
            "seed/docs/README.md": "# seed/docs\n",
            "seed/data/feedback.md": "---\ntitle: data\n---\n## Customer\n\nraw feedback\n",
            "seed/world/company.md": "---\ntitle: canon\n---\n## Canon\n\ncanon\n",
            "docs/site/README.md": "---\ntitle: site readme\n---\n## Dev\n\ninternal\n",
        },
    )
    return root


INTERNAL = ("BREIF", "TASKS", "JOURNAL", "PLAN", "TOOLS_PLAN", "DECISIONS", "ARCHITECTURE", "DATASET")


class FakeChunkStore:
    """The table in memory: ids kept on upsert, like the natural-key upsert of `SqlChunkStore`."""

    def __init__(self) -> None:
        self.rows: dict[Key, dict[str, Any]] = {}
        self.writes = 0
        self._next = 1

    async def stored(self) -> dict[Key, Stored]:
        return {
            k: Stored(r["content_hash"], r["position"], r["url_path"], r["meta"])
            for k, r in self.rows.items()
        }

    async def write(self, plan: IndexPlan, vectors: Mapping[Key, Vector]) -> None:
        self.writes += 1
        for key in plan.remove:
            del self.rows[key]
        for chunk in plan.to_embed:
            row_id = self.rows[chunk.key]["id"] if chunk.key in self.rows else self._take()
            self.rows[chunk.key] = _row(chunk) | {"id": row_id, "embedding": vectors[chunk.key]}
        for chunk in plan.refresh:
            self.rows[chunk.key] |= {
                "position": chunk.position,
                "url_path": chunk.url_path,
                "meta": dict(chunk.meta),
            }

    def _take(self) -> int:
        self._next += 1
        return self._next - 1


class FakeChunkQueries:
    """Cosine on the stored vectors; « full text » as shared lower-case words (enough to test the fusion)."""

    def __init__(self, store: FakeChunkStore) -> None:
        self.store = store

    def _rows(self, source: Source, lang: Lang, leave_out: Sequence[str] = ()) -> list[dict[str, Any]]:
        return [
            r
            for r in self.store.rows.values()
            if r["source"] == source and r["lang"] == lang and not r["page_slug"].startswith(tuple(leave_out))
        ]

    async def nearest(
        self, vector: Vector, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        scored = [
            (r["id"], 1 - sum(a * b for a, b in zip(r["embedding"], vector, strict=True)))
            for r in self._rows(source, lang, leave_out)
        ]
        return sorted(scored, key=lambda s: (s[1], s[0]))[:k]

    async def matching(
        self, query: str, source: Source, lang: Lang, k: int, *, leave_out: Sequence[str] = ()
    ) -> list[tuple[int, float]]:
        terms = set(re.findall(r"\w{3,}", query.lower()))
        scored = [
            (r["id"], float(len(terms & set(re.findall(r"\w+", f"{r['heading']} {r['text']}".lower())))))
            for r in self._rows(source, lang, leave_out)
        ]
        return sorted([s for s in scored if s[1] > 0], key=lambda s: (-s[1], s[0]))[:k]

    async def fetch(self, ids: Sequence[int]) -> dict[int, StoredChunk]:
        names = (
            "id",
            "source",
            "lang",
            "page_slug",
            "page_title",
            "anchor",
            "heading",
            "text",
            "url_path",
            "meta",
        )
        return {
            r["id"]: StoredChunk(*(r[n] for n in names)) for r in self.store.rows.values() if r["id"] in ids
        }

    async def page(self, source: Source, lang: Lang, page_slug: str) -> list[tuple[int, str]]:
        rows = [r for r in self._rows(source, lang) if r["page_slug"] == page_slug]
        return [(r["id"], r["heading"]) for r in sorted(rows, key=lambda r: (r["position"], r["id"]))]

    async def headed(
        self,
        source: Source,
        lang: Lang,
        headings: Collection[str],
        *,
        page_slug: str | None = None,
        leave_out: Sequence[str] = (),
    ) -> list[int]:
        rows = [
            r
            for r in self._rows(source, lang, leave_out)
            if r["heading"] in headings and page_slug in (None, r["page_slug"])
        ]
        return [r["id"] for r in sorted(rows, key=lambda r: (r["page_slug"], r["position"], r["id"]))]


async def indexed(repo: Path) -> FakeChunkStore:
    store = FakeChunkStore()
    chunks = build_chunks(read_pages(repo))
    plan = plan_index(chunks, await store.stored())
    embedder = FakeEmbedder()
    await store.write(
        plan,
        {
            c.key: v
            for c, v in zip(plan.to_embed, embedder.embed([c.embed_text for c in plan.to_embed]), strict=True)
        },
    )
    return store


def searcher(store: FakeChunkStore) -> KnowledgeSearch:
    return KnowledgeSearch(FakeChunkQueries(store), FakeEmbedder, SETTINGS, lambda: NOW)


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
