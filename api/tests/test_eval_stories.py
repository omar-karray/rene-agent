"""The stories measurements' own logic (evals/stories/run.py): the cases and the scoring are code, so they are
tested too, offline. The measurements themselves call the model and are run by hand."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from app.domain.invest import INVEST_KEYS
from app.seed.world import load_world

RUN_PY = Path(__file__).resolve().parents[2] / "evals" / "stories" / "run.py"
WORLD = load_world()


@pytest.fixture(scope="module")
def run() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_stories_run", RUN_PY)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["evals_stories_run"] = module  # dataclasses resolve their module by name
    spec.loader.exec_module(module)
    return module


def test_the_cases_are_the_five_references_and_six_broken_variants(run: ModuleType) -> None:
    cases = run.load_cases(WORLD)
    references = [c for c in cases if not c.broken]
    broken = [c for c in cases if c.broken]

    assert [c.id for c in references] == ["BL-01", "BL-02", "BL-03", "BL-04", "BL-05"]
    assert len(broken) == 6
    assert {key for c in broken for key in c.expect_ko} == set(INVEST_KEYS)  # every letter broken once
    assert all(c.story != next(r.story for r in references if r.id in c.story.evidence_ids) for c in broken)


def test_a_critic_that_answers_ok_to_everything_detects_nothing(run: ModuleType) -> None:
    """The guard against a false pass: a critic that never says ko cannot score."""
    cases = run.load_cases(WORLD)
    all_ok = {c.id: dict.fromkeys(INVEST_KEYS, "ok") for c in cases}
    summary = run.score_critic(cases, all_ok)
    assert (summary["detection_rate"], summary["flagged_rate"], summary["false_ko_rate"]) == (0.0, 0.0, 0.0)
    assert len(summary["missed"]) == 6


def test_a_critic_that_says_ko_everywhere_is_caught_by_the_false_ko_rate(run: ModuleType) -> None:
    cases = run.load_cases(WORLD)
    all_ko = {c.id: dict.fromkeys(INVEST_KEYS, "ko") for c in cases}
    summary = run.score_critic(cases, all_ko)
    assert (summary["detection_rate"], summary["false_ko_rate"]) == (1.0, 1.0)


def test_a_perfect_critic_and_a_failed_call(run: ModuleType) -> None:
    cases = run.load_cases(WORLD)
    levels = {c.id: {key: ("ko" if key in c.expect_ko else "ok") for key in INVEST_KEYS} for c in cases}
    levels["casse-small"] = None  # the call failed after its retry: counted apart, not as a miss
    summary = run.score_critic(cases, levels)
    assert (summary["detection_rate"], summary["false_ko_rate"]) == (1.0, 0.0)
    assert summary["failed"] == ["casse-small"] and summary["missed"] == []


def test_estimates_score_exact_within_one_step_and_stability(run: ModuleType) -> None:
    truth = {"BL-01": 2, "BL-02": 3, "BL-03": 5}
    rounds = [
        {"BL-01": 2, "BL-02": 5, "BL-03": 13},  # exact, one step off, two steps off
        {"BL-01": 2, "BL-02": 3, "BL-03": None},  # the last call failed
    ]
    summary = run.score_estimates(truth, rounds)
    assert (summary["estimates"], summary["failed"]) == (5, 1)
    assert (summary["exact_rate"], summary["within_one_step_rate"]) == (0.6, 0.8)
    assert summary["stability_rate"] == 0.5  # BL-01 the same twice, BL-02 not; BL-03 incomplete
    assert summary["by_story"]["BL-03"] == [13, None]
    assert run.score_estimates(truth, rounds[:1])["stability_rate"] is None  # one round: nothing to compare
