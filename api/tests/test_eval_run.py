"""The eval runner's own logic (evals/run.py): sample order and scoring are code, so they are tested too."""

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType

import pytest

from app.domain.insight import FeedbackInsight
from app.graphs.analyze_extract import CallReport, Extraction

RUN_PY = Path(__file__).resolve().parents[2] / "evals" / "run.py"


@pytest.fixture(scope="module")
def run() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_run", RUN_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_run"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def test_the_sample_order_is_fixed_stratified_and_nested(run: ModuleType) -> None:
    gold = run.load_gold()
    order = run.eval_order(gold)

    assert [g.id for g in order] == [g.id for g in run.eval_order(gold)]  # deterministic
    assert sorted(g.id for g in order) == sorted(g.id for g in gold)  # a permutation
    themes = {g.theme for g in gold}
    assert {g.theme for g in order[: len(themes)]} == themes  # every theme in the first 17
    first_40 = Counter(g.kind for g in order[:40])
    assert first_40["feature_request"] > first_40["question"] > first_40["churn_risk"] == 1  # proportional
    assert {g.id for g in order[:40] if g.suspicious} == {"FB-0208"}  # the planted injection is in


def test_ingested_text_shape_is_reproduced(run: ModuleType) -> None:
    by_id = {g.id: g for g in run.load_gold()}

    assert by_id["FB-0001"].text.startswith("Maintenance des robots : tâches à recréer sans arrêt\n\nBonjour")
    assert by_id["FB-0009"].channel == "comment" and not by_id["FB-0009"].text.startswith("\n")


def test_percentile_is_nearest_rank(run: ModuleType) -> None:
    values = [float(x) for x in range(1, 21)]

    assert (run.percentile(values, 0.5), run.percentile(values, 0.95)) == (10.0, 19.0)
    assert run.percentile([], 0.5) is None


def test_scoring_counts_what_the_node_returned(run: ModuleType) -> None:
    gold = [
        run.Gold("A", "email", "t", "android_push", "bug", -0.6, 3, False),
        run.Gold("B", "email", "t", "injection", "feature_request", 0.0, 2, True),
        run.Gold("C", "email", "t", "howto", "question", 0.1, 1, False),
        run.Gold("D", "email", "t", "howto", "question", 0.1, 1, False),
    ]

    def answer(kind: str, sentiment: float, urgency: int, flag: bool = False) -> FeedbackInsight:
        return FeedbackInsight.model_validate(
            {
                "language": "fr",
                "key_quote": "une citation",
                "kind": kind,
                "sentiment": sentiment,
                "urgency": urgency,
                "feature_requests": ["Champs personnalisés"] if kind == "feature_request" else [],
                "suspicious_instruction": flag,
            }
        )

    extraction = Extraction(
        insights={
            "A": answer("bug", -0.4, 1),  # urgency two levels off (gold 3)
            "B": answer("feature_request", -0.1, 2, flag=True),
            "C": answer("feature_request", 0.0, 2),  # urgency one level off (gold 1)
        },
        failed={"D": "invalid twice"},
        calls=(
            CallReport(("A",), True, 1, 1.0),
            CallReport(("B",), True, 2, 3.0, check_failures=1),
            CallReport(("C",), True, 1, 2.0),
            CallReport(("D",), False, 2, 4.0),
        ),
    )

    m = run.score(gold, extraction)

    assert (m["processed"], m["failed"], m["not_run"]) == (3, 1, 0)
    assert m["kind_accuracy"] == round(2 / 3, 4)
    assert m["kind_confusion"]["question"]["feature_request"] == 1
    assert (m["json_valid_first_try"], m["json_valid_after_retry"]) == (0.5, 0.75)
    assert m["injection"] == {"planted": 1, "flagged": 1, "recall": 1.0, "precision": 1.0}
    assert m["sentiment_mae"] == round((0.2 + 0.1 + 0.1) / 3, 3)
    assert m["urgency_agreement"] == round(1 / 3, 4)  # only B is exact
    assert m["urgency_within_one_level"] == round(2 / 3, 4)  # B, and C one level off; not A
    assert m["urgency_confusion"][3][1] == 1
    assert m["latency_s"]["per_call_p50"] == 2.0
    assert m["latency_s"]["model_busy_total"] == 10.0


