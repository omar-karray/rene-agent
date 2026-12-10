"""One selection of a session's cells (TC.34 part 1, `app/bench/selection.py`): the presets on a scored
session, the short syntax (ids, ranges, chats, presets mixed) and its errors, the filters, cells queued or
running set apart with why, the questions a replay adds, and the selection bar's words. Pure, offline."""

import pytest

from app.bench.score import score_session
from app.bench.selection import (
    CellRef,
    CellState,
    SelectionError,
    Skip,
    matches,
    parse,
    resolve,
    states_of,
    summary,
    with_follows,
)
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
from tests.bench.support.score import answer, q

A, B = BenchSlot.A, BenchSlot.B
RIGHT = "rang 3 [REQ-3](REQ-3)"
QS = [
    q("q01", figures=[("rang", "3")], cites=[("request", [3], "demande")]),
    q("q02", figures=[("rang", "3")], cites=[("request", [3], "demande")], layer="figures"),
    q("q03", figures=[("rang", "3")], cites=[("request", [3], "demande")]),
    q("q04", figures=[("rang", "3")], cites=[("request", [3], "demande")], layer="figures"),
]
IDS = [x.id for x in QS]


def scored_states() -> dict[tuple[str, BenchSlot], CellState]:
    """q01 passes in both chats; q02 fails in A, partial in B; q03 was not answered in A (a timeout) and never
    asked in B; q04 never asked anywhere."""
    rows = [
        answer(RIGHT, answer_id=1, question_id="q01", slot=A, refs=["REQ-3"]),
        answer(RIGHT, answer_id=2, question_id="q01", slot=B, refs=["REQ-3"]),
        answer("rien", answer_id=3, question_id="q02", slot=A),
        answer("rang 3", answer_id=4, question_id="q02", slot=B),
        answer("", answer_id=5, question_id="q03", slot=A, status=BenchStatus.FAILED, error="timed out"),
    ]
    rows[4] = rows[4].model_copy(update={"error_kind": BenchErrorKind.TIMEOUT})
    score = score_session(1, "qs-1", QS, rows, {}, {})
    return states_of(score.answers, {})


def cells(*pairs: tuple[str, BenchSlot]) -> list[CellRef]:
    return [CellRef(question=qid, slot=slot) for qid, slot in pairs]


# ── The presets on a scored session ─────────────────────────────────────────────────────────────────


def test_the_presets_read_code_s_score_per_cell() -> None:
    states = scored_states()
    assert states[("q01", A)].verdict == "pass" and states[("q02", A)].verdict == "fail"
    assert states[("q02", B)].verdict == "partial" and states[("q03", A)].not_answered == "timeout"

    def of(preset: str) -> list[CellRef]:
        return resolve(preset, QS, states).cells

    assert of("fail") == cells(("q02", A))
    assert of("partial") == cells(("q02", B))
    assert of("not_answered") == cells(("q03", A))
    assert of("not_pass") == cells(("q02", A), ("q02", B), ("q03", A))
    assert of("not_asked") == cells(("q03", B), ("q04", A), ("q04", B))
    assert len(of("all")) == 8


def test_a_preset_per_chat_and_per_layer() -> None:
    states = scored_states()
    assert resolve("not_pass:b", QS, states).cells == cells(("q02", B))
    assert resolve("not-pass", QS, states, chat=A).cells == cells(("q02", A), ("q03", A))
    assert resolve("not_asked", QS, states, layer="figures").cells == cells(("q04", A), ("q04", B))
    with pytest.raises(SelectionError, match="no layer 'nope' in this set"):
        resolve("all", QS, states, layer="nope")


def test_a_cell_not_asked_matches_only_not_asked_and_all() -> None:
    empty = CellState()
    assert [
        p for p in ("all", "not_asked", "not_answered", "fail", "partial", "not_pass") if matches(p, empty)
    ] == [
        "all",
        "not_asked",
    ]


# ── The short syntax ────────────────────────────────────────────────────────────────────────────────


def test_ids_ranges_and_chats_are_read_in_the_set_s_order() -> None:
    states = scored_states()
    assert parse("q01:a q03:b", IDS, states) == {("q01", A), ("q03", B)}
    assert parse("q02", IDS, states) == {("q02", A), ("q02", B)}  # no chat: both
    assert parse("q02-q04:b", IDS, states) == {("q02", B), ("q03", B), ("q04", B)}
    assert parse("q01:A, q01:a", IDS, states) == {("q01", A)}  # commas, case, duplicates
    assert resolve("q04 q01:b fail:a", QS, states).cells == cells(
        ("q01", B), ("q02", A), ("q04", A), ("q04", B)
    )


@pytest.mark.parametrize(
    ("only", "said"),
    [
        ("q99", "q99 not in this set"),
        ("q01-q99", "q99 not in this set"),
        ("q03-q01", "q03-q01: the range runs backwards"),
        ("q01:c", "q01:c: the chat is a or b"),
        ("fial", "fial: not a question of this set nor a preset"),
        ("  ", "nothing selected"),
    ],
)
def test_a_token_that_names_nothing_is_refused_with_why(only: str, said: str) -> None:
    with pytest.raises(SelectionError, match=said):
        parse(only, IDS, scored_states())


# ── Queued and running cells, replays, the bar ──────────────────────────────────────────────────────


def test_a_cell_queued_or_running_is_set_apart_with_why() -> None:
    passed = [
        answer(RIGHT, answer_id=1, question_id="q01", slot=A, refs=["REQ-3"]),
        answer(RIGHT, answer_id=2, question_id="q01", slot=B, refs=["REQ-3"]),
    ]
    scores = score_session(1, "qs-1", QS, passed, {}, {}).answers
    busy = states_of(scores, {("q01", A): "running", ("q04", B): "queued"})
    assert busy[("q01", A)] == CellState(asked=True, verdict="pass", pending="running")  # keeps its verdict
    found = resolve("q01 q04", QS, busy)
    assert found.cells == cells(("q01", B), ("q04", A))
    assert found.skipped == [
        Skip(question="q01", slot=A, why="running in René A: not queued twice"),
        Skip(question="q04", slot=B, why="queued in René B: not queued twice"),
    ]


def test_a_replay_adds_the_questions_each_cell_follows_in_its_chat() -> None:
    chained = [
        QS[0],
        QS[1].model_copy(update={"follows": "q01"}),
        QS[2].model_copy(update={"follows": "q02"}),
        QS[3],
    ]
    assert with_follows(cells(("q03", B), ("q04", A)), chained) == cells(("q01", B), ("q02", B))
    assert with_follows(cells(("q02", A), ("q03", A)), chained) == cells(("q01", A))  # q02 already chosen
    assert with_follows(cells(("q04", A)), chained) == []


def test_the_bar_says_how_many_turns_in_each_chat() -> None:
    assert summary(cells(("q01", A), ("q02", A), ("q02", B), ("q03", B), ("q04", B))) == (
        "5 turns: 2 in René A, 3 in René B"
    )
    assert summary(cells(("q01", B))) == "1 turn: 1 in René B"
    assert summary([]) == "0 turns"
