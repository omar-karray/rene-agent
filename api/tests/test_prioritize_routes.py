"""`/prioritize`, `/prioritize/run`, `PATCH /features/{id}/score` (T5.3), offline on the ranking's fakes."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analysis_routes import AnalysisRunner, get_runner, get_trace_hub
from app.graphs.trace import TraceHub
from app.main import app
from app.prioritize_routes import (
    PrioritizeRunner,
    RankingSources,
    get_prioritize_context_factory,
    get_prioritize_runner,
    get_ranking_sources,
)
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
    runner, hub = PrioritizeRunner(), TraceHub()
    app.dependency_overrides[get_prioritize_runner] = lambda: runner
    app.dependency_overrides[get_trace_hub] = lambda: hub
    app.dependency_overrides[get_runner] = AnalysisRunner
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
    return [i["feature_request_id"] for i in body["items"]]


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
    assert body["excluded"] == [
        {"feature_request_id": 4, "title": "Notifications Android", "reason": "bug_triage"}
    ]


def test_an_override_answers_with_the_new_ranking_and_a_null_clears_it(client: TestClient) -> None:
    run_and_wait(client)
    moved = client.patch("/features/2/score", json={"effort_points": 1, "note": "socle déjà là"})
    assert moved.status_code == 200
    assert order(moved.json()) == [2, 1, 3]
    assert moved.json()["items"][0]["overrides"]["effort_points"] == 1

    kept = client.patch("/features/2/score", json={"impact_level": "high"})  # merged, not replaced
    sso = kept.json()["items"][0]
    assert (sso["overrides"]["effort_points"], sso["overrides"]["impact_level"]) == (1, "high")

    client.patch("/features/2/score", json={"effort_points": None, "impact_level": None, "note": None})
    assert order(client.get("/prioritize").json()) == [1, 2, 3]
    assert client.get("/prioritize").json()["items"][1]["overrides"] is None


def test_overrides_are_refused_for_what_cannot_be_ranked(client: TestClient) -> None:
    assert client.patch("/features/99/score", json={"moscow": "must"}).status_code == 404
    bug = client.patch("/features/4/score", json={"moscow": "must"})
    assert bug.status_code == 422 and "triaged" in bug.json()["detail"]
    assert client.patch("/features/1/score", json={"impact_level": "énorme"}).status_code == 422
    assert client.patch("/features/1/score", json={"reach": 40}).status_code == 422  # counted, never set
    assert client.patch("/features/1/score", json={"effort_points": 0}).status_code == 422


def test_an_unknown_lens_is_a_422(client: TestClient) -> None:
    assert client.get("/prioritize", params={"lens": "tout_pour_le_ca"}).status_code == 422
    assert client.post("/prioritize/run", params={"lens": "tout_pour_le_ca"}).status_code == 422
    lens = WORLD.strategy.lenses[0].id
    assert client.get("/prioritize", params={"lens": lens}).json()["lens"] == lens


class Busy(PrioritizeRunner):
    busy = True  # type: ignore[assignment]


class BusyAnalysis(AnalysisRunner):
    busy = True  # type: ignore[assignment]


def test_one_model_run_at_a_time(client: TestClient) -> None:
    app.dependency_overrides[get_prioritize_runner] = Busy
    assert client.post("/prioritize/run").status_code == 409
    app.dependency_overrides[get_prioritize_runner] = PrioritizeRunner
    app.dependency_overrides[get_runner] = BusyAnalysis
    refused = client.post("/prioritize/run")
    assert refused.status_code == 409 and "analysis" in refused.json()["detail"]
