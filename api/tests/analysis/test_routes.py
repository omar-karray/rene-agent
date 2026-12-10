"""`POST /analysis/run` and `GET /runs/{id}/trace` (T4.5, TT.8): started in the background, followed live."""

import json
import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analysis.routes import get_after_analysis, get_context_factory
from app.main import app
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_batch_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from tests.analysis.support.fakes import MemoryReadingStore, ReadingModel, analysis_context, need, reading

GANTT = "Il nous faut le Gantt complet en PDF pour le comité."


CHAINED: list[tuple[int, dict[str, object]]] = []  # what the route handed the prioritization after a run


async def chain(run_id: int, stats: dict[str, object]) -> int | None:
    CHAINED.append((run_id, stats))
    return 99


@pytest.fixture
def client() -> Iterator[TestClient]:
    store = MemoryReadingStore.of(GANTT, GANTT + " Urgent.")
    model = ReadingModel(lambda text: reading(need("Export PDF du Gantt complet", "le Gantt complet en PDF")))
    runner, hub = GraphRunner("analyze"), TraceHub()
    CHAINED.clear()
    app.dependency_overrides[get_after_analysis] = lambda: chain
    app.dependency_overrides[get_context_factory] = lambda: lambda llm: analysis_context(store, model)
    app.dependency_overrides[get_analysis_runner] = lambda: runner
    app.dependency_overrides[get_prioritize_runner] = lambda: GraphRunner("prioritize")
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
    assert events[0]["type"] == "run" and events[0]["graph"] == "analyze" and events[-1]["type"] == "done"
    assert events[-1]["report"]["extracted"] == 2 and events[-1]["report"]["needs"] == 2
    started = [e["node"] for e in events if e["type"] == "node_start"]
    # the reading stage's own steps are traced by name, as the console's layout draws them
    assert {
        "load_unread_feedback",
        "read_feedback",
        "save_readings",
        "load_open_needs",
        "save_requests",
    } <= set(started)


def test_the_end_of_a_run_hands_its_id_and_stats_to_the_prioritization(client: TestClient) -> None:
    run_id = client.post("/analysis/run").json()["run_id"]
    read_events(client, run_id)
    deadline = time.monotonic() + 5  # the trace ends just before the chained start: wait for the task
    while client.get("/analysis/run").json()["running"] and time.monotonic() < deadline:
        time.sleep(0.01)
    assert [i for i, _ in CHAINED] == [run_id]
    # the keys `requests_changed` decides on (whether to start is its call, tested in the runner's tests)
    assert {"requests", "attached", "partitioned", "recovered"} <= set(CHAINED[0][1])


def test_an_unknown_run_has_no_live_trace(client: TestClient) -> None:
    assert client.get("/runs/999/trace").status_code == 404


class BusyRunner(GraphRunner):
    busy = True  # type: ignore[assignment]  # a run that is still going


def test_a_second_analysis_is_refused_while_one_runs(client: TestClient) -> None:
    app.dependency_overrides[get_analysis_runner] = lambda: BusyRunner("analyze")
    assert client.post("/analysis/run").status_code == 409


def test_an_analysis_is_refused_while_a_prioritize_run_goes_on(client: TestClient) -> None:
    app.dependency_overrides[get_prioritize_runner] = lambda: BusyRunner("prioritize")
    refused = client.post("/analysis/run")
    assert refused.status_code == 409 and "prioritize" in refused.json()["detail"]


def test_an_analysis_is_refused_while_the_console_resets_what_it_writes(client: TestClient) -> None:
    app.dependency_overrides[get_reset_runner] = lambda: BusyRunner("reset")
    refused = client.post("/analysis/run")
    assert refused.status_code == 409 and "reset" in refused.json()["detail"]


def test_an_analysis_is_refused_while_a_story_batch_drafts(client: TestClient) -> None:
    app.dependency_overrides[get_batch_runner] = lambda: BusyRunner("draft_stories")
    refused = client.post("/analysis/run")
    assert refused.status_code == 409 and "batch" in refused.json()["detail"]
