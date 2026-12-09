"""`POST /console/seed/run` (TC.6): `make seed` from the console, as a background run recorded and traced like
the graph runs. Offline: the targets are a fake seeder, the run row a fake log."""

import json
from collections.abc import Iterator
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.console.seed import get_run_log, get_seeder
from app.core.settings import Settings
from app.core.storage import LocalBackend, Storage
from app.ingest.routes import get_ingest_context_factory
from app.main import app
from app.runtime.graph_runs import GraphRunner, get_ingest_runner, get_seed_runner, get_trace_hub
from app.runtime.trace import TraceHub
from app.seed import load
from app.seed.load import TARGETS, Outcome, Target

SEEDED: dict[Target, list[Outcome]] = {
    "accounts": [Outcome("accounts", 30, 0)],
    "storage": [Outcome("storage", 40, 0)],
    "mailpit": [Outcome("mailpit", 98, 0)],
    "plane": [
        Outcome("plane backlog", 24, 0),
        Outcome("plane intake", 70, 0),
        Outcome("plane comments", 65, 0),
    ],
}


class FakeSeeder:
    """Creates everything the first time, keeps everything after; `broken` targets raise as unreachable."""

    def __init__(self) -> None:
        self.seeded: list[Target] = []
        self.broken: dict[Target, Exception] = {}

    async def seed(self, target: Target) -> list[Outcome]:
        if target in self.broken:
            raise self.broken[target]
        again = target in self.seeded
        self.seeded.append(target)
        return [Outcome(o.target, 0, o.created) if again else o for o in SEEDED[target]]


