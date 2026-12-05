"""`/prioritize`, `/prioritize/run`, `PATCH /requests/{id}/score` (T5.3), offline on the ranking's fakes."""

import asyncio
import threading
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_trace_hub,
)
from app.graphs.prioritize_store import CandidateSource
from app.graphs.trace import TraceHub
from app.main import app
from app.prioritize_routes import RankingSources, get_prioritize_context_factory, get_ranking_sources
from tests.test_prioritize_graph import WORLD, MemoryStore, ScriptedModel, context
from tests.test_prioritize_ranking import SOURCES, MemoryScores


@pytest.fixture
def scores() -> MemoryScores:
    return MemoryScores(kinds={int(s.id[3:]): s.kind for s in SOURCES})


@pytest.fixture
def client(scores: MemoryScores) -> Iterator[TestClient]:
    store = MemoryStore(list(SOURCES))
    app.dependency_overrides[get_ranking_sources] = lambda: RankingSources(store, scores, WORLD)
    app.dependency_overrides[get_prioritize_context_factory] = lambda: (
        lambda llm, lens: context(store, ScriptedModel(), scores=scores, lens=lens)
    )
    runner, hub = GraphRunner("prioritize"), TraceHub()
    app.dependency_overrides[get_prioritize_runner] = lambda: runner
    app.dependency_overrides[get_trace_hub] = lambda: hub
    app.dependency_overrides[get_analysis_runner] = lambda: GraphRunner("analyze")
    with TestClient(app) as test_client:  # one event loop for the request and the background run
        yield test_client
    app.dependency_overrides.clear()


def run_and_wait(client: TestClient) -> int:
    started = client.post("/prioritize/run")
    assert started.status_code == 202
    run_id: int = started.json()["run_id"]
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # ends with the run
        events = "".join(response.iter_text())
    assert "event: done" in events
    return run_id


def order(body: dict[str, Any]) -> list[int]:
    return [i["request_id"] for i in body["items"]]


def test_before_any_run_the_ranking_is_empty_and_says_why(client: TestClient) -> None:
    body = client.get("/prioritize").json()
    assert (body["run_id"], body["items"]) == (None, [])
    assert {u["reason"] for u in body["unscored"]} == {"not_assessed"}


def test_a_run_answers_at_once_then_the_ranking_comes_from_its_judgments(client: TestClient) -> None:
    run_id = run_and_wait(client)
    body = client.get("/prioritize").json()

    assert body["run_id"] == run_id and order(body) == [1, 2, 3]
    gantt = body["items"][0]
    assert (gantt["rank"], gantt["rice"], gantt["moscow"]["category"]) == (1, 2.0, "should")
    assert gantt["rationale"] and gantt["rationale_stale"] is False
    assert gantt["generated_by"] == {
        "provider": "local",
        "model": "gemma-test",
        "run_id": run_id,
        "at": body["scored_at"],
        "prompts": ["assess_impact", "propose_moscow", "explain_ranks"],
    }
    assert body["excluded"] == [
        {"request_id": 4, "title": "Notifications Android", "reason": "bug_triage", "theme_id": None}
    ]


def test_an_override_answers_with_the_new_ranking_and_a_null_clears_it(client: TestClient) -> None:
    run_and_wait(client)
    moved = client.patch("/requests/2/score", json={"effort_points": 1, "note": "socle déjà là"})
    assert moved.status_code == 200
    assert order(moved.json()) == [2, 1, 3]
    assert moved.json()["items"][0]["overrides"]["effort_points"] == 1

    kept = client.patch("/requests/2/score", json={"impact_level": "high"})  # merged, not replaced
    sso = kept.json()["items"][0]
    assert (sso["overrides"]["effort_points"], sso["overrides"]["impact_level"]) == (1, "high")

    client.patch("/requests/2/score", json={"effort_points": None, "impact_level": None, "note": None})
    assert order(client.get("/prioritize").json()) == [1, 2, 3]
    assert client.get("/prioritize").json()["items"][1]["overrides"] is None


# ── Capacity and the frameworks' figures (T7.2) ─────────────────────────────────────────────────────


def rice_rows(body: dict[str, Any]) -> list[tuple[int, int, float]]:
    return [(i["request_id"], i["rank"], i["rice"]) for i in body["items"]]


def test_a_capacity_moves_moscow_never_rice_or_the_rank_and_marks_explanations(client: TestClient) -> None:
    run_and_wait(client)
    sprint = client.get("/prioritize").json()
    tried = client.get("/prioritize", params={"capacity": 0}).json()

    assert (sprint["capacity"], sprint["default_capacity"]) == (
        WORLD.strategy.delivery.sprint_capacity_points,
    ) * 2
    assert (tried["capacity"], tried["default_capacity"]) == (0, sprint["default_capacity"])
    assert rice_rows(tried) == rice_rows(sprint)  # RICE and the rank do not read the capacity
    assert {i["moscow"]["category"] for i in tried["items"]} == {"wont"}  # nothing fits in 0 points
    assert {i["moscow"]["category"] for i in sprint["items"]} != {"wont"}
    assert all(i["rationale_stale"] for i in tried["items"])  # written for the sprint's capacity (ADR-039)
    assert not any(i["rationale_stale"] for i in sprint["items"])
    assert [
        (b["category"], b["committed_cumulative"], b["limit"]) for b in tried["frameworks"]["moscow"]
    ] == [
        ("must", 0, 0),
        ("should", 0, 0),
        ("could", 0, 0),
    ]


