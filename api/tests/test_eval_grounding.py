"""The grounding's evals (`app/analysis/grounding/cases.py`, ADR-059): gold pairs and verdicts scored by code,
so tested. Every section a gold file names must exist in what the chunker makes of the real wiki today, so a
renamed heading breaks `make test` rather than the eval."""

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from app.analysis.grounding.cases import (
    GoldPair,
    PairResult,
    floor_suggestion,
    load_pairs,
    pair_result,
    retrieval_summary,
    score_verdicts,
    verdicts_summary,
)
from app.analysis.grounding.model import Grounding
from app.analysis.grounding.views import CitedSection, needs_view
from app.analysis.reading.cases import load_cases
from app.retrieval.knowledge import build_chunks, read_pages
from app.retrieval.recall import matches

REPO = Path(__file__).resolve().parents[2]
PAIRS = REPO / "evals" / "analysis" / "grounding.yaml"
CASES = REPO / "evals" / "analysis" / "cases.yaml"
GANTT_LIMIT = ("limites-connues-et-contournements", "vue-gantt--export-limité-à-la-zone-visible")


@pytest.fixture(scope="module")
def run() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_run_grounding", REPO / "evals" / "run.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_run_grounding"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def test_the_gold_pairs_hold_documented_and_undocumented_needs() -> None:
    pairs = load_pairs(PAIRS)
    assert 15 <= len(pairs) <= 25
    documented = [p for p in pairs if p.documented]
    assert len(documented) >= 12 and len(pairs) - len(documented) >= 3
    assert {"asana-attachments", "drive-attach", "gantt-pdf", "api-tokens", "gantt-milestones"} <= {
        p.id for p in pairs
    }
    assert all(p.resolutions != ("new",) for p in documented)  # documented, so never a plain `new`


def test_every_section_the_gold_files_name_exists_in_the_real_wiki() -> None:
    pool = [
        (c.page_slug, c.anchor)
        for c in build_chunks(read_pages(REPO))
        if (c.source, c.lang) == ("wiki", "fr")
    ]
    named = [(p.id, e) for p in load_pairs(PAIRS) for e in p.expect]
    named += [(f"{c.id}/{n.name}", e) for c in load_cases(CASES) for n in c.needs for e in n.cites]
    assert len(named) > 40
    for where, expected in named:
        assert any(matches(page, anchor, expected) for page, anchor in pool), (where, expected)


def test_the_cases_carry_the_owners_verdicts() -> None:
    cases = {c.id: c for c in load_cases(CASES)}
    verdict = {(c.id, n.name): n.resolutions for c in cases.values() for n in c.needs}
    for case in (
        "asana-attachments",
        "asana-statuses",
        "asana-subtasks",
        "gantt-pdf-comment",
        "gantt-png-cut",
    ):
        assert "known_limit" in [r for (c, _), rs in verdict.items() if c == case for r in rs], case
    assert verdict[("drive-exists", "drive")] == ("exists",)
    assert cases["api-tokens-one-need"].max_needs == 1  # the owner's call: one need, see and revoke


def pair(id: str, *expect: tuple[str, str]) -> GoldPair:
    return GoldPair(id, "1", "Besoin", ("citation",), ("known_limit",) if expect else ("new",), expect)


def test_a_pair_is_ranked_by_its_first_expected_section_and_keeps_its_best_similarity() -> None:
    hits = [(("faq", "x"), 0.61), (GANTT_LIMIT, 0.58), (("module-vue-gantt", "y"), 0.4)]
    result = pair_result(pair("gantt", GANTT_LIMIT), hits)
    assert (result.rank, result.best, result.hits[1]) == (
        2,
        0.61,
        "limites-connues-et-contournements#" + GANTT_LIMIT[1],
    )
    assert pair_result(pair("sms"), hits).rank is None
    assert pair_result(pair("empty", GANTT_LIMIT), []).best == 0.0


def test_the_floor_sits_under_the_weakest_documented_pair() -> None:
    results = [
        PairResult("a", True, 1, 0.62, ()),
        PairResult("b", True, 3, 0.457, ()),
        PairResult("sms", False, None, 0.41, ()),
        PairResult("filters", False, None, 0.5, ()),
    ]
    assert floor_suggestion(results) == {
        "floor": 0.45,
        "documented_best": [0.457, 0.62],
        "undocumented_best": [0.41, 0.5],
        "undocumented_below": [1, 2],
    }
    summary = retrieval_summary(results)
    assert (summary["documented"], summary["recall_at"]["1"], summary["recall_at"]["3"]) == (2, 0.5, 1.0)
    assert summary["mrr"] == round((1 + 1 / 3) / 2, 3)


