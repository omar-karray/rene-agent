"""`POST /analysis/run` and `GET /runs/{id}/trace` (T4.5, TT.8): started in the background, followed live."""

import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analysis_routes import AnalysisRunner, get_context_factory, get_runner, get_trace_hub
from app.graphs.trace import TraceHub
from app.main import app
from tests.test_analyze_graph import ANDROID, GANTT, QUESTION, TWO_NAMES, MemoryStore, ScriptedModel, context


@pytest.fixture
def client() -> Iterator[TestClient]:
    store = MemoryStore.of(*GANTT, *ANDROID, QUESTION)
    runner, hub = AnalysisRunner(), TraceHub()
    app.dependency_overrides[get_context_factory] = lambda: (
        lambda llm: context(store, ScriptedModel(names=TWO_NAMES))
    )
    app.dependency_overrides[get_runner] = lambda: runner
    app.dependency_overrides[get_trace_hub] = lambda: hub
    with TestClient(app) as test_client:  # one event loop for the request and the background run
        yield test_client
    app.dependency_overrides.clear()


def read_events(client: TestClient, run_id: int) -> list[dict[str, Any]]:
    with client.stream("GET", f"/runs/{run_id}/trace") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = "".join(response.iter_text())
    return [json.loads(line[len("data: ") :]) for line in body.splitlines() if line.startswith("data: ")]


def test_a_run_starts_at_once_and_its_trace_ends_with_the_report(client: TestClient) -> None:
    started = client.post("/analysis/run")
    assert started.status_code == 202
    run_id = started.json()["run_id"]

    events = read_events(client, run_id)
    assert events[0]["type"] == "run" and events[-1]["type"] == "done"
    assert len(events[-1]["report"]["themes"]) == 2
    assert {"node_start", "node_end"} <= {e["type"] for e in events}


def test_an_unknown_run_has_no_live_trace(client: TestClient) -> None:
    assert client.get("/runs/999/trace").status_code == 404


class BusyRunner(AnalysisRunner):
    busy = True  # an analysis that is still running


def test_a_second_analysis_is_refused_while_one_runs(client: TestClient) -> None:
    app.dependency_overrides[get_runner] = BusyRunner
    assert client.post("/analysis/run").status_code == 409