def test_the_frameworks_carry_the_quadrant_lines_and_the_cumulative_budget(client: TestClient) -> None:
    run_and_wait(client)
    body = client.get("/prioritize").json()
    items, frameworks = body["items"], body["frameworks"]
    capacity = body["capacity"]

    lines = frameworks["value_effort"]
    values = sorted(i["value"] for i in items)
    efforts = sorted(i["effort"]["points"] for i in items)
    assert (lines["value_median"], lines["effort_median"]) == (values[1], efforts[1])  # three ranked items
    budget = frameworks["moscow"]
    assert [b["limit"] for b in budget] == [capacity * 0.6, capacity * 0.8, capacity * 1.0]
    for b in budget:
        placed = [i["effort"]["points"] for i in items if i["moscow"]["category"] == b["category"]]
        assert b["points"] == sum(placed)
    assert budget[-1]["committed_cumulative"] == sum(b["points"] for b in budget)
    assert all("rationale_cited_ids" in i for i in items)


def test_before_any_run_there_are_no_quadrant_lines(client: TestClient) -> None:
    assert client.get("/prioritize").json()["frameworks"]["value_effort"] is None


def test_an_override_answers_under_the_same_capacity(client: TestClient) -> None:
    run_and_wait(client)
    moved = client.patch("/requests/2/score", params={"capacity": 0}, json={"effort_points": 1})
    assert moved.json()["capacity"] == 0
    assert {i["moscow"]["category"] for i in moved.json()["items"]} == {"wont"}
    assert client.get("/prioritize").json()["capacity"] == WORLD.strategy.delivery.sprint_capacity_points


@pytest.mark.parametrize("capacity", [-1, 501, "beaucoup"])
def test_a_capacity_out_of_bounds_is_a_422(client: TestClient, capacity: object) -> None:
    assert client.get("/prioritize", params={"capacity": capacity}).status_code == 422
    assert client.patch("/requests/1/score", params={"capacity": capacity}, json={}).status_code == 422


def test_overrides_are_refused_for_what_cannot_be_ranked(client: TestClient) -> None:
    assert client.patch("/requests/99/score", json={"moscow": "must"}).status_code == 404
    bug = client.patch("/requests/4/score", json={"moscow": "must"})
    assert bug.status_code == 422 and "triaged" in bug.json()["detail"]
    assert client.patch("/requests/1/score", json={"impact_level": "énorme"}).status_code == 422
    assert client.patch("/requests/1/score", json={"reach": 40}).status_code == 422  # counted, never set
    assert client.patch("/requests/1/score", json={"effort_points": 0}).status_code == 422


def test_an_unknown_lens_is_a_422(client: TestClient) -> None:
    assert client.get("/prioritize", params={"lens": "tout_pour_le_ca"}).status_code == 422
    assert client.post("/prioritize/run", params={"lens": "tout_pour_le_ca"}).status_code == 422
    lens = WORLD.strategy.lenses[0].id
    assert client.get("/prioritize", params={"lens": lens}).json()["lens"] == lens


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


class BusyAnalysis(GraphRunner):
    busy = True  # type: ignore[assignment]


def test_one_model_run_at_a_time(client: TestClient) -> None:
    app.dependency_overrides[get_prioritize_runner] = lambda: Busy("prioritize")
    assert client.post("/prioritize/run").status_code == 409
    app.dependency_overrides[get_prioritize_runner] = lambda: GraphRunner("prioritize")
    app.dependency_overrides[get_analysis_runner] = lambda: BusyAnalysis("analyze")
    refused = client.post("/prioritize/run")
    assert refused.status_code == 409 and "analysis" in refused.json()["detail"]
    app.dependency_overrides[get_analysis_runner] = lambda: GraphRunner("analyze")
    app.dependency_overrides[get_reset_runner] = lambda: Busy("reset")
    refused = client.post("/prioritize/run")
    assert refused.status_code == 409 and "reset" in refused.json()["detail"]


# ── GET /prioritize/run: a screen reloaded mid-run finds the run again ──────────────────────────────


class GatedStore(MemoryStore):
    """Holds the run at its first step until the test opens the gate (from the test's own thread)."""

    def __init__(self) -> None:
        super().__init__(list(SOURCES))
        self.gate = threading.Event()

    async def candidates(self) -> list[CandidateSource]:
        await asyncio.to_thread(self.gate.wait)
        return await super().candidates()


def test_the_run_status_says_which_run_goes_on_and_its_trace_replays_from_the_start(
    client: TestClient, scores: MemoryScores
) -> None:
    assert client.get("/prioritize/run").json() == {"run_id": None, "running": False}

    store = GatedStore()
    app.dependency_overrides[get_prioritize_context_factory] = lambda: (
        lambda llm, lens: context(store, ScriptedModel(), scores=scores, lens=lens)
    )
    run_id = client.post("/prioritize/run").json()["run_id"]
    assert client.get("/prioritize/run").json() == {"run_id": run_id, "running": True}  # the reloaded page

    store.gate.set()
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # a late follower gets every event
        events = "".join(response.iter_text())
    assert events.startswith("event: run\n") and "event: done" in events
    assert client.get("/prioritize/run").json() == {"run_id": run_id, "running": False}


def test_after_a_409_the_status_tells_a_prioritize_run_from_an_analysis(client: TestClient) -> None:
    busy = Busy("prioritize")
    busy.run_id = 7
    app.dependency_overrides[get_prioritize_runner] = lambda: busy
    assert client.post("/prioritize/run").status_code == 409
    assert client.get("/prioritize/run").json() == {"run_id": 7, "running": True}  # follow run 7

    app.dependency_overrides[get_prioritize_runner] = lambda: GraphRunner("prioritize")
    app.dependency_overrides[get_analysis_runner] = lambda: BusyAnalysis("analyze")
    assert client.post("/prioritize/run").status_code == 409
    assert client.get("/prioritize/run").json()["running"] is False  # so the analysis is in the way
