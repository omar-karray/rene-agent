"""The knowledge index (ADR-052): the source boundary (rule 14), the index plan, the search, its SQL.

Offline: the real chunker over temporary trees and the real sources; the index and the search on in-memory
fakes with the hashing `FakeEmbedder`; the SQL compiled for Postgres. Recall on the real model is
`make knowledge-eval`.
"""

import math
import re
from collections.abc import Collection, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.core.embeddings import FakeEmbedder, Vector
from app.core.settings import Settings
from app.retrieval.chunking import Chunk, Lang, Page, Source, chunk_page
from app.retrieval.knowledge import (
    SOURCES,
    IndexPlan,
    Key,
    KnowledgeSourceError,
    Stored,
    _row,
    build_chunks,
    discover,
    plan_index,
    read_pages,
    upsert,
)
from app.retrieval.knowledge_search import (
    EXCERPT_CHARS,
    RENE_LEAVES_OUT,
    KnowledgeSearch,
    StoredChunk,
    excerpt,
    headed_query,
    matching_query,
    nearest_query,
    public_url,
    released_on,
)

REPO = Path(__file__).resolve().parents[2]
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


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


INTERNAL = ("BREIF", "TASKS", "JOURNAL", "PLAN", "TOOLS_PLAN", "DECISIONS", "ARCHITECTURE", "DATASET")


# ── The boundary: two public folders, nothing else (rule 14) ────────────────────────────────────────


def test_only_the_two_public_folders_are_sources() -> None:
    assert [(s.source, s.root) for s in SOURCES] == [
        ("wiki", "seed/docs"),
        ("docs", "docs/site/src/content/docs"),
    ]


def test_internal_docs_the_dataset_and_the_readmes_are_never_read(repo: Path) -> None:
    found = sorted(str(path.relative_to(repo)) for _, _, path in discover(repo))
    assert found == [
        "docs/site/src/content/docs/fr/product/assistant.mdx",
        "docs/site/src/content/docs/product/assistant.mdx",
        "seed/docs/02-produit/03-vue-gantt.md",
        "seed/docs/04-notes-de-version/03-version-4-12.md",
    ]
    text = "".join(c.text for c in build_chunks(read_pages(repo)))
    assert "not public" not in text and "raw feedback" not in text and "canon" not in text


def test_a_file_that_resolves_outside_its_folder_is_refused(repo: Path) -> None:
    (repo / "docs/site/src/content/docs/leak.md").symlink_to(repo / "docs/TASKS.md")
    with pytest.raises(KnowledgeSourceError, match="outside"):
        discover(repo)


def test_a_missing_source_folder_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeSourceError, match="seed/docs"):
        discover(tmp_path)


def test_on_the_real_repository_every_page_is_public_and_chunks_cleanly() -> None:
    found = discover(REPO)
    roots = [(REPO / s.root).resolve() for s in SOURCES]
    assert all(any(path.is_relative_to(root) for root in roots) for _, _, path in found)
    assert not any(path.parent == (REPO / "docs").resolve() for _, _, path in found)  # docs/*.md
    pages = read_pages(REPO)
    by_source = {(p.source, p.lang) for p in pages}
    assert by_source == {("wiki", "fr"), ("docs", "en"), ("docs", "fr")}
    chunks = build_chunks(pages)
    assert len({c.key for c in chunks}) == len(chunks)  # the table's natural key holds
    assert all(len(c.page_title) <= 200 and len(c.anchor) <= 200 for c in chunks)  # the columns' sizes


# ── Pages: language, slug, public URL ───────────────────────────────────────────────────────────────


def test_each_page_knows_its_language_slug_and_public_path(repo: Path) -> None:
    pages = {(p.source, p.lang, p.page_slug): p.url_path for p in read_pages(repo)}
    assert pages == {
        ("wiki", "fr", "module-vue-gantt"): "/produit/module-vue-gantt/",
        ("wiki", "fr", "notes-de-version-4-12"): "/notes-de-version/notes-de-version-4-12/",
        ("docs", "en", "product/assistant"): "/product/assistant/",
        (
            "docs",
            "fr",
            "product/assistant",
        ): "/fr/product/assistant/",  # twins share the slug, not the language
    }