class FakeRunLog:
    def __init__(self) -> None:
        self.runs: dict[int, dict[str, Any]] = {}

    async def start(self, graph: str) -> int:
        run_id = len(self.runs) + 1
        self.runs[run_id] = {"graph": graph, "stats": None}
        return run_id

    async def finish(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


@pytest.fixture
def seeder() -> FakeSeeder:
    return FakeSeeder()


@pytest.fixture
def log() -> FakeRunLog:
    return FakeRunLog()


@pytest.fixture
def client(seeder: FakeSeeder, log: FakeRunLog) -> Iterator[TestClient]:
    runner, hub = GraphRunner("seed"), TraceHub()
    app.dependency_overrides[get_seeder] = lambda: seeder
    app.dependency_overrides[get_run_log] = lambda: log
    app.dependency_overrides[get_seed_runner] = lambda: runner
    app.dependency_overrides[get_ingest_runner] = lambda: GraphRunner("ingest")
    app.dependency_overrides[get_trace_hub] = lambda: hub
    with TestClient(app) as test_client:  # one event loop for the request and the background run
        yield test_client
    app.dependency_overrides.clear()


def start(client: TestClient) -> int:
    started = client.post("/console/seed/run")
    assert started.status_code == 202
    run_id: int = started.json()["run_id"]
    return run_id


def read_events(client: TestClient, run_id: int) -> list[dict[str, Any]]:
    with client.stream("GET", f"/runs/{run_id}/trace") as response:  # ends with the run
        assert response.status_code == 200
        body = "".join(response.iter_text())
    return [json.loads(line[len("data: ") :]) for line in body.splitlines() if line.startswith("data: ")]


def test_a_seed_answers_at_once_then_its_trace_seeds_each_target_in_order(
    client: TestClient, seeder: FakeSeeder, log: FakeRunLog
) -> None:
    run_id = start(client)
    events = read_events(client, run_id)

    assert events[0] == {"at": events[0]["at"], "type": "run", "run_id": run_id, "graph": "seed"}
    assert [e["node"] for e in events if e["type"] == "node_start"] == list(TARGETS)
    plane_end = next(e for e in events if e["type"] == "node_end" and e["node"] == "plane")
    assert plane_end["counts"] == {"created": 24 + 70 + 65, "kept": 0}
    report = events[-1]["report"]
    assert events[-1]["type"] == "done" and report["run_id"] == run_id
    assert report["created"] == 30 + 40 + 98 + 24 + 70 + 65 and report["kept"] == 0 and report["failed"] == []
    assert [c["what"] for c in report["targets"][3]["counts"]] == [
        "plane backlog",
        "plane intake",
        "plane comments",
    ]
    # The run row keeps the report and one step per target, for the console's runs table.
    row = log.runs[run_id]
    assert row["graph"] == "seed" and row["stats"]["created"] == report["created"]
    assert [s["node"] for s in row["stats"]["steps"]] == list(TARGETS)
    assert all(s["llm_calls"] == 0 and s["errors"] == 0 for s in row["stats"]["steps"])


def test_a_second_seed_creates_nothing(client: TestClient) -> None:
    read_events(client, start(client))
    again = read_events(client, start(client))[-1]["report"]
    assert again["created"] == 0 and again["kept"] == 30 + 40 + 98 + 24 + 70 + 65


def test_an_unreachable_target_is_reported_and_the_others_still_run(
    client: TestClient, seeder: FakeSeeder, log: FakeRunLog
) -> None:
    seeder.broken["mailpit"] = OSError("connection refused")
    run_id = start(client)
    events = read_events(client, run_id)

    failed = next(e for e in events if e["type"] == "node_end" and e["node"] == "mailpit")
    assert failed["error"] == "OSError"  # the type only in the trace (names and numbers)
    assert events[-1]["type"] == "done"
    report = events[-1]["report"]
    assert report["failed"] == ["mailpit"]
    assert report["targets"][2]["error"] == "OSError: connection refused"
    assert seeder.seeded == ["accounts", "storage", "plane"]
    assert [s["errors"] for s in log.runs[run_id]["stats"]["steps"]] == [0, 0, 1, 0]


def test_a_bug_ends_the_trace_with_its_error_and_closes_the_run(
    client: TestClient, seeder: FakeSeeder, log: FakeRunLog
) -> None:
    seeder.broken["storage"] = RuntimeError("not an unreachable tool")  # not one of SEED_ERRORS
    run_id = start(client)
    events = read_events(client, run_id)

    assert events[-1] == {
        "at": events[-1]["at"],
        "type": "error",
        "detail": "RuntimeError: not an unreachable tool",
    }
    stats = log.runs[run_id]["stats"]
    assert "not an unreachable tool" in stats["error"] and [s["node"] for s in stats["steps"]] == ["accounts"]


def test_the_status_names_the_last_seed(client: TestClient) -> None:
    assert client.get("/console/seed/run").json() == {"run_id": None, "running": False}
    run_id = start(client)
    read_events(client, run_id)
    assert client.get("/console/seed/run").json() == {"run_id": run_id, "running": False}


def test_a_second_seed_is_refused_while_one_runs(client: TestClient) -> None:
    app.dependency_overrides[get_seed_runner] = lambda: Busy("seed")
    refused = client.post("/console/seed/run")
    assert refused.status_code == 409 and "seed" in refused.json()["detail"]


def test_the_seed_is_refused_while_an_ingest_runs(client: TestClient) -> None:
    app.dependency_overrides[get_ingest_runner] = lambda: Busy("ingest")
    refused = client.post("/console/seed/run")
    assert refused.status_code == 409 and "ingest" in refused.json()["detail"]


def test_ingest_is_refused_while_the_seed_loads(client: TestClient) -> None:
    app.dependency_overrides[get_seed_runner] = lambda: Busy("seed")
    app.dependency_overrides[get_ingest_context_factory] = lambda: lambda: nullcontext()
    refused = client.post("/ingest/run")
    assert refused.status_code == 409 and "seed" in refused.json()["detail"]


# ── The live seeder runs `make seed`'s own code on the storage it is given ──────────────────────────────


@pytest.mark.anyio
async def test_the_live_seeder_drops_the_inapp_comments_on_the_api_storage(tmp_path: Path) -> None:
    storage = Storage({"local": LocalBackend(tmp_path)}, active="local")
    seeder = get_seeder(storage, Settings())

    first = await seeder.seed("storage")
    again = await seeder.seed("storage")

    inapp = [i for i in load.load_feedback(Settings().repo_dir / "seed") if i.channel == "inapp"]
    assert [(o.created, o.kept) for o in first] == [(len(inapp), 0)]
    assert [(o.created, o.kept) for o in again] == [(0, len(inapp))]
    assert len(list((tmp_path / "drops" / "inapp").iterdir())) == len(inapp)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
