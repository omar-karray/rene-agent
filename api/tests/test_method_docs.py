"""The method reference page (TU.4 lane C1, `app/method_docs.py`): the checked-in pages are what the code
renders now, so a changed rule fails here until `make method-docs` is run."""

import re
from dataclasses import replace
from pathlib import Path

from app.method_docs import main, page_path, render, rules_from_canon, stale, write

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
    assert page_path("en").as_posix().endswith("content/docs/app/method.md")
    assert page_path("fr").as_posix().endswith("content/docs/fr/app/method.md")
    assert en.startswith("---\ntitle: René's method, rule by rule\n")
    assert fr.startswith("---\ntitle: La méthode de René, règle par règle\n")
    assert "[Why it is built this way](/legacy/product/understand/#bug-triage-built)" in en
    fr_link = "(/fr/legacy/product/understand/#le-tri-des-bugs-construit)"
    assert f"[Pourquoi elle est construite ainsi]{fr_link}" in fr
    assert "| [Bug triage (S1 to S3)](#bug-triage-s1-to-s3) | `triage` |" in en


def test_a_table_cell_never_breaks_its_row() -> None:
    for line in render(RULES, "en").splitlines() + render(RULES, "fr").splitlines():
        if line.startswith("| ") and not line.startswith("|---"):
            assert len(re.findall(r"(?<!\\)\|", line)) in (3, 4), line  # two or three columns


def test_the_check_command_says_when_a_page_is_stale() -> None:
    assert main(["--check"]) == 0