def test_a_public_url_opens_the_section_on_its_site() -> None:
    assert public_url(SETTINGS, "wiki", "/produit/module-vue-gantt/", "vue-gantt--limites-connues") == (
        "https://wiki.test/produit/module-vue-gantt/#vue-gantt--limites-connues"
    )
    assert public_url(SETTINGS, "docs", "/fr/decisions/", "_top") == "https://docs.test/fr/decisions/"


def test_a_release_date_comes_from_the_demo_clock() -> None:
    assert released_on({"days_ago": 21}, NOW) == date(2026, 11, 13)
    assert released_on({"fragment": "x"}, NOW) is None


def test_an_excerpt_is_at_most_700_characters_cut_between_words() -> None:
    long = " ".join(["exporter"] * 200)
    cut = excerpt(long)
    assert len(cut) <= EXCERPT_CHARS and cut.endswith("exporter…")
    assert excerpt("court") == "court"


# ── The index plan: incremental by content hash ────────────────────────────────────────────────────


def stored_of(chunks: Sequence[Chunk]) -> dict[Key, Stored]:
    return {c.key: Stored(c.content_hash, c.position, c.url_path, dict(c.meta)) for c in chunks}


def gantt(body_change: str = "") -> list[Chunk]:
    return chunk_page(
        Page("wiki", "fr", "module-vue-gantt", "/produit/module-vue-gantt/", GANTT + body_change)
    )


def test_an_empty_index_adds_everything() -> None:
    plan = plan_index(gantt(), {})
    assert len(plan.add) == 3 and plan.to_embed == plan.add and plan.unchanged == 0


def test_an_unchanged_page_is_neither_embedded_nor_written() -> None:
    plan = plan_index(gantt(), stored_of(gantt()))
    assert plan == IndexPlan((), (), (), (), 3)


def test_an_edited_section_is_embedded_again_and_only_it() -> None:
    edited = [
        c if "limites" not in c.anchor else Chunk(**{**c.__dict__, "text": "Export PDF livré."})
        for c in gantt()
    ]
    plan = plan_index(edited, stored_of(gantt()))
    assert [c.anchor for c in plan.change] == ["vue-gantt--limites-connues"] and plan.unchanged == 2


def test_a_moved_section_is_rewritten_without_a_new_vector() -> None:
    moved = [Chunk(**{**c.__dict__, "position": c.position + 1}) for c in gantt()]
    plan = plan_index(moved, stored_of(gantt()))
    assert len(plan.refresh) == 3 and plan.to_embed == () and plan.stale == 3


def test_a_removed_section_is_deleted() -> None:
    plan = plan_index(gantt()[:2], stored_of(gantt()))
    assert plan.remove == (("wiki", "fr", "module-vue-gantt", "vue-gantt--limites-connues"),)


def test_two_chunks_with_one_key_are_refused() -> None:
    with pytest.raises(ValueError, match="share a key"):
        plan_index(gantt() + gantt()[:1], {})


# ── Fakes: an in-memory table and its two queries ───────────────────────────────────────────────────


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


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_a_hybrid_search_finds_the_section_and_links_to_it(repo: Path) -> None:
    hits = await searcher(await indexed(repo)).search(
        "export PDF Gantt", source="wiki", lang="fr", limit=3, mode="hybrid"
    )
    top = hits[0]
    assert (top.page_slug, top.anchor) == ("module-vue-gantt", "vue-gantt--limites-connues")
    assert top.url == "https://wiki.test/produit/module-vue-gantt/#vue-gantt--limites-connues"
    assert top.cosine_rank is not None and top.text_rank == 1 and top.similarity is not None
    assert top.released_on is None and top.page_title == "Vue Gantt"
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