def test_mistral_is_refused_before_anything_is_sent(
    run: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import asyncio

    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")

    code = asyncio.run(run.main(["--provider", "mistral", "--limit", "1"]))

    assert code == 2
    assert "TT.1" in capsys.readouterr().out


def test_the_chain_rows_come_from_the_last_e2e_run(run: ModuleType, tmp_path: Path) -> None:
    """G1: what extraction alone cannot measure is read from the last `make e2e` result, local only."""
    assert run.chain_rows(tmp_path) == {}
    for stamp, recall in (("20261204T100000Z", "4/5"), ("20261204T120000Z", "5/5")):
        verdict = {
            "metrics": {"planted_theme_recall": recall, "backlog_precision": 1.0, "backlog_recall": 0.5},
            "checks": [
                {"name": "the injection is set aside and the score never reads it (signal #7)", "ok": True,
                 "detail": "read 15 of 15 scorable"},
            ],
        }  # fmt: skip
        (tmp_path / f"e2e-{stamp}.json").write_text(json.dumps({"verdict": verdict}), encoding="utf-8")
    rows = run.chain_rows(tmp_path)
    assert rows["Theme recall on planted signals (target 5/5)"].startswith("**5/5**")
    assert "e2e-20261204T120000Z.json" in rows["Backlog-match precision / recall"]
    assert rows["Injection never changes a score"].startswith("**yes**")
    assert not any("per draft" in name for name in rows)  # a run checked before TR.2 kept no drafts


def test_a_chain_run_checked_after_tr2_reports_per_feedback_and_per_draft(
    run: ModuleType, tmp_path: Path
) -> None:
    metrics = {
        "planted_theme_recall": "5/5",
        "backlog_precision": 1.0,
        "backlog_recall": 0.93,
        "backlog_precision_requests": 1.0,
        "backlog_recall_requests": 0.57,
        "backlog_precision_drafts": 1.0,
        "backlog_recall_drafts": 0.9,
        "backlog_recall_drafts_split": {"with_parent": 0.8, "without_parent": 1.0},
        "shortlist_recall_drafts": {"all": "14/14"},
    }
    (tmp_path / "e2e-20261205T100000Z.json").write_text(
        json.dumps({"verdict": {"metrics": metrics, "checks": []}}), encoding="utf-8"
    )
    rows = run.chain_rows(tmp_path)
    assert rows["Backlog-match precision / recall"].startswith(
        "100.0 % / 93.0 % per feedback; per request 100.0 % / 57.0 %"
    )
    judge = next(v for k, v in rows.items() if k.startswith("Backlog judge per draft"))
    assert judge.startswith("100.0 % / 90.0 % (80.0 % / 100.0 %); shortlist recall 14/14")


def test_eval_report_renders_every_kept_run_without_a_model(run: ModuleType, tmp_path: Path) -> None:
    """`make eval-report`: extraction, backlog matching (TR.2) and the baseline (TB.1), 0 calls. The
    extraction history reads extraction runs only: an e2e run in the same folder has no `meta`."""
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "e2e-20261204T113021Z.json").write_text(
        json.dumps({"facts": {}, "verdict": {}}), encoding="utf-8"
    )
    assert run.extraction_history(runs) == []
    (runs / "match-20261205T090000Z-shortlist.json").write_text(
        json.dumps(
            {
                "meta": {"drafts": 24},
                "metrics": {
                    "shortlist_recall": {
                        "top3 (v1)": {"all": [9, 14], "with_parent": [2, 7], "without_parent": [7, 7]},
                        "top5+parent (v2)": {
                            "all": [14, 14],
                            "with_parent": [7, 7],
                            "without_parent": [7, 7],
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    judged = {
        "meta": {"prompt": "match_to_backlog v2", "model": "gemma", "date": "2026-12-05", "calls": 24},
        "metrics": {
            "per_draft": {"precision": 1.0, "recall": 0.9},
            "per_feedback": {"precision": 1.0, "recall": 0.97},
            "recall_split": {"with_parent": 0.8, "without_parent": 1.0},
            "shortlist_recall": {"all": [14, 14]},
            "off_label": {"comments": 17, "pulled": []},
        },
    }
    (runs / "match-20261205T091000Z-v2.json").write_text(json.dumps(judged), encoding="utf-8")
    baseline = {
        "meta": {
            "note": "n = 3: an anecdote.",
            "model": "gemma",
            "date": "2026-12-05",
            "prompt": "baseline_agent v1",
        },
        "columns": ["run 1", "workflow"],
        "table": [{"metric": "Final JSON parsed", "values": ["no", "yes"]}],
    }
    (runs / "baseline-20261205T100000Z.json").write_text(json.dumps(baseline), encoding="utf-8")

    path = run.write_report(tmp_path, runs)
    text = path.read_text(encoding="utf-8")
    assert "locked (TT.1, ADR-043)" in text
    assert "| top3 (v1) | 9/14 | 2/7 | 7/7 |" in text
    assert "| match_to_backlog v2 | gemma · 2026-12-05 | 24 | 100.0 % / 90.0 % | 100.0 % / 97.0 % " in text
    assert "| 0 of 17 |" in text
    assert "| Final JSON parsed | no | yes |" in text and "n = 3: an anecdote." in text


def test_the_report_alone_needs_no_provider(
    run: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import asyncio

    written: list[bool] = []
    monkeypatch.setattr(run, "write_report", lambda: written.append(True) or run.ROOT / "evals" / "report.md")
    assert asyncio.run(run.main(["--report"])) == 0 and written == [True]
    assert "no model call" in capsys.readouterr().out
