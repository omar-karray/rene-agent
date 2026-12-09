"""The method reference page (TU.4 lane C1, `app/screens/method.py`): the checked-in pages are what the code
renders now, so a changed rule fails here until `make method-docs` is run."""

import re
from dataclasses import replace
from pathlib import Path

from app.domain.method import LANGS, catalogue
from app.retrieval.chunking import chunk_page
from app.retrieval.knowledge import SOURCES, read_page
from app.screens.method import DOCS, main, page_path, render, rules_from_canon, stale, write

RULES = rules_from_canon()


def test_the_checked_in_pages_match_the_code() -> None:
    assert stale(RULES) == [], "the method pages are stale: run `make method-docs`"


def test_a_changed_rule_makes_the_pages_stale(tmp_path: Path) -> None:
    write(RULES, tmp_path)
    assert stale(RULES, tmp_path) == []
    changed = replace(RULES, triage=RULES.triage.model_copy(update={"large_accounts": 7}))
    assert stale(changed, tmp_path) == [page_path("en", tmp_path), page_path("fr", tmp_path)]
    assert "at least 7 accounts report it" in render(changed, "en")
    assert "au moins 7 comptes le signalent" in render(changed, "fr")


def test_each_language_has_its_own_page_and_words() -> None:
    en, fr = render(RULES, "en"), render(RULES, "fr")
    assert page_path("en").as_posix().endswith("content/docs/method/reference.md")
    assert page_path("fr").as_posix().endswith("content/docs/fr/method/reference.md")
    assert en.startswith("---\ntitle: René's method, rule by rule\n")
    assert fr.startswith("---\ntitle: La méthode de René, règle par règle\n")
    assert "[Why it is built this way](/method/bug-triage/#how-a-bug-is-triaged)" in en
    fr_link = "(/fr/method/bug-triage/#comment-un-bug-est-trié)"
    assert f"[Pourquoi elle est construite ainsi]{fr_link}" in fr
    assert "| [Bug triage (S1 to S3)](#bug-triage-s1-to-s3) | `triage` |" in en


def test_a_table_cell_never_breaks_its_row() -> None:
    for line in render(RULES, "en").splitlines() + render(RULES, "fr").splitlines():
        if line.startswith("| ") and not line.startswith("|---"):
            assert len(re.findall(r"(?<!\\)\|", line)) in (3, 4), line  # two or three columns


def test_the_check_command_says_when_a_page_is_stale() -> None:
    assert main(["--check"]) == 0


def fragments(page: str, lang: str) -> set[str]:
    """The heading anchors of one current docs page, as the site and the knowledge index cut it."""
    docs = next(source for source in SOURCES if source.source == "docs")
    folder = DOCS / ("fr" if lang == "fr" else "")
    path = next(p for p in (folder / f"{page}.md", folder / f"{page}.mdx") if p.exists())
    return {str(c.meta["fragment"]) for c in chunk_page(read_page(docs, DOCS, path))}


def test_every_topics_why_is_a_section_of_a_current_page_in_both_languages() -> None:
    """Lane E3a (E2b's open question 3): no topic points at a `legacy/` page (version 1, left out of René's
    search); every anchor exists on its page, in English and in French."""
    for topic in catalogue(RULES):
        assert not topic.doc.page.startswith("legacy/"), topic.key
        for lang in LANGS:
            assert topic.doc.anchor(lang) in fragments(topic.doc.page, lang), (topic.key, lang)
