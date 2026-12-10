"""Knowledge chunking (TU.4 lane B1, ADR-052): how a public page becomes sections. Pure, offline."""

from textwrap import dedent

import pytest

from app.retrieval.chunking import MAX_WORDS, TOP, Chunk, Page, Slugger, chunk_page, front_matter, plain, slug


def wiki(body: str, **front: object) -> Page:
    head = {"title": "Vue Gantt", "book": "Produit", "slug": "module-vue-gantt"} | front
    lines = "\n".join(f"{k}: {v}" for k, v in head.items())
    return Page(
        "wiki", "fr", str(head["slug"]), "/produit/module-vue-gantt/", f"---\n{lines}\n---\n{dedent(body)}"
    )


def docs(body: str, slug_: str = "product/assistant", lang: str = "en") -> Page:
    text = f"---\ntitle: The assistant\ndescription: A window.\n---\n{dedent(body)}"
    return Page("docs", lang, slug_, f"/{slug_}/", text)  # type: ignore[arg-type]


def words(n: int, word: str = "mot") -> str:
    return " ".join([word] * n)


# ── Slugs: the ids the published sites give their headings ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("heading", "expected"),
    [  # each pair read from the built sites (seed/site/dist, docs/site/dist)
        ("Vue Gantt : rôle du module", "vue-gantt--rôle-du-module"),
        ("Vue Gantt : pourquoi le statut est « partiel »", "vue-gantt--pourquoi-le-statut-est--partiel-"),
        ("Version 4.10 : nouveautés principales", "version-410--nouveautés-principales"),
        ("Version 4.13 : ce qui n'est pas inclus", "version-413--ce-qui-nest-pas-inclus"),
        ("L'extraction, construite", "lextraction-construite"),
        ("A free agent, measured: the baseline", "a-free-agent-measured-the-baseline"),
        ("Trust and the demo", "trust-and-the-demo"),
    ],
)
def test_a_heading_gets_the_id_the_site_gives_it(heading: str, expected: str) -> None:
    assert slug(heading) == expected


def test_a_repeated_heading_gets_a_number_like_on_the_site() -> None:
    slugger = Slugger()
    assert [slugger("Limites"), slugger("Limites"), slugger("Limites")] == [
        "limites",
        "limites-1",
        "limites-2",
    ]


def test_a_headings_text_is_its_words_without_markup() -> None:
    assert plain("The `run` table and [Plane](/x/) **now**") == "The run table and Plane now"


# ── Front matter ────────────────────────────────────────────────────────────────────────────────────


def test_front_matter_is_parsed_and_dropped() -> None:
    data, body = front_matter("---\ntitle: X\ndays_ago: 21\n---\n# X\n")
    assert data == {"title": "X", "days_ago": 21} and body == "# X\n"


def test_a_page_without_a_title_is_refused() -> None:
    with pytest.raises(ValueError, match="no title"):
        chunk_page(Page("docs", "en", "x", "/x/", "---\ndescription: d\n---\nText\n"))


# ── Sections ────────────────────────────────────────────────────────────────────────────────────────


def test_a_page_is_its_opening_then_one_chunk_per_section() -> None:
    chunks = chunk_page(
        wiki("""\
            # Vue Gantt

            **Statut : partiel**

            ## Vue Gantt : rôle du module

            La frise des tâches.

            ## Vue Gantt : limites connues

            - Export PDF absent.
            """)
    )
    assert [(c.anchor, c.heading, c.position) for c in chunks] == [
        (TOP, "Vue Gantt", 0),
        ("vue-gantt--rôle-du-module", "Vue Gantt : rôle du module", 1),
        ("vue-gantt--limites-connues", "Vue Gantt : limites connues", 2),
    ]
    assert chunks[0].text == "**Statut : partiel**"  # the `# Title` line is not repeated in the text
    assert chunks[2].text == "- Export PDF absent."
    assert all(c.page_title == "Vue Gantt" and c.url_path == "/produit/module-vue-gantt/" for c in chunks)
    assert chunks[1].fragment == "vue-gantt--rôle-du-module" and chunks[0].fragment == TOP


