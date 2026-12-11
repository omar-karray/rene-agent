"""A session scored by the core (`app/bench/score.py`), on the fake target's checker, never René's.

- A turn with no answer to read: running (not scored), not answered (ADR-096: no verdict, why, ask it again),
  or the target's own failure (✗).
- An answer: the checker's verdict with its checks and reasons; nothing to weigh is `unchecked`, left to the
  PO's grade.
- A session: each question's latest answer, the totals and per layer with not-answered counted apart, the PO's
  grades over the answered turns only, and the target's own figures. Offline: no model, no database.
"""

from typing import Any

import pytest

from app.bench.score import UNCHECKED, Tally, score_answer, score_latest, score_session, session_score
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.sets import SET_ID, answer, by_name, failed, q
from tests.bench.support.target import FakeTarget, ScriptedChecker

CHECKER = ScriptedChecker()
Q = q("q01")
PAYMENT = "modèle injoignable : mistral: HTTPStatusError: Error response 402 … Out of credits"


# ── One answer ──────────────────────────────────────────────────────────────────────────────────────


def test_the_checker_s_verdict_its_checks_and_reasons_are_the_score() -> None:
    passed = score_answer(Q, answer("pass"), CHECKER)
    assert (passed.verdict, passed.reasons, passed.answered, passed.unchecked) == ("pass", [], True, False)
    failed_ = score_answer(Q, answer("fail:cites,figures"), CHECKER)
    assert failed_.verdict == "fail" and failed_.reasons == ["cites failed", "figures failed"]
    assert {n: c.ok for n, c in by_name(failed_).items()} == {"cites": False, "figures": False}
    assert score_answer(Q, answer("partial"), CHECKER).verdict == "partial"


def test_an_answer_with_nothing_for_code_to_weigh_is_left_to_the_po_s_grade() -> None:
    score = score_answer(Q, answer("Il fait beau.").model_copy(update={"grade": 4}), CHECKER)
    assert (score.verdict, score.unchecked, score.answered, score.not_answered) == (None, True, True, None)
    assert score.reasons == [UNCHECKED] and by_name(score)["answer"].ok is None
    assert score.grade == 4  # beside code's verdict, never merged


def test_the_target_s_own_failure_fails_and_a_running_turn_is_not_scored() -> None:
    own = score_answer(Q, failed(BenchErrorKind.RENE, "RuntimeError"), CHECKER)
    assert own.verdict == "fail" and own.not_answered is None and "RuntimeError" in own.reasons[0]
    assert by_name(own)["answer"].ok is False
    # a failed row with no kind is the target's: never blamed on the model, never « not answered »
    assert score_answer(Q, failed(None, "timeout"), CHECKER).verdict == "fail"
    running = score_answer(Q, answer("", status=BenchStatus.RUNNING), CHECKER)
    assert (running.verdict, running.not_answered, running.answered) == (None, None, False)
    assert running.reasons == ["still running: not scored"]


@pytest.mark.parametrize(
    ("kind", "said"),
    [
        (BenchErrorKind.PROVIDER, "the model's service failed or refused: " + PAYMENT),
        (BenchErrorKind.TIMEOUT, "the model did not answer in time"),
        (BenchErrorKind.INTERRUPTED, "the bench could not run the turn: " + PAYMENT),
    ],
)
def test_a_turn_that_never_got_its_chance_is_not_answered_with_why(kind: BenchErrorKind, said: str) -> None:
    score = score_answer(Q, failed(kind, PAYMENT), CHECKER)
    assert score.verdict is None and score.not_answered == kind.value and not score.unchecked
    assert score.reasons == [f"not answered: {said}; ask it again"] and not score.answered
    assert by_name(score)["answer"].ok is None and by_name(score)["answer"].short == kind.value


def test_a_stop_is_not_answered_whether_or_not_its_row_says_the_kind() -> None:
    stopped = answer("", status=BenchStatus.STOPPED, error="stopped by the PO")
    for row in (stopped, stopped.model_copy(update={"error_kind": BenchErrorKind.STOPPED})):
        score = score_answer(Q, row, CHECKER)
        assert (score.verdict, score.not_answered) == (None, "stopped")