@pytest.mark.anyio
async def test_a_search_stays_in_its_source_and_language(repo: Path) -> None:
    store = await indexed(repo)
    fr = await searcher(store).search("window fenêtre pill", source="docs", lang="fr")
    assert {(h.source, h.lang) for h in fr} == {("docs", "fr")}
    assert fr[0].url == "https://docs.test/fr/product/assistant/#la-fenêtre"


@pytest.mark.anyio
async def test_a_release_note_hit_carries_its_date_from_the_clock(repo: Path) -> None:
    hits = await searcher(await indexed(repo)).search("notifications push", source="wiki", lang="fr", limit=1)
    assert hits[0].page_slug == "notes-de-version-4-12" and hits[0].released_on == date(2026, 11, 13)


@pytest.mark.anyio
async def test_each_half_can_be_measured_alone(repo: Path) -> None:
    search = searcher(await indexed(repo))
    cosine = await search.search("export PDF Gantt", source="wiki", lang="fr", mode="cosine")
    text = await search.search("export PDF Gantt", source="wiki", lang="fr", mode="fulltext")
    assert all(h.text_rank is None for h in cosine) and all(h.cosine_rank is None for h in text)
    assert await search.search("zzz", source="wiki", lang="fr", mode="fulltext") == []


@pytest.mark.anyio
async def test_the_limit_is_kept_between_one_and_ten(repo: Path) -> None:
    search = searcher(await indexed(repo))
    assert len(await search.search("Gantt", source="wiki", lang="fr", limit=0)) == 1
    assert len(await search.search("Gantt", source="wiki", lang="fr", limit=99)) <= 10


# ── René leaves the docs' legacy pages out (v1 history) ─────────────────────────────────────────────


def with_legacy(root: Path) -> Path:
    """The repository, plus the same docs page kept under `legacy/`, as the site keeps v1's pages."""
    make_repo(root)
    legacy = ASSISTANT.replace("The window", "La fenêtre").replace("title: ", "title: Ancien ", 1)
    write(root, {"docs/site/src/content/docs/fr/legacy/product/assistant.mdx": legacy})
    return root


@pytest.mark.anyio
async def test_renes_search_leaves_the_legacy_docs_out_and_the_others_keep_them(tmp_path: Path) -> None:
    store = await indexed(with_legacy(tmp_path))
    every = await searcher(store).search("window fenêtre pill", source="docs", lang="fr", limit=10)
    assert any(h.page_slug.startswith("legacy/") for h in every)  # the console, the knowledge eval
    rene = KnowledgeSearch(FakeChunkQueries(store), FakeEmbedder, SETTINGS, lambda: NOW, RENE_LEAVES_OUT)
    for mode in ("cosine", "hybrid", "fulltext"):
        hits = await rene.search("window fenêtre pill", source="docs", lang="fr", limit=10, mode=mode)
        assert hits and not any(h.page_slug.startswith("legacy/") for h in hits), mode
        assert {h.url_path for h in hits} == {"/fr/product/assistant/"}
    assert await rene.search("Gantt", source="wiki", lang="fr")  # the wiki has no legacy part: untouched
    legacy = next(h for h in every if h.page_slug.startswith("legacy/"))
    assert (await rene.section(legacy.id)) is not None  # a key already known still opens


@pytest.mark.anyio
async def test_a_section_is_found_by_its_exact_heading_without_its_text(tmp_path: Path) -> None:
    """Lane E3a: code names the section a rule or a module's limits live in, by its heading, never by
    meaning; René's leave-outs hold, so a legacy page's twin heading is never the one cited."""
    store = await indexed(with_legacy(tmp_path))
    rene = KnowledgeSearch(FakeChunkQueries(store), FakeEmbedder, SETTINGS, lambda: NOW, RENE_LEAVES_OUT)
    [limits] = await rene.headed(["Vue Gantt : limites connues"], source="wiki", lang="fr")
    assert (limits.page_slug, limits.page_title) == ("module-vue-gantt", "Vue Gantt")
    assert limits.url == "https://wiki.test/produit/module-vue-gantt/#vue-gantt--limites-connues"
    [window] = await rene.headed(["La fenêtre"], source="docs", lang="fr")
    assert window.page_slug == "product/assistant"  # its `legacy/` twin left out
    assert len(await searcher(store).headed(["La fenêtre"], source="docs", lang="fr")) == 2
    on_page = await rene.headed(["La fenêtre"], source="docs", lang="fr", page_slug="product/other")
    assert on_page == []
    assert await rene.headed(["limites connues"], source="wiki", lang="fr") == []  # part of a heading: none
    assert await rene.headed([], source="wiki", lang="fr") == []


