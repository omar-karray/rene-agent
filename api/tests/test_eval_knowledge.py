"""`make knowledge-eval` (evals/knowledge, TU.4 lane B1): the gold set and its scoring, offline.

The live recall (real model, indexed table) is the lead's run; here, every expected section must exist in what
the chunker makes of the real sources today, so a renamed heading breaks `make test` rather than the eval."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from app.retrieval.knowledge import build_chunks, read_pages

REPO = Path(__file__).resolve().parents[2]
RUN_PY = REPO / "evals" / "knowledge" / "run.py"


@pytest.fixture(scope="module")
def evals() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_knowledge", RUN_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_knowledge"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def test_the_gold_set_covers_both_sources_and_both_languages(evals: ModuleType) -> None:
    golds = evals.load()
    assert 15 <= len(golds) <= 25
    assert {(g.source, g.lang) for g in golds} == {("wiki", "fr"), ("docs", "fr"), ("docs", "en")}


def test_every_expected_section_exists_in_the_real_sources(evals: ModuleType) -> None:
    chunks = build_chunks(read_pages(REPO))
    for gold in evals.load():
        pool = [(c.page_slug, c.anchor) for c in chunks if (c.source, c.lang) == (gold.source, gold.lang)]
        for expected in gold.expect:
            assert any(evals.matches(page, anchor, expected) for page, anchor in pool), (gold.id, expected)


def test_a_hit_on_a_part_of_the_expected_section_counts(evals: ModuleType) -> None:
    expect = [("product/prioritize", "the-formulas")]
    hits = [("decisions", "adr-003"), ("product/prioritize", "the-formulas~2")]
    assert evals.first_rank(hits, expect) == 2
    assert evals.first_rank([("product/prioritize", "the-formulas-1")], expect) is None
    assert evals.first_rank([], expect) is None


def test_recall_and_mrr_are_counted_by_code(evals: ModuleType) -> None:
    ranks = [1, 3, None, 6]
    assert evals.recall_at(ranks, 5) == 0.5
    assert evals.mrr(ranks) == pytest.approx((1 + 1 / 3 + 1 / 6) / 4)


def test_the_unaccented_variant_strips_only_the_accents(evals: ModuleType) -> None:
    assert evals.unaccented("Qu'est-ce qui rend un bug S1 ? À partir de quand, système") == (
        "Qu'est-ce qui rend un bug S1 ? A partir de quand, systeme"
    )


def test_the_report_shows_each_mode_and_each_query(evals: ModuleType) -> None:
    golds = evals.load()[:2]
    results = {"cosine": {golds[0].id: 1, golds[1].id: None}, "fulltext, fr unaccented": {golds[0].id: 2}}
    text = evals.render(results, golds, 5)
    assert "cosine                       2       50%   0.50" in text
    assert f"{golds[1].id:<22} " in text and "n/a" in text
