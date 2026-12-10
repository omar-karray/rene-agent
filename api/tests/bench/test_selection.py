"""One selection of a session's questions (TC.34 part 1, `app/bench/selection.py`): the presets on a scored
session, the short syntax (ids, ranges, presets mixed) and its errors, the layer filter, questions queued or
running set apart with why, the questions a replay adds. A session is one model (ADR-120): a selection names
questions, never a chat. Pure, offline, on the scripted checker."""

import pytest

from app.bench.score import score_session
from app.bench.selection import (
    QuestionState,
    SelectionError,
    Skip,
    matches,
    parse,
    resolve,
    states_of,
    with_follows,
)
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.support.sets import answer, failed, q
from tests.bench.support.target import ScriptedChecker

QS = [q("q01"), q("q02", layer="figures"), q("q03"), q("q04", layer="figures"), q("q05")]
IDS = [x.id for x in QS]


def scored_states() -> dict[str, QuestionState]:
    """q01 passes; q02 fails; q03 partial; q04 was not answered (a timeout); q05 never asked."""
    rows = [
        answer("pass", answer_id=1, question_id="q01"),
        answer("fail:cites", answer_id=2, question_id="q02"),
        answer("partial", answer_id=3, question_id="q03"),
        failed(BenchErrorKind.TIMEOUT, "timed out", answer_id=4, question_id="q04"),
    ]
    score = score_session(1, "qs-1", QS, rows, ScriptedChecker())
    return states_of(score.answers, {})


# ── The presets on a scored session ─────────────────────────────────────────────────────────────────


def test_the_presets_read_code_s_score_per_question() -> None:
    states = scored_states()
    assert (states["q01"].verdict, states["q02"].verdict, states["q03"].verdict) == (
        "pass",
        "fail",
        "partial",
    )
    assert states["q04"].not_answered == "timeout" and "q05" not in states

    def of(preset: str) -> list[str]:
        return resolve(preset, QS, states).questions

    assert of("fail") == ["q02"]
    assert of("partial") == ["q03"]
    assert of("not_answered") == ["q04"]
    assert of("not_pass") == ["q02", "q03", "q04"]
    assert of("not_asked") == ["q05"]
    assert of("all") == IDS


def test_a_preset_per_layer() -> None:
    states = scored_states()
    assert resolve("not-pass", QS, states, layer="figures").questions == ["q02", "q04"]
    with pytest.raises(SelectionError, match="no layer 'nope' in this set"):
        resolve("all", QS, states, layer="nope")


def test_a_question_not_asked_matches_only_not_asked_and_all() -> None:
    empty = QuestionState()
    presets = ("all", "not_asked", "not_answered", "fail", "partial", "not_pass")
    assert [p for p in presets if matches(p, empty)] == ["all", "not_asked"]


# ── The short syntax ────────────────────────────────────────────────────────────────────────────────


def test_ids_and_ranges_are_read_in_the_set_s_order() -> None:
    states = scored_states()
    assert parse("q01 q03", IDS, states) == {"q01", "q03"}
    assert parse("q02-q04", IDS, states) == {"q02", "q03", "q04"}
    assert parse("q01, q01", IDS, states) == {"q01"}  # commas, duplicates
    assert resolve("q05 q01 fail", QS, states).questions == ["q01", "q02", "q05"]


@pytest.mark.parametrize(
    ("only", "said"),
    [
        ("q99", "q99 not in this set"),
        ("q01-q99", "q99 not in this set"),
        ("q03-q01", "q03-q01: the range runs backwards"),
        ("q01:a", "q01:a not in this set"),  # no chat any more: a session is one model
        ("fial", "fial: not a question of this set nor a preset"),
        ("  ", "nothing selected"),
    ],
)
def test_a_token_that_names_nothing_is_refused_with_why(only: str, said: str) -> None:
    with pytest.raises(SelectionError, match=said):
        parse(only, IDS, scored_states())


# ── Queued and running questions, replays ───────────────────────────────────────────────────────────


def test_a_question_queued_or_running_is_set_apart_with_why() -> None:
    passed = [answer("pass", answer_id=1, question_id="q01")]
    scores = score_session(1, "qs-1", QS, passed, ScriptedChecker()).answers
    busy = states_of(scores, {"q01": "running", "q05": "queued"})
    assert busy["q01"] == QuestionState(asked=True, verdict="pass", pending="running")  # keeps its verdict
    found = resolve("q01 q04 q05", QS, busy)
    assert found.questions == ["q04"]
    assert found.skipped == [
        Skip(question="q01", why="running: not queued twice"),
        Skip(question="q05", why="queued: not queued twice"),
    ]


def test_a_replay_adds_the_questions_each_one_follows() -> None:
    chained = [
        QS[0],
        QS[1].model_copy(update={"follows": "q01"}),
        QS[2].model_copy(update={"follows": "q02"}),
        QS[3],
        QS[4],
    ]
    assert with_follows(["q03", "q04"], chained) == ["q01", "q02"]
    assert with_follows(["q02", "q03"], chained) == ["q01"]  # q02 already chosen
    assert with_follows(["q04"], chained) == []


def test_a_stopped_turn_is_not_answered_and_a_running_one_is_not_scored() -> None:
    rows = [
        answer("", answer_id=1, question_id="q01", status=BenchStatus.STOPPED),
        answer("", answer_id=2, question_id="q02", status=BenchStatus.RUNNING),
    ]
    states = states_of(score_session(1, "qs-1", QS, rows, ScriptedChecker()).answers, {})
    assert resolve("not_answered", QS, states).questions == ["q01"]
    assert resolve("not_pass", QS, states).questions == ["q01"]  # running: neither asked again nor failed
