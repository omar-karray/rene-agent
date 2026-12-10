"""« Results », the comparison (TC.34 part 8, ADR-120, `app/bench/versus.py`): two sides, by model over a pass
or two sessions; grouped per area, or per layer within one set; questions met by their source id across
versions; the verdicts that moved, drops first; the totals, the grades and their difference; per side the
target's own figures. Then the route: the default pass, the sessions « Results » reads, two sessions, sides
that are not plain session ids (`138:a`: 422). Pure first; offline, on the fake target.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.bench.versus import EMPTY, model_sides, session_side, versus
from tests.bench.support.client import Bench, bench_client
from tests.bench.support.results import (
    GEMMA,
    MEDIUM,
    MISS,
    RIGHT,
    SUMMARISE,
    figures,
    golden,
    ran,
    row,
    session_input,
    wiki,
)
from tests.bench.support.sets import SET_ID


def test_a_pass_compares_its_two_models_per_area_and_lists_what_moved() -> None:
    sides = model_sides([*wiki(1, 100), *figures(3, 200)])
    assert [s.label for s in sides] == ["gemma-test", "mistral-medium-test"]  # the self-hosted first
    assert [list(s.sessions) for s in sides] == [[1, 4], [2, 3]]
    found = versus("pass", "test", *sides)
    assert found.group_by == "area" and [g.name for g in found.groups] == ["wiki et docs", "comptages"]
    assert [s.provider for s in found.sides] == ["local", "mistral"]
    assert (found.totals["a"].passed, found.totals["a"].failed, found.totals["b"].passed) == (5, 1, 6)
    assert (found.diff.passed, found.diff.failed) == (1, -1)
    (moved,) = found.changed
    assert (moved.label, moved.change, moved.group) == ("q02", "A fail / B pass", "comptages")
    assert moved.a is not None and moved.a.session_id == 4 and moved.a.model == "local:google/gemma-test"
    assert moved.a.reasons == ["cites failed", "figures failed"]
    assert found.groups[1].changed == [moved.key] and found.groups[1].a.pass_rate == pytest.approx(2 / 3)


def test_two_sessions_of_one_set_are_compared_per_layer() -> None:
    medium, gemma = figures(3, 200)
    found = versus("sessions", "test", session_side(medium), session_side(gemma))
    assert [s.label for s in found.sides] == ["mistral-medium-test-0003", "gemma-test-0004"]
    assert found.group_by == "layer" and [g.name for g in found.groups] == ["objects"]
    assert [q.change for q in found.changed] == ["A pass / B fail"]  # a drop, side B worse


def test_the_po_s_grades_are_counted_per_side_beside_the_verdicts() -> None:
    graded = [row(10 + i, f"q0{i + 1}", GEMMA).model_copy(update={"grade": g}) for i, g in enumerate([5, 3])]
    item = session_input(1, graded)
    tally = versus("sessions", "test", session_side(item), EMPTY).totals["a"]
    assert (tally.grades.graded, tally.grades.mean, tally.grades.good_share) == (2, 4.0, 0.5)


def test_two_versions_of_a_source_meet_by_source_id_and_drops_come_first() -> None:
    old = session_input(
        1,
        [row(1, "q01", GEMMA), row(2, "q02", GEMMA, MISS)],
        angles={"q01": "g-1", "q02": "g-2", "q03": "g-3"},
    )
    # the newer version numbers its questions otherwise: q01 is the old q02's angle
    new = session_input(
        2,
        [row(3, "q01", GEMMA), row(4, "q02", GEMMA, MISS)],
        angles={"q01": "g-2", "q02": "g-1", "q03": "g-3"},
    )
    found = versus("sessions", "test", session_side(old), session_side(new))
    assert [q.key for q in found.groups[0].questions] == ["golden:knowledge:g-1", "golden:knowledge:g-2"]
    assert [q.change for q in found.changed] == ["A pass / B fail", "A fail / B pass"]
    assert [(q.a.question_id, q.b.question_id) for q in found.changed if q.a and q.b] == [
        ("q01", "q02"),
        ("q02", "q01"),
    ]


def test_each_side_carries_the_target_s_figures_over_its_answers() -> None:
    medium, gemma = figures(3, 200)
    found = versus("sessions", "test", session_side(medium), session_side(gemma), SUMMARISE)
    assert found.target == {"a": {"answers": 3}, "b": {"answers": 3}}
    assert versus("sessions", "test", session_side(medium), EMPTY, SUMMARISE).target["b"] is None


def test_a_pass_one_model_answered_alone_has_an_empty_second_side() -> None:
    found = versus("pass", "test", *model_sides([session_input(1, [row(1, "q01", MEDIUM, RIGHT)])]), EMPTY)
    assert found.sides[1].label == "no second model" and found.totals["b"].judged == 0
    assert found.changed == [] and found.groups[0].b.pass_rate is None


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


URL = "/console/bench/results/compare"


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from bench_client(tmp_path)


def test_the_route_compares_two_sessions(bench: Bench) -> None:
    gemma, medium = ran(bench, SET_ID), ran(bench, SET_ID, provider="mistral")
    got = bench.client.get(URL, params={"a": str(gemma), "b": f" {medium} "})
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["mode"] == "sessions" and body["group_by"] == "layer"
    assert [s["key"] for s in body["sides"]] == ["a", "b"]
    assert [s["sessions"] for s in body["sides"]] == [[gemma], [medium]]
    assert [s["models"] for s in body["sides"]] == [["local:gemma-test"], ["mistral:mistral-medium-test"]]
    assert body["line"] == f"{body['sides'][0]['label']} against {body['sides'][1]['label']}"
    assert len(body["groups"][0]["questions"]) == 2 and body["target"]["a"] == {"answers": 2}


def test_the_route_refuses_a_side_alone_or_one_that_is_not_a_session_id(bench: Bench) -> None:
    sid = ran(bench, SET_ID)
    assert bench.client.get(URL, params={"a": "1"}).status_code == 422
    assert bench.client.get(URL, params={"a": "x", "b": "1"}).status_code == 422
    refused = bench.client.get(URL, params={"a": f"{sid}:a", "b": str(sid)})  # `138:a`: no longer a side
    assert refused.status_code == 422 and "a side is a session id" in refused.json()["detail"]
    assert bench.client.get(URL, params={"a": "98", "b": "99"}).status_code == 404


def test_by_default_the_pass_s_models(tmp_path: Path, bench: Bench) -> None:
    knowledge = golden(tmp_path, "qs-20261207-090000-0A01", "wiki et docs", "golden:knowledge")
    sid = ran(bench, knowledge.set)
    body = bench.client.get(URL).json()
    assert body["mode"] == "pass" and "model against model" in body["line"]
    assert body["sides"][0]["sessions"] == [sid] and body["sides"][1]["label"] == "no second model"


def test_sessions_given_the_models_of_those_sessions_with_the_line_results_reads(bench: Bench) -> None:
    gemma, medium = ran(bench, SET_ID), ran(bench, SET_ID, provider="mistral")
    params = {"sessions": f"{gemma},{medium}"}
    got = bench.client.get(URL, params=params)
    assert got.status_code == 200, got.text
    body = got.json()
    line = bench.client.get("/console/bench/results", params=params).json()["selection"]["line"]
    assert body["mode"] == "pass" and body["line"] == f"{line} · model against model"
    assert [s["sessions"] for s in body["sides"]] == [[gemma], [medium]]
    assert [s["label"] for s in body["sides"]] == ["gemma-test", "mistral-medium-test"]


def test_sessions_with_a_side_is_refused_and_an_unknown_one_is_404(bench: Bench) -> None:
    refused = bench.client.get(URL, params={"sessions": "1", "a": "1"})
    assert refused.status_code == 422 and "not both" in refused.json()["detail"]
    assert bench.client.get(URL, params={"sessions": "1", "a": "1", "b": "2"}).status_code == 422
    assert bench.client.get(URL, params={"sessions": "1,two"}).status_code == 422
    assert bench.client.get(URL, params={"sessions": "999"}).status_code == 404
