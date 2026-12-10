"""Helpers other test files import, first written for `tests/assistant/tools/readers/test_knowledge.py`."""

from collections.abc import Collection
from typing import Any

from app.retrieval.chunking import Lang, Source
from app.retrieval.knowledge_search import (
    KnowledgeHit,
    KnowledgeSearch,
    KnowledgeSection,
    SectionLink,
)
from tests.assistant.support.world import FakeData
from tests.retrieval.support.knowledge import FakeChunkStore


class KnowledgeData(FakeData):
    """`AssistantData` whose knowledge reads go to B1's search on an in-memory index; records the searches."""

    def __init__(self, search: KnowledgeSearch) -> None:
        super().__init__()
        self.knowledge = search
        self.asked: list[tuple[str, Source, Lang, int]] = []

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        self.asked.append((query, source, lang, limit))
        return await self.knowledge.search(query, source=source, lang=lang, limit=limit)

    async def knowledge_section(self, section_id: int) -> KnowledgeSection | None:
        return await self.knowledge.section(section_id)

    async def knowledge_headed(
        self, headings: Collection[str], *, source: Source, lang: Lang, page_slug: str | None = None
    ) -> list[SectionLink]:
        return await self.knowledge.headed(headings, source=source, lang=lang, page_slug=page_slug)


def section_id(store: FakeChunkStore, source: Source, lang: Lang, slug: str, anchor: str) -> int:
    return int(store.rows[(source, lang, slug, anchor)]["id"])


def hit(
    i: int, *, source: Source = "wiki", lang: Lang = "fr", excerpt: str = "Texte.", **more: Any
) -> KnowledgeHit:
    values: dict[str, Any] = {
        "id": i,
        "source": source,
        "lang": lang,
        "page_slug": "page",
        "page_title": "Page",
        "heading": f"Section {i}",
        "anchor": f"section-{i}",
        "excerpt": excerpt,
        "url_path": "/page/",
        "url": f"https://site.test/page/#section-{i}",
        "released_on": None,
        "score": 1.0 / i,
        "cosine_rank": i,
        "text_rank": None,
        "similarity": 0.5,
        "text_score": None,
    }
    return KnowledgeHit(**(values | more))


class Hits(FakeData):
    """Hand-made hits by language: what only a fake can show."""

    def __init__(self, by_lang: dict[Lang, list[KnowledgeHit]]) -> None:
        super().__init__()
        self.by_lang = by_lang
        self.langs: list[Lang] = []

    async def search_knowledge(
        self, query: str, *, source: Source, lang: Lang, limit: int
    ) -> list[KnowledgeHit]:
        self.langs.append(lang)
        return self.by_lang.get(lang, [])[:limit]