def test_a_heading_lookup_is_exact_on_its_page_and_leaves_legacy_out() -> None:
    query = sql(headed_query("docs", "fr", ["Le score RICE"], page_slug="app/method", leave_out=("legacy/",)))
    assert "knowledge_chunk.heading IN ('Le score RICE')" in query
    assert "knowledge_chunk.page_slug = 'app/method'" in query
    assert "knowledge_chunk.page_slug NOT LIKE 'legacy/%%'" in query  # `%` escaped by the literal render


def test_renes_index_leaves_out_the_docs_legacy_prefix_only() -> None:
    assert RENE_LEAVES_OUT == {"docs": ("legacy/",)}


def test_the_left_out_prefixes_are_conditions_of_both_halves() -> None:
    for statement in (
        nearest_query([0.0] * 3, "docs", "fr", 20, leave_out=("legacy/",)),
        matching_query("Gantt", "docs", "fr", 20, leave_out=("legacy/",)),
    ):
        compiled = statement.compile(dialect=postgresql.dialect())
        assert "knowledge_chunk.page_slug NOT LIKE %(page_slug_1)s" in str(compiled), str(compiled)
        assert compiled.params["page_slug_1"] == "legacy/%"
    assert "page_slug" not in sql(nearest_query([0.0] * 3, "docs", "fr", 20))


# ── The SQL, compiled for Postgres ──────────────────────────────────────────────────────────────────


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_the_cosine_half_orders_by_distance_within_one_source_and_language() -> None:
    query = sql(nearest_query([0.0] * 768, "wiki", "fr", 20))
    assert "knowledge_chunk.embedding <=> " in query
    assert "knowledge_chunk.source = 'wiki' AND knowledge_chunk.lang = 'fr'" in query
    assert query.rstrip().endswith("LIMIT 20")


def test_the_full_text_half_matches_any_stemmed_word_in_the_rows_language() -> None:
    compiled = matching_query("Peut-on exporter le Gantt ?", "wiki", "fr", 20).compile(
        dialect=postgresql.dialect()
    )
    query, params = str(compiled), compiled.params
    assert "plainto_tsquery(CAST(%(param_1)s::REGCONFIG AS REGCONFIG), %(plainto_tsquery_1)s" in query
    assert params["param_1"] == "french" and params["plainto_tsquery_1"] == "Peut-on exporter le Gantt ?"
    assert "replace(CAST(plainto_tsquery" in query and "AS TSQUERY)" in query
    assert (params["replace_1"], params["replace_2"]) == ("&", "|")  # any word (OR), not every word (AND)
    assert "knowledge_chunk.tsv @@ " in query and "ts_rank_cd(knowledge_chunk.tsv" in query
    english = matching_query("PDF", "docs", "en", 5).compile(dialect=postgresql.dialect())
    assert english.params["param_1"] == "english"


def test_a_reindex_upserts_on_the_natural_key_and_keeps_the_id() -> None:
    chunk = gantt()[0]
    statement = str(upsert([_row(chunk) | {"embedding": [0.0] * 3}]).compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT (source, lang, page_slug, anchor) DO UPDATE SET" in statement
    assert "embedding = excluded.embedding" in statement and "indexed_at = now()" in statement
    assert "id = excluded.id" not in statement


def test_the_fake_embedder_vectors_are_unit_length() -> None:  # the fake cosine above relies on it
    assert math.isclose(sum(x * x for x in FakeEmbedder().embed(["Vue Gantt"])[0]), 1.0)
