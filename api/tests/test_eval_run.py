"""The eval runner's own logic (evals/run.py): sample order and scoring are code, so they are tested too."""

import importlib.util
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
    assert "eval stopped: mistral is misconfigured" in capsys.readouterr().err  # stdout is the JSON