def test_a_heading_with_no_text_of_its_own_gives_no_chunk() -> None:
    chunks = chunk_page(docs("## Empty\n\n## Full\n\nSome words.\n"))
    assert [c.anchor for c in chunks] == ["full"]


def test_a_short_section_keeps_its_subsections_inline() -> None:
    chunks = chunk_page(docs("## Parent\n\nIntro.\n\n### Child\n\nDetail.\n"))
    assert len(chunks) == 1 and "### Child" in chunks[0].text and chunks[0].anchor == "parent"


def test_a_long_section_is_cut_at_its_subsections() -> None:
    body = (
        f"## Parent\n\n{words(50)}\n\n### First child\n\n{words(200)}\n\n### Second child\n\n{words(200)}\n"
    )
    chunks = chunk_page(docs(body))
    assert [(c.anchor, c.heading) for c in chunks] == [
        ("parent", "Parent"),
        ("first-child", "Parent / First child"),
        ("second-child", "Parent / Second child"),
    ]
    assert chunks[1].fragment == "first-child"  # a subsection opens at its own heading on the site


def test_a_long_part_is_cut_into_whole_paragraphs_of_about_equal_size() -> None:
    paragraphs = [words(120, f"w{i}") for i in range(6)]  # 720 words: three parts of two paragraphs
    chunks = chunk_page(docs("## Long\n\n" + "\n\n".join(paragraphs) + "\n"))
    assert [c.anchor for c in chunks] == ["long", "long~2", "long~3"]
    assert [c.words for c in chunks] == [240, 240, 240]
    assert all(c.fragment == "long" for c in chunks)  # the link opens the section
    assert [c.meta.get("part") for c in chunks] == [None, 2, 3]
    for paragraph in paragraphs:  # never a paragraph cut in two: each is whole in exactly one chunk
        assert sum(paragraph in c.text for c in chunks) == 1


def test_a_long_list_is_cut_between_its_items() -> None:
    items = "\n".join(f"- {words(100, f'item{i}')}" for i in range(4))  # one paragraph, 400 words
    chunks = chunk_page(docs(f"## List\n\n{items}\n"))
    assert len(chunks) == 2 and all(c.text.startswith("- item") for c in chunks)


def test_a_code_block_and_a_table_are_never_cut() -> None:
    table = "\n".join(f"| {words(30)} |" for _ in range(15))  # 450 words in one table
    chunks = chunk_page(docs(f"## Big\n\n{table}\n\n{words(100)}\n"))
    assert any(c.text.count("|") == 30 for c in chunks)


def test_every_chunk_stays_near_the_limit_on_ordinary_prose() -> None:
    body = "## Prose\n\n" + "\n\n".join(words(60, f"p{i}") for i in range(30)) + "\n"
    assert max(c.words for c in chunk_page(docs(body))) <= MAX_WORDS


# ── MDX, Mermaid, code ──────────────────────────────────────────────────────────────────────────────


def test_mdx_imports_components_wrappers_and_aside_markers_are_stripped() -> None:
    chunks = chunk_page(
        docs("""\
            import SystemFilm from '../../../components/SystemFilm.astro';

            :::note[Built and proven live]
            The window is built.
            :::

            <SystemFilm chapter="assistant" />

            ## The window

            A pill, then a [window](/product/assistant/#the-window). ![A shot](/shot.png)
            """)
    )
    opening, window = chunks
    assert opening.text == "Built and proven live\nThe window is built."
    assert window.text == "A pill, then a window. A shot"
    assert all("import" not in c.text and "<" not in c.text and ":::" not in c.text for c in chunks)