def grounding(resolution: str, cited: tuple[int, ...] = (), skipped: bool = False) -> Grounding:
    return Grounding(1, 1, resolution, "feature", "bug", ((7, 0.6),), cited, "Raison.", skipped)  # type: ignore[arg-type]


def test_a_verdict_is_scored_on_the_need_that_matched() -> None:
    case = next(c for c in load_cases(CASES) if c.id == "asana-attachments")
    sections = {
        7: ("limites-connues-et-contournements", "intégrations--import-jira-et-asana-incomplet"),
        8: ("faq", "x"),
    }
    found = {"attachments": [0]}
    assert score_verdicts(case, found, {0: grounding("known_limit", (7,))}, sections).passed
    wrong = score_verdicts(case, found, {0: grounding("defect", (8,))}, sections)
    assert wrong.problems == (
        "« attachments » defect, expected known_limit",
        "« attachments » cites none of the expected sections",
    )
    assert score_verdicts(case, found, {}, sections).problems == ("« attachments » not grounded",)
    assert score_verdicts(case, {"attachments": []}, {}, sections).passed  # the reading's miss, counted there
    totals = verdicts_summary([wrong], [grounding("defect"), grounding("new", skipped=True)], 3.0)
    assert totals == {
        "verdicts_right": [0, 1],
        "resolutions": {"defect": 1, "new": 1},
        "needs_grounded": 2,
        "skipped": 1,
        "seconds_per_need": 1.5,
    }


def test_the_report_shows_the_grounding_of_the_cases_and_its_retrieval(
    run: ModuleType, tmp_path: Path
) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    cases = {
        "meta": {"model": "gemma", "date": "2026-12-07", "prompt": "read_feedback v5"},
        "summary": {
            "cases": 1,
            "passed": 1,
            "needs_found": [1, 1],
            "pairs_separated": [0, 0],
            "no_need_cases_clean": [0, 0],
        },
        "grounding": {
            "prompt": "judge_needs v1",
            "ground_k": 4,
            "ground_floor": 0.3,
            "stopped": None,
            "verdicts_right": [0, 1],
            "resolutions": {"defect": 1},
            "needs_grounded": 1,
            "skipped": 0,
            "seconds_per_need": 4.2,
        },
        "cases": [{"id": "asana-attachments", "passed": True, "needs_read": 1, "problems": []}],
        "verdicts": [
            {
                "id": "asana-attachments",
                "passed": False,
                "problems": ["« attachments » defect, expected known_limit"],
            }
        ],
    }
    retrieval = {
        "meta": {"embeddings": "gemma-embed", "date": "2026-12-07", "ground_k": 4, "ground_floor": 0.3},
        "summary": {
            "pairs": 2,
            "documented": 1,
            "recall_at": {"1": 1.0, "4": 1.0},
            "mrr": 1.0,
            "floor": {
                "floor": 0.55,
                "documented_best": [0.55, 0.55],
                "undocumented_best": [0.4, 0.4],
                "undocumented_below": [1, 1],
            },
        },
        "pairs": [
            {"id": "gantt-pdf", "documented": True, "rank": 1, "best": 0.553, "hits": []},
            {"id": "sms", "documented": False, "rank": None, "best": 0.4, "hits": []},
        ],
    }
    (runs / "cases-20261207T100000+0000.json").write_text(json.dumps(cases), encoding="utf-8")
    (runs / "grounding-20261207T100000+0000.json").write_text(json.dumps(retrieval), encoding="utf-8")
    text = run.write_report(tmp_path, runs).read_text(encoding="utf-8")
    assert (
        "verdicts right 0/1; resolutions defect 1; decided by code below the floor 0/1; 4.2 s per need"
        in text
    )
    assert "| asana-attachments | **no** | 1 | « attachments » defect, expected known_limit |" in text
    assert "Floor: suggested 0.55" in text and "| gantt-pdf | yes | 1 | 0.553 |" in text


def test_the_view_leaves_out_a_cited_section_gone_from_the_index() -> None:
    kept = CitedSection(7, "Limites connues", "Vue Gantt : export limité à la zone visible")
    rows = [
        (
            0,
            "feature",
            "Export PDF du Gantt",
            "known_limit",
            {"cited": [7, 99], "reason": "Documenté.", "skipped": False},
        ),
        (1, "feature", "SMS", None, None),
    ]
    limit, sms = needs_view(rows, {7: kept})  # type: ignore[arg-type]
    assert limit.cited == (kept,) and limit.reason == "Documenté."
    assert (sms.resolution, sms.reason, sms.cited, sms.skipped) == (None, None, (), False)