def test_not_answered_is_counted_apart_by_kind_and_out_of_the_verdicts() -> None:
    tally = Tally()
    kinds = (BenchErrorKind.PROVIDER, BenchErrorKind.PROVIDER, BenchErrorKind.TIMEOUT, BenchErrorKind.RENE)
    for kind in kinds:
        tally.add(score_answer(Q, failed(kind), CHECKER))
    tally.add(score_answer(Q, answer("Il fait beau."), CHECKER))
    tally.add(score_answer(Q, answer("", status=BenchStatus.RUNNING), CHECKER))
    assert tally == Tally(failed=1, unchecked=1, unscored=1, not_answered={"provider": 2, "timeout": 1})


# ── A session ───────────────────────────────────────────────────────────────────────────────────────


QS = [q("q01"), q("q02", layer="safety"), q("q03")]


def test_a_session_scores_each_question_s_latest_answer_with_totals_and_per_layer() -> None:
    answers = [
        answer("fail:figures", answer_id=1),
        answer("pass", answer_id=2),  # a relaunch: the latest counts
        answer("partial", answer_id=3, question_id="q02"),
        answer("pass", answer_id=4, question_id="q02"),
    ]  # q03 never asked: not in the score
    score = score_session(1, SET_ID, QS, answers, CHECKER)
    assert [(s.question_id, s.answer_id, s.verdict) for s in score.answers] == [
        ("q01", 2, "pass"),
        ("q02", 4, "pass"),
    ]
    assert score.totals == Tally(passed=2)
    assert score.layers["safety"].passed == 1 and score.layers["objects"].passed == 1
    assert list(score.layers) == ["objects", "safety"]  # in the set's order of first appearance
    assert score.target is None  # no target's figures asked for


def test_a_session_counts_not_answered_apart_from_the_verdicts() -> None:
    answers = [
        failed(BenchErrorKind.PROVIDER, answer_id=1),
        failed(BenchErrorKind.RENE, answer_id=2, question_id="q02"),
    ]
    score = score_session(1, SET_ID, QS, answers, CHECKER)
    assert score.totals == Tally(failed=1, not_answered={"provider": 1})


def test_the_grades_are_over_the_answered_turns_only() -> None:
    def graded(text: str, aid: int, qid: str, grade: int | None) -> Any:
        return answer(text, answer_id=aid, question_id=qid).model_copy(update={"grade": grade})

    answers = [
        graded("pass", 1, "q01", 5),
        graded("Il fait beau.", 2, "q02", 3),  # unchecked by code, answered: graded
        failed(BenchErrorKind.TIMEOUT, answer_id=3, question_id="q03").model_copy(update={"grade": 1}),
    ]
    grades = score_session(1, SET_ID, QS, answers, CHECKER).grades
    assert (grades.answered, grades.graded, grades.mean) == (2, 2, 4.0)
    assert grades.counts == {1: 0, 2: 0, 3: 1, 4: 0, 5: 1} and grades.good_share == 0.5


def test_a_session_nothing_graded_has_no_mean_and_no_share() -> None:
    grades = score_session(1, SET_ID, QS, [answer("pass", answer_id=1)], CHECKER).grades
    assert (grades.answered, grades.graded, grades.mean, grades.good_share) == (1, 0, None, None)


def test_the_target_s_figures_are_over_the_session_s_scored_answers() -> None:
    answers = [answer("pass", answer_id=1), answer("fail:x", answer_id=2, question_id="q02")]
    triples = score_latest(QS, answers, CHECKER)
    seen = []

    def summarise(checked: Any) -> Any:
        seen.extend(checked)
        return FakeTarget().summarise(checked)

    score = session_score(1, SET_ID, triples, summarise)
    assert score.target == {"answers": 2}
    assert [(c.question.id, c.verdict, c.answered) for c in seen] == [
        ("q01", "pass", True),
        ("q02", "fail", True),
    ]
