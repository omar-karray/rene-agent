"""The eval runner's own logic (evals/run.py): sample order and scoring are code, so they are tested too."""

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from types import ModuleType

import pytest

from app.analysis.reading.check import CheckedNeed, Reading
from app.analysis.reading.read import ReadCall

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


def reading(
    *kinds: str,
    sentiment: float,
    urgency: int,
    flag: bool = False,
    nature: str | None = None,
    dropped: int = 0,
) -> Reading:
    needs = tuple(CheckedNeed(k, f"Besoin {n}", ("une citation",), None) for n, k in enumerate(kinds))  # type: ignore[arg-type]
    return Reading("fr", sentiment, urgency, flag, False, needs, nature, None, dropped)  # type: ignore[arg-type]


def test_scoring_counts_what_the_step_returned(run: ModuleType) -> None:
    gold = [
        run.Gold("FB-0001", "email", "t", "android_push", "bug", -0.6, 3, False),
        run.Gold("FB-0002", "email", "t", "injection", "feature_request", 0.0, 2, True),
        run.Gold("FB-0003", "email", "t", "howto", "question", 0.1, 1, False),
        run.Gold("FB-0004", "email", "t", "howto", "question", 0.1, 1, False),
    ]
    outcome = run.Outcome(
        readings={
            "FB-0001": reading(
                "feature", "bug", sentiment=-0.4, urgency=1
            ),  # bug among the needs; urgency 2 off
            "FB-0002": reading("feature", sentiment=-0.1, urgency=2, flag=True, dropped=1),
            "FB-0003": reading("feature", sentiment=0.0, urgency=2),  # a question read with a need; one off
        },
        failed={"FB-0004": "invalid twice"},
        calls={
            "FB-0001": ReadCall(1, True, 1, 1.0),
            "FB-0002": ReadCall(2, True, 2, 3.0, check_failures=1),
            "FB-0003": ReadCall(3, True, 1, 2.0),
            "FB-0004": ReadCall(4, False, 2, 4.0),
        },
    )

    m = run.score(gold, outcome)

    assert (m["processed"], m["failed"], m["not_run"]) == (3, 1, 0)
    assert m["kind_accuracy"] == round(2 / 3, 4) and m["kind_rule"] == "needs"
    assert m["kind_confusion"]["question"]["feature_request"] == 1
    assert m["kind_confusion"]["bug"]["feature_request"] == 1  # the compatibility kind: the first need's
    assert m["needs"] == {
        "per_item_mean": round(4 / 3, 2),
        "items_with_two_or_more": round(1 / 3, 4),
        "mixed_items": round(1 / 3, 4),
        "on_no_need_items": 1.0,
        "quotes_dropped": 1,
    }
    assert (m["json_valid_first_try"], m["json_valid_after_retry"]) == (0.5, 0.75)
    assert m["injection"] == {"planted": 1, "flagged": 1, "recall": 1.0, "precision": 1.0}
    assert m["sentiment_mae"] == round((0.2 + 0.1 + 0.1) / 3, 3)
    assert m["urgency_agreement"] == round(1 / 3, 4)  # only B is exact
    assert m["urgency_within_one_level"] == round(2 / 3, 4)  # B, and C one level off; not A
    assert m["urgency_confusion"][3][1] == 1
    assert m["latency_s"]["per_call_p50"] == 2.0
    assert m["latency_s"]["model_busy_total"] == 10.0


@pytest.mark.parametrize(
    ("gold", "kinds", "nature", "read"),
    [
        ("ux", ("feature",), None, True),  # a friction is a feature to build (v4 rubric)
        ("feature_request", ("bug", "feature"), None, True),  # among the needs, not only the first
        ("bug", ("feature",), None, False),
        ("question", (), "question", True),
        ("question", (), "other", True),  # `other` keeps today's vocabulary as a question
        ("praise", ("feature",), None, False),
    ],
)
def test_the_gold_kind_is_read_right_among_the_needs(
    run: ModuleType, gold: str, kinds: tuple[str, ...], nature: str | None, read: bool
) -> None:
    assert run.kind_read(gold, reading(*kinds, sentiment=0.0, urgency=1, nature=nature)) is read


def test_a_gold_comment_is_read_under_its_work_items_title(run: ModuleType) -> None:
    by_id = {g.id: g for g in run.load_gold()}
    item = by_id["FB-0123"].unread()
    assert (item.id, item.channel, item.parent_title) == (
        123,
        "comment",
        "GitHub : lier une pull request à une tâche",
    )


def test_the_report_shows_the_needs_and_the_cases(run: ModuleType, tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    cases = {
        "meta": {"model": "gemma", "date": "2026-12-07", "prompt": "read_feedback v4"},
        "summary": {
            "cases": 2,
            "passed": 1,
            "needs_found": [2, 3],
            "pairs_separated": [0, 1],
            "no_need_cases_clean": [1, 1],
        },
        "cases": [
            {
                "id": "filters-and-sms",
                "passed": False,
                "needs_read": 1,
                "problems": ["« filters/sms » read as one need"],
            },
            {"id": "drive-is-a-question", "passed": True, "needs_read": 0, "problems": []},
        ],
    }
    (runs / "cases-20261207T100000+0000.json").write_text(json.dumps(cases), encoding="utf-8")
    text = run.write_report(tmp_path, runs).read_text(encoding="utf-8")
    assert "**1/2** cases pass; needs found 2/3, pairs read apart 0/1" in text
    assert "| filters-and-sms | **no** | 1 | « filters/sms » read as one need |" in text


def test_mistral_runs_masked_and_stops_on_health_before_anything_is_sent(
    run: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Since TT.1 nothing refuses Mistral: the router is built with its PII masker (the seed files on the
    host). An unconfigured URL stops the run at the health check, offline."""
    import asyncio

    monkeypatch.setenv("MISTRAL_API_KEY", "test-key")
    monkeypatch.setenv("MISTRAL_BASE_URL", "http://<mistral-host>/v1")

    code = asyncio.run(run.main(["--provider", "mistral", "--limit", "1"]))

    assert code == 1
    assert "eval stopped: mistral is misconfigured" in capsys.readouterr().out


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
    assert "### `mistral`\n\nNot run: no run yet." in text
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
