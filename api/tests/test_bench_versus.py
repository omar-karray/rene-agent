"""« Results », the comparison (TC.34 part 8, `app/bench/versus.py`): two sides, by model over a pass or by a
session's deck; grouped per area, or per layer within one set; questions met by their source id across
versions; the verdicts that moved, drops first; the totals and their difference; per side the tools called,
the intent's routes and code's gates. Then the route: the default pass, the sessions « Results » reads, two
decks of one session, sides that are not one. Pure first; offline."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.bench.model import RunFacts
from app.bench.versus import EMPTY, deck_side, model_sides, tool_use, versus
from app.db.models import BenchSlot
from tests.bench.support.launch import LOCAL, setup
from tests.bench.support.results import (
    GEMMA,
    MEDIUM,
    RIGHT,
    gemma_a_medium_b,
    medium_a_gemma_b,
    ran,
    resolved,
    row,
    session_input,
)
from tests.bench.support.runner import Bench

A, B = BenchSlot.A, BenchSlot.B


def test_a_pass_compares_its_two_models_per_area_and_lists_what_moved() -> None:
    sides = model_sides([gemma_a_medium_b(1, 100), medium_a_gemma_b(2, 200)])
    assert [s.label for s in sides] == ["gemma-test", "mistral-medium-test"]  # the self-hosted first
    found = versus("pass", "test", *sides)
    assert found.group_by == "area" and [g.name for g in found.groups] == ["wiki et docs", "comptages"]
    assert [s.provider for s in found.sides] == ["local", "mistral"]
    assert (found.totals["a"].passed, found.totals["a"].failed, found.totals["b"].passed) == (5, 1, 6)
    assert (found.diff.passed, found.diff.failed) == (1, -1)
    (moved,) = found.changed
    assert (moved.label, moved.change, moved.group) == ("q02", "A fail / B pass", "comptages")
    assert moved.a is not None and moved.a.session_id == 2 and moved.a.slot == B and moved.a.reasons
    assert found.groups[1].changed == [moved.key] and found.groups[1].a.pass_rate == pytest.approx(2 / 3)


def test_one_session_s_two_decks_are_compared_per_layer() -> None:
    item = medium_a_gemma_b(2, 200)
    found = versus("sessions", "test", deck_side(item, A), deck_side(item, B))
    assert [s.label for s in found.sides] == ["#2 René A · mistral-medium-test", "#2 René B · gemma-test"]
    assert found.group_by == "layer" and [g.name for g in found.groups] == ["objects"]
    assert [q.change for q in found.changed] == ["A pass / B fail"]  # a drop, side B worse


def test_two_versions_of_a_source_meet_by_source_id_and_drops_come_first() -> None:
    angles = {"q01": "g-1", "q02": "g-2", "q03": "g-3"}
    old = session_input(1, [row(1, "q01", A, GEMMA), row(2, "q02", A, GEMMA, "rien", cited=False)])
    new = session_input(2, [row(3, "q01", A, GEMMA), row(4, "q02", A, GEMMA, "rien", cited=False)])
    old = old.__class__(**{**old.__dict__, "angles": angles})
    # the newer version numbers its questions otherwise: q01 is the old q02's angle
    new = new.__class__(**{**new.__dict__, "angles": {"q01": "g-2", "q02": "g-1", "q03": "g-3"}})
    found = versus("sessions", "test", deck_side(old, A), deck_side(new, A))
    assert [q.key for q in found.groups[0].questions] == ["golden:knowledge:g-1", "golden:knowledge:g-2"]
    assert [q.change for q in found.changed] == ["A pass / B fail", "A fail / B pass"]
    assert [(q.a.question_id, q.b.question_id) for q in found.changed if q.a and q.b] == [
        ("q01", "q02"),
        ("q02", "q01"),
    ]


def test_each_side_s_tools_routes_and_refusals_are_counted_from_the_traces() -> None:
    facts = RunFacts.model_validate(
        {
            "refused_calls": [
                {"name": "simulate_ranking", "args": {"ref": "REQ-3"}, "error": "champ inconnu"}
            ],
            "intent": {"kind": "what_if", "source": "code", "route": "simulation"},
        }
    )
    what_if = row(1, "q01", A, GEMMA).model_copy(
        update={"ran": facts, "tools": [{"name": "simulate_ranking", "args": {}, "auto": True}]}
    )
    plain = row(2, "q02", A, GEMMA)
    item = session_input(1, [what_if, plain])
    tools = tool_use(deck_side(item, A).located)
    calls = {c.name: c for c in tools.calls}
    assert (
        calls["simulate_ranking"].ran,
        calls["simulate_ranking"].by_code,
        calls["simulate_ranking"].refused,
    ) == (
        1,
        1,
        1,
    )
    assert calls["get_object"].ran == 1
    assert tools.routes == {"simulation": 1} and tools.intent_fallbacks == 0
    assert tools.gates.refused_calls == 1 and tools.gates.answers == 2


def test_a_pass_one_model_answered_alone_has_an_empty_second_side() -> None:
    found = versus("pass", "test", *model_sides([session_input(1, [row(1, "q01", A, MEDIUM, RIGHT)])]), EMPTY)
    assert found.sides[1].label == "no second model" and found.totals["b"].judged == 0
    assert found.changed == [] and found.groups[0].b.pass_rate is None


# ── The route ───────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def bench(tmp_path: Path) -> Iterator[Bench]:
    yield from setup(tmp_path)


def test_the_route_compares_two_decks_of_a_session(bench: Bench) -> None:
    sid = bench.session()
    asked = bench.client.post(
        f"/console/bench/sessions/{sid}/ask-all", json={"chats": {"a": LOCAL, "b": LOCAL}}
    )
    assert asked.status_code == 202
    bench.settle(sid)
    got = bench.client.get("/console/bench/results/compare", params={"a": f"{sid}:a", "b": f"{sid}:B"})
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["mode"] == "sessions" and body["group_by"] == "layer"
    assert [s["slot"] for s in body["sides"]] == ["a", "b"] and body["sides"][0]["sessions"] == [sid]
    assert len(body["groups"][0]["questions"]) == 2 and set(body["tools"]) == {"a", "b"}


def test_the_route_refuses_a_side_alone_or_one_that_is_not_a_session(bench: Bench) -> None:
    url = "/console/bench/results/compare"
    assert bench.client.get(url, params={"a": "1"}).status_code == 422
    assert bench.client.get(url, params={"a": "x", "b": "1"}).status_code == 422
    assert bench.client.get(url, params={"a": "1:c", "b": "1"}).status_code == 422
    assert bench.client.get(url, params={"a": "98", "b": "99"}).status_code == 404


def test_by_default_the_golden_pass_s_models(tmp_path: Path, bench: Bench) -> None:
    sets = resolved(tmp_path)
    sid = ran(bench, sets["golden:knowledge"])
    body = bench.client.get("/console/bench/results/compare").json()
    assert body["mode"] == "pass" and "model against model" in body["line"]
    assert body["sides"][0]["sessions"] == [sid] and body["sides"][1]["label"] == "no second model"


def test_sessions_given_the_models_of_those_sessions_with_the_line_results_reads(bench: Bench) -> None:
    sid = bench.session()
    asked = bench.client.post(f"/console/bench/sessions/{sid}/ask-all", json={"chats": {"a": LOCAL}})
    assert asked.status_code == 202
    bench.settle(sid)
    params = {"sessions": f"{sid},{sid}"}
    got = bench.client.get("/console/bench/results/compare", params=params)
    assert got.status_code == 200, got.text
    body = got.json()
    line = bench.client.get("/console/bench/results", params=params).json()["selection"]["line"]
    assert body["mode"] == "pass" and body["line"] == f"{line} · model against model"
    assert body["sides"][0]["sessions"] == [sid] and body["sides"][0]["slot"] is None
    assert body["sides"][0]["models"] == ["local:local-configured"]
    assert body["sides"][1]["label"] == "no second model"


def test_sessions_with_a_side_is_refused_and_an_unknown_one_is_404(bench: Bench) -> None:
    url = "/console/bench/results/compare"
    refused = bench.client.get(url, params={"sessions": "1", "a": "1"})
    assert refused.status_code == 422 and "give one or the other" in refused.json()["detail"]
    assert bench.client.get(url, params={"sessions": "1", "a": "1", "b": "2"}).status_code == 422
    assert bench.client.get(url, params={"sessions": "1,two"}).status_code == 422
    assert bench.client.get(url, params={"sessions": "999"}).status_code == 404
