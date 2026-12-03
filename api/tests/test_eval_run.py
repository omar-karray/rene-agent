"""The eval runner's own logic (evals/run.py): sample order and scoring are code, so they are tested too."""

import importlib.util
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
