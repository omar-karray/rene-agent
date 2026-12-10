"""The stories measurements' own logic (evals/stories/run.py): the cases and the scoring are code, so they are
tested too, offline. The measurements themselves call the model and are run by hand."""

import asyncio
import importlib.util
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest
import yaml
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage

from app.core.llm import LLMRouter
from app.core.redaction import Lexicon, Names, Pseudonymizer, StaticNames
from app.seed.world import load_world
from app.stories.drafting.draft import StoryDrafter
from app.stories.model import Criterion, NeedRef, UserStory
from app.stories.review.invest import INVEST_KEYS, InvestCriterion
from tests.support import paths
from tests.support.calls import ENV, JsonChatModel

RUN_PY = paths.REPO / "evals" / "stories" / "run.py"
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


# ── The draft's measurement (stories v2, TV.1 S1) ────────────────────────────────────────────────────


def test_the_draft_cases_load_checked_and_are_the_lead_s_measured_ones(run: ModuleType) -> None:
    cases = run.load_draft_cases(texts=run.slot_texts())  # every quote verbatim in its slot's words
    assert len(cases) >= 8 and not any(c.sample for c in cases)  # frozen from the live state (TV.1 W3)
    assert any(c.problem is None for c in cases)  # a residual request: no theme problem to name
    for case in cases:
        assert case.key_needs and set(case.key_needs) <= {n.ref for n in case.story_input.needs}
        assert case.problem in (None, *range(1, len(case.story_input.problems) + 1))
        assert all(run.HANDLE.match(h) for h in case.handles.values())


def write_cases(tmp_path: Path, case: dict[str, Any]) -> Path:
    path = tmp_path / "cases.yaml"
    path.write_text(yaml.safe_dump({"version": 1, "cases": [case]}, allow_unicode=True), encoding="utf-8")
    return path


CASE: dict[str, Any] = {
    "id": "c1",
    "why": "Garde le choix du problème.",
    "request": {"title": "Noter le temps passé", "description": "Sur la tâche."},
    "problems": ["Premier problème.", "Second problème."],
    "needs": [
        {"feedback": "FB-0016", "statement": "Suivre le temps.",
         "quotes": ["rien dans Cadenza ne nous permet de le suivre"], "channel": "comment", "segment": "mid",
         "key": True},
        {"feedback": "FB-0044", "position": 1, "statement": "Tenir le budget.", "quotes": ["le budget vendu"],
         "channel": "email", "module": "tasks"},
    ],
    "expect": {"problem": 2},
}  # fmt: skip


@pytest.mark.parametrize(
    ("change", "said"),
    [
        ({"expect": {"problem": 3}}, "expect.problem"),
        ({"needs": [CASE["needs"][1]]}, "key: true"),
        ({"needs": [CASE["needs"][0] | {"quotes": ["inventé par le cas"]}]}, "not verbatim"),
        ({"needs": [CASE["needs"][0] | {"feedback": "REQ-12"}]}, "slot handle"),
        ({"needs": [CASE["needs"][0], CASE["needs"][0]]}, "given twice"),
    ],
)
def test_a_case_the_loader_cannot_trust_is_refused(
    run: ModuleType, tmp_path: Path, change: dict[str, Any], said: str
) -> None:
    with pytest.raises(ValueError, match=said):
        run.load_draft_cases(write_cases(tmp_path, CASE | change), texts=run.slot_texts())


def test_the_gold_persona_is_the_authors_majority_and_a_tie_accepts_each(run: ModuleType) -> None:
    personas = {
        "FB-0001": "elise",
        "FB-0002": None,
        "FB-0003": "sophie",
        "FB-0004": "sophie",
        "FB-0005": "lea",
    }
    assert run.gold_personas(["FB-0001", "FB-0003", "FB-0004"], personas) == {"sophie"}
    assert run.gold_personas(["FB-0001", "FB-0005", "FB-0002"], personas) == {"elise", "lea"}
    assert run.gold_personas(["FB-0002"], personas) == frozenset()
    assert run.slot_personas()["FB-0001"] == "elise"  # the frozen dataset's own record


def drafted_story(**changes: Any) -> UserStory:
    values: dict[str, Any] = {
        "title": "Noter le temps passé sur une tâche",
        "persona_id": "sophie",
        "as_a": "cheffe de projet",
        "i_want": "noter le temps passé sur une tâche",
        "so_that": "je facture sans reconstituer de mémoire",
        "acceptance_criteria": [
            Criterion(given="une tâche", when="je note 2 heures", then="elles s'affichent")
        ]
        * 2,
        "evidence_ids": ["16"],
        "evidence_needs": [NeedRef(feedback_id=16, position=0)],
    }
    return UserStory.model_validate(values | changes)


