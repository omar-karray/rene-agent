"""« Results », the comparison on two to four sides (owner, 2026-12-11: « up to 4 sessions in comparison »).

Slots A to D in the order given, A the baseline: per side present its totals, group tallies, cells and target
figures, and no key at all for a slot no side sits in; each side's difference against A (`diffs`, `diff` kept
for B); a question changed when the sides that judged it disagree, drops against A first; sides from different
sets, where a question counts only for the sides asked it. Model against model takes the first four models, a
lone model keeps its empty B. Then the route: `sides=<id,…>`, its refusals (422) and unknown ids (404), and
`a`/`b` as its two-side alias. Pure first; offline, on the fake target.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.bench.results import SessionInput
from app.bench.versus import against_line, compare, pass_sides, session_side
from app.db.models import BenchErrorKind
from tests.bench.support.client import Bench, bench_client
from tests.bench.support.results import (
    GEMMA,
    MEDIUM,
    MISS,
    QS,
    RIGHT,
    SUMMARISE,
    Who,
    golden,
    ran,
    row,
    session_input,
)
from tests.bench.support.sets import SET_ID

SMALL: Who = ("mistral", "mistral-small-test")
LARGE: Who = ("mistral", "mistral-large-test")
QWEN: Who = ("local", "qwen-test")
ANGLES = {"q01": "g-1", "q02": "g-2", "q03": "g-3"}


def run(sid: int, who: Who, verdicts: dict[str, str], **kw: Any) -> SessionInput:
    """A session of `who` on the golden source: per question id asked, the answer that gives its verdict."""
    answers = [row(sid * 10 + i, qid, who, text) for i, (qid, text) in enumerate(verdicts.items())]
    return session_input(sid, answers, angles=ANGLES, **kw)


def keys(record: dict[str, Any]) -> list[str]:
    return [k for k in ("a", "b", "c", "d") if k in record]


# ── Three and four sides ────────────────────────────────────────────────────────────────────────────


def test_three_sessions_each_read_against_a() -> None:
    a = run(1, GEMMA, {"q01": RIGHT, "q02": RIGHT, "q03": MISS})
    b = run(2, MEDIUM, {"q01": RIGHT, "q02": MISS, "q03": RIGHT})
    c = run(3, SMALL, {"q01": RIGHT, "q02": RIGHT, "q03": RIGHT})
    found = compare("sessions", "test", [session_side(x) for x in (a, b, c)], SUMMARISE)
    assert [s.key for s in found.sides] == ["a", "b", "c"]
    assert [(t, found.totals[t].passed) for t in found.totals] == [("a", 2), ("b", 2), ("c", 3)]
    assert found.diffs["b"].model_dump() == {"passed": 0, "partial": 0, "failed": 0, "not_answered": 0}
    assert (found.diffs["c"].passed, found.diffs["c"].failed) == (1, -1)
    assert list(found.diffs) == ["b", "c"] and found.diff == found.diffs["b"]
    assert found.target == {"a": {"answers": 3}, "b": {"answers": 3}, "c": {"answers": 3}}
    (group,) = found.groups
    assert (group.a.passed, group.b.passed, group.c.passed) == (2, 2, 3)
    q02 = next(q for q in group.questions if q.label == "q02")
    assert q02.change == "A pass / B fail / C pass"
    assert [q.label for q in found.changed] == ["q02", "q03"]  # B drops below A on q02: first


def test_four_sides_fill_every_slot_and_drops_against_a_come_first() -> None:
    sides = [
        run(1, GEMMA, {"q01": MISS, "q02": RIGHT, "q03": RIGHT}),
        run(2, MEDIUM, {"q01": RIGHT, "q02": RIGHT, "q03": RIGHT}),
        run(3, SMALL, {"q01": RIGHT, "q02": RIGHT, "q03": RIGHT}),
        run(4, LARGE, {"q01": RIGHT, "q02": RIGHT, "q03": "partial"}),
    ]
    found = compare("sessions", "test", [session_side(x) for x in sides])
    assert [s.key for s in found.sides] == ["a", "b", "c", "d"] and list(found.diffs) == ["b", "c", "d"]
    # q01 moved up for B, C and D (a gain); q03 dropped for D: the drop first, though q01 comes first
    assert [(q.label, q.change) for q in found.changed] == [
        ("q03", "A pass / B pass / C pass / D partial"),
        ("q01", "A fail / B pass / C pass / D pass"),
    ]
    assert found.groups[0].changed == [found.changed[1].key, found.changed[0].key]  # the group's own order
    assert found.diffs["d"].model_dump() == {"passed": 0, "partial": 1, "failed": -1, "not_answered": 0}


def test_two_sides_through_compare_are_the_two_side_answer() -> None:
    a = run(1, GEMMA, {"q01": RIGHT, "q02": MISS})
    b = run(2, MEDIUM, {"q01": MISS, "q02": MISS})
    found = compare("sessions", "test", [session_side(a), session_side(b)])
    assert [q.change for q in found.changed] == ["A pass / B fail"]
    assert list(found.totals) == ["a", "b"] and list(found.diffs) == ["b"] and found.diff == found.diffs["b"]


# ── A slot no side sits in, sides from different sets ───────────────────────────────────────────────


def test_a_slot_no_side_sits_in_is_no_key() -> None:
    a, b, c = (run(i, GEMMA, {"q01": RIGHT}) for i in (1, 2, 3))
    two = compare("sessions", "test", [session_side(a), session_side(b)]).model_dump(mode="json")
    three = compare("sessions", "test", [session_side(x) for x in (a, b, c)]).model_dump(mode="json")
    assert keys(two["totals"]) == keys(two["target"]) == ["a", "b"]
    assert keys(two["groups"][0]) == keys(two["groups"][0]["questions"][0]) == ["a", "b"]
    assert keys(two["diffs"]) == ["b"]
    assert keys(three["groups"][0]) == keys(three["groups"][0]["questions"][0]) == ["a", "b", "c"]
    assert keys(three["diffs"]) == ["b", "c"]


def test_sides_from_different_sets_count_a_question_only_for_the_sides_asked_it() -> None:
    a = run(1, GEMMA, {"q01": RIGHT, "q02": RIGHT, "q03": RIGHT}, set_id="qs-golden-1")
    b = run(2, MEDIUM, {"q01": RIGHT, "q02": RIGHT, "q03": MISS}, set_id="qs-golden-1")
    # another set of the same source, asking only the first question, and that one wrong
    c = run(3, SMALL, {"q01": MISS}, set_id="qs-golden-2", questions=QS[:1])
    found = compare("sessions", "test", [session_side(x) for x in (a, b, c)])
    by_label = {q.label: q for q in found.groups[0].questions}
    assert by_label["q02"].c is None and by_label["q02"].change is None  # not asked of C: no change
    assert by_label["q03"].c is None and by_label["q03"].change == "A pass / B fail"
    assert by_label["q01"].change == "A pass / B pass / C fail"
    assert (found.totals["c"].judged, found.totals["c"].failed) == (1, 1)
    assert [q.label for q in found.changed] == ["q01", "q03"]
    dumped = found.model_dump(mode="json")["groups"][0]["questions"]
    assert [q["c"] is None for q in dumped] == [False, True, True]  # a side present, not asked: null


def test_a_question_only_one_side_judged_is_not_changed() -> None:
    a = run(1, GEMMA, {"q01": RIGHT})
    b = session_input(2, [row(20, "q01", MEDIUM, kind=BenchErrorKind.TIMEOUT)], angles=ANGLES)
    c = run(3, SMALL, {"q02": MISS})
    found = compare("sessions", "test", [session_side(x) for x in (a, b, c)])
    assert found.changed == []


# ── Model against model ─────────────────────────────────────────────────────────────────────────────


def test_a_pass_takes_its_first_four_models_in_results_order() -> None:
    every = [
        run(1, MEDIUM, {"q01": RIGHT}),
        run(2, SMALL, {"q01": RIGHT}),
        run(3, GEMMA, {"q01": MISS}),
        run(4, LARGE, {"q01": RIGHT}),
        run(5, QWEN, {"q01": RIGHT}),
    ]
    sides = pass_sides(every)
    # the self-hosted first (by provider, then answers, then name), as « Results » and the two-side pass
    assert [s.label for s in sides] == [
        "gemma-test",
        "qwen-test",
        "mistral-large-test",
        "mistral-medium-test",
    ]
    found = compare("pass", "test", sides)
    assert [s.key for s in found.sides] == ["a", "b", "c", "d"]


def test_a_pass_one_model_answered_alone_keeps_its_empty_b_and_none_gets_two() -> None:
    sides = pass_sides([run(1, MEDIUM, {"q01": RIGHT})])
    assert [s.label for s in sides] == ["mistral-medium-test", "no second model"]
    assert [s.label for s in pass_sides([])] == ["no second model", "no second model"]
    found = compare("pass", "test", sides)
    assert [s.key for s in found.sides] == ["a", "b"] and found.totals["b"].judged == 0


def test_the_line_names_the_sessions_against_a() -> None:
    a, b, c, d = (session_side(run(i, GEMMA, {"q01": RIGHT})) for i in (1, 2, 3, 4))
    assert against_line([a, b]) == "gemma-test-0001 against gemma-test-0002"
    assert (
        against_line([a, b, c, d])
        == "gemma-test-0001 against gemma-test-0002, gemma-test-0003 and gemma-test-0004"
    )


@pytest.mark.parametrize("count", [0, 1, 5])
def test_compare_takes_two_to_four_sides(count: int) -> None:
    with pytest.raises(ValueError):
        compare("sessions", "test", [session_side(run(i + 1, GEMMA, {"q01": RIGHT})) for i in range(count)])


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


URL = "/console/bench/results/compare"


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


@pytest.mark.parametrize("count", [2, 3, 4])
def test_the_route_compares_two_to_four_sessions_in_slot_order(bench: Bench, count: int) -> None:
    ids = [ran(bench, SET_ID, provider="mistral" if i % 2 else "local") for i in range(count)]
    got = bench.client.get(URL, params={"sides": ",".join(str(i) for i in reversed(ids))})
    assert got.status_code == 200, got.text
    body = got.json()
    slots = ["a", "b", "c", "d"][:count]
    assert body["mode"] == "sessions"
    assert [s["key"] for s in body["sides"]] == slots
    assert [s["sessions"] for s in body["sides"]] == [[i] for i in reversed(ids)]
    assert keys(body["totals"]) == keys(body["target"]) == slots and keys(body["diffs"]) == slots[1:]
    assert keys(body["groups"][0]) == slots and keys(body["groups"][0]["questions"][0]) == slots
    assert body["diff"] == body["diffs"]["b"]
    labels = [s["label"] for s in body["sides"]]
    assert body["line"].startswith(f"{labels[0]} against {labels[1]}")


def test_a_and_b_are_the_two_side_form_of_sides(bench: Bench) -> None:
    gemma, medium = ran(bench, SET_ID), ran(bench, SET_ID, provider="mistral")
    pair = bench.client.get(URL, params={"a": str(gemma), "b": str(medium)}).json()
    sides = bench.client.get(URL, params={"sides": f"{gemma},{medium}"}).json()
    assert pair == sides


def test_the_route_takes_sessions_of_different_sets(tmp_path: Path, bench: Bench) -> None:
    other = golden(tmp_path, "qs-20261207-090000-0A01", "wiki et docs", "golden:knowledge")
    ids = [ran(bench, SET_ID), ran(bench, SET_ID, provider="mistral"), ran(bench, other.set)]
    body = bench.client.get(URL, params={"sides": ",".join(map(str, ids))}).json()
    assert body["group_by"] == "area" and len(body["groups"]) == 2
    theirs = next(g for g in body["groups"] if g["questions"][0]["c"] is not None)
    assert (theirs["a"]["judged"], theirs["b"]["judged"], theirs["c"]["judged"]) == (
        0,
        0,
        len(theirs["questions"]),
    )
    assert all(q["a"] is None and q["b"] is None for q in theirs["questions"])
    assert body["changed"] == []


def test_model_against_model_takes_more_than_two_models(bench: Bench) -> None:
    ids = [ran(bench, SET_ID), ran(bench, SET_ID, provider="mistral")]
    ids.append(ran(bench, SET_ID, provider="mistral", model="mistral-small-test"))
    body = bench.client.get(URL, params={"sessions": ",".join(map(str, ids))}).json()
    assert body["mode"] == "pass"
    assert [s["label"] for s in body["sides"]] == ["gemma-test", "mistral-medium-test", "mistral-small-test"]
    assert keys(body["totals"]) == ["a", "b", "c"] and keys(body["diffs"]) == ["b", "c"]


@pytest.mark.parametrize(
    ("params", "said"),
    [
        ({"sides": "1"}, "two to four"),
        ({"sides": "1,2,3,4,5"}, "two to four"),
        ({"sides": ""}, "a side is a session id"),
        ({"sides": "1,1"}, "twice"),
        ({"sides": "1,two"}, "a side is a session id"),
        ({"sides": "1,2:a"}, "a side is a session id"),
        ({"sides": "1,2", "a": "1"}, "not both"),
        ({"sides": "1,2", "b": "2"}, "not both"),
        ({"sides": "1,2", "sessions": "1"}, "not both"),
        ({"a": "1", "b": "1"}, "twice"),
    ],
)
def test_the_route_refuses_sides_that_are_not_two_to_four_sessions(
    bench: Bench, params: dict[str, str], said: str
) -> None:
    refused = bench.client.get(URL, params=params)
    assert refused.status_code == 422 and said in refused.json()["detail"]


def test_an_unknown_side_is_404_before_anything_is_read(bench: Bench) -> None:
    sid = ran(bench, SET_ID)
    got = bench.client.get(URL, params={"sides": f"{sid},98,99"})
    assert got.status_code == 404 and got.json()["detail"] == "no bench session 98"