def test_a_mermaid_block_leaves_one_line_naming_the_diagram() -> None:
    body = """\
        ## Flow

        <figure class="diagram">

        ```mermaid
        flowchart LR
          accTitle: The path of a feedback item
          accDescr: From the channels to the backlog.
          a[Mail] --> b[Ingest]
        ```

        <figcaption>The path of a customer feedback item.</figcaption>
        </figure>
        """
    en = chunk_page(docs(body))[0].text
    assert en == "(Diagram: The path of a feedback item)\n\nThe path of a customer feedback item."
    fr = chunk_page(docs(body, "fr/x", "fr"))[0].text
    assert fr.startswith("(Diagramme : The path of a feedback item)")


def test_a_hash_inside_a_code_block_is_not_a_heading() -> None:
    chunks = chunk_page(docs("## Setup\n\n```bash\n# clone it\nmake setup\n```\n\n## Next\n\nThen.\n"))
    assert [c.anchor for c in chunks] == ["setup", "next"]
    assert "# clone it" in chunks[0].text and "```bash" in chunks[0].text


def test_inline_code_that_looks_like_a_tag_is_kept() -> None:
    text = chunk_page(docs("## Rule\n\nIt only appears between `<retour_client>` tags, as `story-<id>`.\n"))[
        0
    ].text
    assert "`<retour_client>`" in text and "`story-<id>`" in text


# ── Decisions, release notes ────────────────────────────────────────────────────────────────────────


def test_each_adr_is_a_chunk_linked_to_its_section() -> None:
    chunks = chunk_page(
        docs(
            """\
            Every structural choice is recorded.

            ## The agent

            **ADR-001 · FastAPI and LangGraph for the agent.**
            Explicit graphs.

            **ADR-003 · The LLM reads, the code computes.**
            RICE is pure Python.

            ## The data

            **ADR-052 · A hybrid knowledge index.**
            Two halves, fused.
            """,
            "core/decisions",
        )
    )
    assert [(c.anchor, c.heading, c.fragment) for c in chunks] == [
        (TOP, "The assistant", TOP),
        ("adr-001", "ADR-001 · FastAPI and LangGraph for the agent", "the-agent"),
        ("adr-003", "ADR-003 · The LLM reads, the code computes", "the-agent"),
        ("adr-052", "ADR-052 · A hybrid knowledge index", "the-data"),
    ]
    assert chunks[2].text == "**ADR-003 · The LLM reads, the code computes.**\nRICE is pure Python."
    assert chunks[3].meta["adr"] == "ADR-052"


def test_adrs_are_split_only_on_the_decisions_page() -> None:
    chunks = chunk_page(docs("## The agent\n\n**ADR-001 · X.**\nY.\n\n**ADR-002 · Z.**\nW.\n"))
    assert [c.anchor for c in chunks] == ["the-agent"]


def test_a_release_note_keeps_its_offset_from_the_demo_clock_never_a_date() -> None:
    chunks = chunk_page(
        wiki("## Version 4.12 : nouveautés\n\nLe moteur push.\n", days_ago=21, slug="notes-4-12")
    )
    assert chunks[0].meta == {"fragment": "version-412--nouveautés", "days_ago": 21, "book": "Produit"}


# ── Hash and key ────────────────────────────────────────────────────────────────────────────────────


def test_the_hash_follows_what_the_vector_is_made_of() -> None:
    base = chunk_page(wiki("## Vue Gantt : limites\n\nExport PDF absent.\n"))[0]
    moved = Chunk(**{**base.__dict__, "position": 7, "url_path": "/elsewhere/"})
    edited = Chunk(**{**base.__dict__, "text": "Export PDF disponible."})
    assert moved.content_hash == base.content_hash  # moved: no new vector needed
    assert edited.content_hash != base.content_hash
    assert base.embed_text == "Vue Gantt · Vue Gantt : limites\n\nExport PDF absent."
    assert base.key == ("wiki", "fr", "module-vue-gantt", "vue-gantt--limites")