def test_a_draft_is_scored_on_persona_citations_problem_criteria_names_and_figures(
    run: ModuleType, tmp_path: Path
) -> None:
    [case] = run.load_draft_cases(write_cases(tmp_path, CASE))
    lexicon = Lexicon(Names.of(people=["Gaëlle Fournival"]))
    good = run.score_draft(case, drafted_story(), 2, frozenset({"sophie"}), lexicon, True)
    assert good["persona_ok"] and good["cited_within_shown"] and good["problem_ok"] and good["criteria_ok"]
    assert (good["key_recall"], good["cited"], good["name_hits"]) == (1.0, ["FB-0016#0"], [])
    assert good["invented_figures"] == ["2"]  # « 2 heures » is in nothing the draft read

    bad = run.score_draft(
        case,
        drafted_story(
            persona_id="marc",
            so_that="Gaëlle Fournival facture",
            evidence_needs=[NeedRef(feedback_id=44, position=1), NeedRef(feedback_id=99, position=0)],
            acceptance_criteria=[Criterion(given="une tâche", when="je note", then="affiché")] * 6,
        ),
        None,
        frozenset({"sophie"}),
        lexicon,
    )
    assert (bad["persona_ok"], bad["cited_within_shown"], bad["key_recall"]) == (False, False, 0.0)
    assert (bad["problem_ok"], bad["criteria_ok"], bad["name_hits"]) == (False, False, ["Gaëlle Fournival"])
    assert bad["first_critique_passed"] is None and bad["invented_figures"] == []


def test_the_draft_summary_rates_answered_cases_and_counts_calls(run: ModuleType) -> None:
    items = [
        {"id": "a", "sample": True, "persona_ok": True, "cited_within_shown": True, "key_recall": 1.0,
         "problem_ok": True, "criteria_ok": True, "name_hits": [], "invented_figures": [],
         "first_critique_passed": True, "calls": 2, "seconds": 30.0},
        {"id": "b", "sample": False, "persona_ok": None, "cited_within_shown": True, "key_recall": 0.5,
         "problem_ok": False, "criteria_ok": True, "name_hits": ["Gaëlle"], "invented_figures": ["12"],
         "first_critique_passed": False, "calls": 3, "seconds": 50.0},
        {"id": "c", "sample": False, "error": "LLMOutputError: invalid", "calls": 0},
    ]  # fmt: skip
    summary = run.score_drafts(items)
    assert (summary["cases"], summary["samples"], summary["failed"]) == (3, 1, ["c"])
    assert (summary["persona_rate"], summary["problem_rate"], summary["key_recall"]) == (1.0, 0.5, 0.75)
    assert (summary["name_hit_cases"], summary["invented_figure_cases"]) == (["b"], ["b"])
    assert (summary["first_critique_pass_rate"], summary["calls"], summary["seconds"]) == (0.5, 5, 80.0)


@dataclass(frozen=True)
class FakeCritiqued:
    criteria: tuple[InvestCriterion, ...]
    attempts: int = 1
    seconds: float = 4.0
    prompt: str = "invest_critic v2"


class FakeCritic:
    """Stories v2's critic as the runner calls it: `small` ko, so the first critique does not pass."""

    def __init__(self) -> None:
        self.needs: list[list[str]] = []

    async def critique(self, router: Any, story: UserStory, needs: list[str], siblings: Any = ()) -> Any:
        self.needs.append(list(needs))
        criteria = tuple(
            InvestCriterion(key=key, level="ko" if key == "small" else "ok", reason="R.", fix="F.")
            for key in INVEST_KEYS
        )
        return FakeCritiqued(criteria)


def test_the_draft_run_drafts_critiques_and_scores_each_case_offline(run: ModuleType, tmp_path: Path) -> None:
    [case] = run.load_draft_cases(write_cases(tmp_path, CASE))
    answer = {
        "title": "Noter le temps passé sur une tâche", "persona": "sophie", "as_a": "cheffe de projet",
        "i_want": "noter le temps passé sur une tâche", "so_that": "je facture juste",
        "acceptance_criteria": [{"given": "une tâche", "when": "je note", "then": "affiché"},
                                {"given": "une tâche notée", "when": "je modifie", "then": "mis à jour"}],
        "problem": 2, "cited": [1],
    }  # fmt: skip
    model = JsonChatModel(messages=iter([AIMessage(json.dumps(answer, ensure_ascii=False))]))
    router = LLMRouter(ENV, models={"local": cast(BaseChatModel, model)})
    drafter = StoryDrafter.from_world(WORLD, Pseudonymizer(StaticNames(Names())))
    report = run.Report(kind="draft", provider="local", model="gemma-test", prompt="draft_story v2")
    critic = FakeCritic()

    asyncio.run(
        run.run_draft(router, drafter, [case], {"FB-0016": "sophie"}, Lexicon(Names()), report, critic)
    )

    [item] = report.items
    assert critic.needs == [["Suivre le temps."]]  # the cited needs' statements only
    assert (item["persona_ok"], item["problem_ok"], item["first_critique_passed"]) == (True, True, False)
    assert (item["calls"], item["critic_prompt"], item["cited"]) == (2, "invest_critic v2", ["FB-0016#0"])
    assert report.summary["first_critique_pass_rate"] == 0.0 and report.summary["failed"] == []
