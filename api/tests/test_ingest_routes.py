"""`POST /ingest/run` (T3.2, on TT.8's run pattern): started in the background, followed by its trace, whose
last event holds the per-channel report. Offline, on the frozen dataset seeded into the ingest fakes."""

import asyncio
import json
from collections.abc import Iterator, Sequence
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.graph_runs import GraphRunner, get_ingest_runner, get_trace_hub
from app.graphs.ingest import FETCHES
from app.graphs.ingest_normalize import NewFeedback
from app.graphs.ingest_store import FeedbackKey
from app.graphs.trace import TraceHub
from app.ingest_routes import get_ingest_context_factory
from app.main import app
from app.seed import load
from app.seed.scenario import default_seed_dir
from tests.test_ingest_graph import NOW, PARIS, TOTAL, Sources, _sources


@pytest.fixture(scope="module")
def seeded() -> tuple[list[Any], dict[str, Any]]:
    items = load.load_feedback(default_seed_dir())
    return items, load.dated(items, NOW, PARIS)


@pytest.fixture
def sources(seeded: tuple[list[Any], dict[str, Any]], tmp_path: Path) -> Sources:
    return asyncio.run(_sources(*seeded, tmp_path))


@pytest.fixture
def client(sources: Sources) -> Iterator[TestClient]:
    runner, hub = GraphRunner("ingest"), TraceHub()
    app.dependency_overrides[get_ingest_context_factory] = lambda: lambda: nullcontext(sources.context())
    app.dependency_overrides[get_ingest_runner] = lambda: runner
    app.dependency_overrides[get_trace_hub] = lambda: hub
    with TestClient(app) as test_client:  # one event loop for the request and the background run
        yield test_client
    app.dependency_overrides.clear()


def start(client: TestClient) -> int:
    started = client.post("/ingest/run")
    assert started.status_code == 202
    run_id: int = started.json()["run_id"]
    return run_id


def read_events(client: TestClient, run_id: int) -> list[dict[str, Any]]:
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # ends with the run
        assert response.status_code == 200
        body = "".join(response.iter_text())
    return [json.loads(line[len("data: ") :]) for line in body.splitlines() if line.startswith("data: ")]


def test_a_run_answers_at_once_then_its_trace_ends_with_the_report_per_channel(
    client: TestClient, sources: Sources
) -> None:
    run_id = start(client)
    events = read_events(client, run_id)

    assert events[0] == {"at": events[0]["at"], "type": "run", "run_id": run_id, "graph": "ingest"}
    started = {e["node"] for e in events if e["type"] == "node_start"}
    assert started == {
        *FETCHES,
        "normalize_messages",
        "drop_duplicates",
        "save_feedback",
        "attribute_relayed",
        "archive_payloads",
    }
    assert not any(e["type"] == "llm_call" for e in events)  # no model in ingest
    done = events[-1]
    assert done["type"] == "done"
    report = done["report"]
    assert report["run_id"] == run_id and report["total"]["new"] == TOTAL
    assert set(report["channels"]) == {"email", "intake", "comment", "inapp"}
    # The run row keeps the same numbers, for whoever reads the runs table later.
    assert sources.store.runs[run_id]["stats"]["total"] == {
        k: v for k, v in report["total"].items() if v is not None
    }


def test_a_rerun_adds_nothing(client: TestClient) -> None:
    read_events(client, start(client))
    again = read_events(client, start(client))[-1]
    assert again["type"] == "done" and again["report"]["total"]["new"] == 0


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


def test_a_second_ingest_is_refused_while_one_runs(client: TestClient) -> None:
    app.dependency_overrides[get_ingest_runner] = lambda: Busy("ingest")
    refused = client.post("/ingest/run")
    assert refused.status_code == 409 and "ingest" in refused.json()["detail"]


def test_a_crash_ends_the_trace_with_its_error_and_closes_the_run(
    client: TestClient, sources: Sources
) -> None:
    async def broken_insert(rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        raise RuntimeError("database gone")

    sources.store.insert = broken_insert  # type: ignore[method-assign]
    run_id = start(client)
    events = read_events(client, run_id)

    assert events[-1]["type"] == "error" and "database gone" in events[-1]["detail"]
    assert any(e["type"] == "node_end" and e.get("error") == "RuntimeError" for e in events)
    assert "database gone" in sources.store.runs[run_id]["stats"]["error"]
