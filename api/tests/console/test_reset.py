"""« Reset analysis » (TC.9, ADR-049): the console's preview and reset, the rows each name maps to, and René's
Plane items. Offline: the routes run on fakes, Plane on responses recorded from the running v1.5.1."""

import copy
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import Table

from app.connectors.plane import PlaneError, WorkItem
from app.console.reset import (
    CHECKPOINT_TABLES,
    DELETED,
    EMBEDDING_COLUMNS,
    KEPT_ROWS,
    READING_COLUMNS,
    READING_ROWS,
    UNLINKED,
    LivePlaneItems,
    get_plane_items,
    get_reset_store,
    renes,
)
from app.console.seed import get_run_log
from app.core.settings import Settings
from app.db.models import Base, Feedback
from app.domain.reset import CLEARED_ALWAYS, KEPT_ALWAYS, READING, ResetPlan
from app.main import app
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_ingest_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from tests.console.support.seed import FakeRunLog, read_events
from tests.support import paths

FIXTURES = paths.FIXTURES / "plane"
BASE = "http://plane.test"
WS = f"{BASE}/api/v1/workspaces/cadenza"
PID = "cf24222c-7621-4ac8-a78c-b8d17f758286"
SEEDED_ID = "0b6f7e3c-0000-4000-8000-00000000seed"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def table(target: type[Base] | Table) -> Table:
    return target if isinstance(target, Table) else target.__table__  # type: ignore[return-value]


# ── What each name clears: the schema, read offline ─────────────────────────────────────────────────


def test_every_cleared_name_has_its_rows_in_the_plans_order() -> None:
    assert tuple(DELETED) == tuple(n for n in CLEARED_ALWAYS if n not in ("plane work items", *UNLINKED))
    assert tuple(KEPT_ROWS) == KEPT_ALWAYS
    assert set(READING_ROWS) == set(READING) - {"readings", "embeddings"}  # those two are feedback columns


def test_grouping_unlinks_a_need_from_its_request_and_keeps_its_grounding() -> None:
    """Analysis v2 (ADR-059): `resolution` and `grounding` are reading-side facts. Scope `grouping` only sets
    `request_id` back to NULL; scope `reading` deletes the need rows, their grounding with them."""
    assert {name: (c.table.name, c.key) for name, c in UNLINKED.items()} == {
        "need links": ("feedback_need", "request_id")
    }
    assert table(READING_ROWS["needs"]).name == "feedback_need"
    assert {"resolution", "grounding", "grounded_run_id"} <= set(table(READING_ROWS["needs"]).columns.keys())


def test_the_deletion_order_never_breaks_a_foreign_key() -> None:
    """A row pointing at a cleared table is cleared before it, or goes with it (ON DELETE CASCADE)."""
    order = [table(t).name for t in DELETED.values()]
    for position, name in enumerate(order):
        for other in Base.metadata.sorted_tables:
            for fk in other.foreign_keys:
                if fk.column.table.name != name or other.name == name:
                    continue
                cleared_before = other.name in order[:position]
                unlinked = any(c.table.name == other.name for c in UNLINKED.values())  # set to NULL before
                assert cleared_before or unlinked or fk.ondelete == "CASCADE", f"{other.name} → {name}"


def test_no_kept_table_points_at_a_cleared_one_without_a_cascade() -> None:
    cleared = {table(t).name for t in DELETED.values()}
    for kept in KEPT_ROWS.values():
        for fk in table(kept).foreign_keys:
            assert fk.column.table.name not in cleared, f"{table(kept).name} → {fk.column.table.name}"


def test_every_feedback_column_is_either_ingests_or_renes_reading() -> None:
    ingest = {
        "id",
        "channel",
        "source_ref",
        "account_id",
        "author",
        "internal_author",
        "received_at",
        "content_hash",
        "raw_text",
    }
    reading = set(READING_COLUMNS) | set(EMBEDDING_COLUMNS)
    # The PO's (ADR-065): a reset keeps them. `excluded_at` (« hors analyse », rev 2 L4.7) joins the facts a
    # reset that forgets her decisions clears (`changes/keep.MARKS`) with its operation, `exclude`.
    pos = {"reading_frozen_at", "excluded_at"}
    assert ingest.isdisjoint(reading) and pos.isdisjoint(ingest | reading)
    assert set(table(Feedback).columns.keys()) == ingest | reading | pos  # a new column is classified here


def test_a_storys_paused_thread_is_cleared_from_langgraphs_tables() -> None:
    assert set(CHECKPOINT_TABLES) == {"checkpoints", "checkpoint_blobs", "checkpoint_writes"}


# ── René's Plane items (recorded responses) ─────────────────────────────────────────────────────────


def work_items_page() -> dict[str, Any]:
    """The recorded page (two items René pushed) plus one the seed wrote, on a single page."""
    page = fixture("work_items_page")
    seeded = copy.deepcopy(page["results"][0])
    seeded |= {"id": SEEDED_ID, "external_source": "cadenza-seed", "external_id": "BL-07"}
    page["results"].append(seeded)
    page["next_page_results"] = False
    return page


def test_only_the_items_rene_pushed_are_his() -> None:
    items = [WorkItem.model_validate(w) for w in work_items_page()["results"]]
    assert [w.external_id for w in renes(items)] == ["spike-135109", "spike-134134"]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def plane_settings() -> Settings:
    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        plane_base_url=BASE,
        plane_api_key="test-key",
        plane_workspace_slug="cadenza",
        plane_project="SPIKE",
    )


@pytest.mark.anyio
@respx.mock
async def test_plane_loses_renes_items_and_keeps_the_seeds() -> None:
    respx.get(f"{WS}/projects/").respond(json=fixture("projects"))
    respx.get(f"{WS}/projects/{PID}/work-items/").respond(json=work_items_page())
    ours = [w for w in work_items_page()["results"] if w["external_source"] == "po-copilot"]
    deletes = [respx.delete(f"{WS}/projects/{PID}/work-items/{w['id']}/").respond(204) for w in ours]
    seeded = respx.delete(f"{WS}/projects/{PID}/work-items/{SEEDED_ID}/").respond(204)

    plane = LivePlaneItems(plane_settings())
    assert await plane.count() == 2
    assert await plane.delete() == ["spike-135109", "spike-134134"]
    assert [route.call_count for route in deletes] == [1, 1]
    assert not seeded.called  # the seed's backlog is never touched


@pytest.mark.anyio
@respx.mock
async def test_a_project_not_created_yet_holds_nothing_of_renes() -> None:
    respx.get(f"{WS}/projects/").respond(json={**fixture("projects"), "results": []})
    plane = LivePlaneItems(plane_settings())
    assert await plane.count() == 0
    assert await plane.delete() == []


@pytest.mark.anyio
@respx.mock
async def test_a_plane_that_cannot_be_reached_raises_before_anything_is_deleted() -> None:
    respx.get(f"{WS}/projects/").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(PlaneError):
        await LivePlaneItems(plane_settings()).delete()


# ── Routes (fakes) ──────────────────────────────────────────────────────────────────────────────────

COUNTS = {
    "scores": 40,
    "stories": 3,
    "evidence": 250,
    "requests": 19,
    "theme links": 270,
    "themes": 16,
    "readings": 316,
    "embeddings": 316,
    "feedback": 316,
    "accounts": 30,
    "runs": 61,
    "model calls": 2400,
    "chat threads": 4,
}


class FakeStore:
    def __init__(self) -> None:
        self.cleared: list[ResetPlan] = []
        self.counted: list[ResetPlan] = []

    async def counts(self, chosen: ResetPlan) -> dict[str, int]:
        self.counted.append(chosen)
        return dict(COUNTS)

    async def clear(self, chosen: ResetPlan) -> dict[str, int]:
        self.cleared.append(chosen)
        return {name: COUNTS[name] for name in chosen.clears if name in COUNTS}

    async def open_runs(self) -> list[str]:
        return []


class FakePlane:
    def __init__(self) -> None:
        self.items = ["story-12", "story-14"]
        self.broken = False

    async def count(self) -> int:
        if self.broken:
            raise PlaneError("GET /projects/: ConnectError")
        return len(self.items)

    async def delete(self) -> list[str]:
        if self.broken:
            raise PlaneError("GET /projects/: ConnectError")
        deleted, self.items = self.items, []
        return deleted


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def plane() -> FakePlane:
    return FakePlane()


@pytest.fixture
def log() -> FakeRunLog:
    return FakeRunLog()


def provide(runner: GraphRunner) -> Any:
    return lambda: runner  # no parameter: FastAPI would read one as a query parameter


@pytest.fixture
def client(store: FakeStore, plane: FakePlane, log: FakeRunLog) -> Iterator[TestClient]:
    hub = TraceHub()
    app.dependency_overrides[get_reset_store] = lambda: store
    app.dependency_overrides[get_plane_items] = lambda: plane
    app.dependency_overrides[get_run_log] = lambda: log
    app.dependency_overrides[get_trace_hub] = lambda: hub
    for get, name in (
        (get_reset_runner, "reset"),
        (get_seed_runner, "seed"),
        (get_ingest_runner, "ingest"),
        (get_analysis_runner, "analyze"),
        (get_prioritize_runner, "prioritize"),
    ):
        app.dependency_overrides[get] = provide(GraphRunner(name))
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_the_preview_counts_what_each_scope_clears_and_changes_nothing(
    client: TestClient, store: FakeStore, plane: FakePlane
) -> None:
    grouping = client.get("/console/reset", params={"scope": "grouping"}).json()
    assert [(c["what"], c["count"]) for c in grouping["clears"]][:3] == [
        ("plane work items", 2),
        ("scores", 40),
        ("stories", 3),
    ]
    assert {k["what"] for k in grouping["keeps"]} >= {"feedback", "readings", "embeddings", "runs"}
    reading = client.get("/console/reset", params={"scope": "reading"}).json()
    assert [c["what"] for c in reading["clears"]][-2:] == ["readings", "embeddings"]
    assert store.cleared == [] and plane.items == ["story-12", "story-14"]
    assert client.get("/console/reset", params={"scope": "everything"}).status_code == 422


def test_a_plane_it_cannot_read_still_previews_with_the_reason(client: TestClient, plane: FakePlane) -> None:
    plane.broken = True
    shown = client.get("/console/reset").json()
    assert shown["scope"] == "grouping" and shown["clears"][0]["count"] is None
    assert shown["plane_error"].startswith("PlaneError")


def test_a_reset_runs_plane_then_the_database_and_is_recorded_as_a_run(
    client: TestClient, store: FakeStore, plane: FakePlane, log: FakeRunLog
) -> None:
    started = client.post("/console/reset", json={"scope": "reading"})
    assert started.status_code == 202
    run_id = started.json()["run_id"]
    events = read_events(client, run_id)

    assert events[0]["type"] == "run" and events[0]["graph"] == "reset"
    assert [e["node"] for e in events if e["type"] == "node_start"] == ["plane", "database"]
    plane_end = next(e for e in events if e["type"] == "node_end" and e["node"] == "plane")
    assert plane_end["counts"] == {"deleted": 2}
    report = events[-1]["report"]
    assert events[-1]["type"] == "done" and report["scope"] == "reading"
    assert report["plane_deleted"] == ["story-12", "story-14"]
    assert report["cleared"]["themes"] == 16 and report["cleared"]["readings"] == 316
    assert store.cleared[0].readings and plane.items == []
    row = log.runs[run_id]
    assert row["graph"] == "reset" and row["stats"]["cleared"] == report["cleared"]
    assert [s["node"] for s in row["stats"]["steps"]] == ["plane", "database"]
    assert client.get("/console/reset/run").json() == {"run_id": run_id, "running": False}


def test_a_plane_failure_stops_the_reset_before_the_database(
    client: TestClient, store: FakeStore, plane: FakePlane, log: FakeRunLog
) -> None:
    plane.broken = True
    run_id = client.post("/console/reset", json={"scope": "grouping"}).json()["run_id"]
    events = read_events(client, run_id)
    assert events[-1]["type"] == "error" and events[-1]["detail"].startswith("PlaneError")
    assert store.cleared == []
    assert log.runs[run_id]["stats"]["error"].startswith("PlaneError")
    assert log.runs[run_id]["stats"]["steps"][0] == log.runs[run_id]["stats"]["steps"][0] | {"errors": 1}


@pytest.mark.parametrize(
    "get",
    [get_reset_runner, get_seed_runner, get_ingest_runner, get_analysis_runner, get_prioritize_runner],
)
def test_a_reset_waits_for_any_run_to_end(client: TestClient, store: FakeStore, get: Any) -> None:
    app.dependency_overrides[get] = lambda: Busy("analyze")
    refused = client.post("/console/reset", json={"scope": "grouping"})
    assert refused.status_code == 409 and "run is going on" in refused.json()["detail"]
    assert store.cleared == []


def test_the_pos_decisions_are_kept_unless_the_box_is_ticked(
    client: TestClient, store: FakeStore, log: FakeRunLog
) -> None:
    """ADR-065: « Also forget the PO's decisions » is off by default, for the preview and the reset."""
    kept = client.get("/console/reset").json()
    assert not kept["forget_po"] and {"PO-kept requests", "not-a-request needs"} <= {
        k["what"] for k in kept["keeps"]
    }
    forgotten = client.get("/console/reset", params={"forget_po": "true"}).json()
    assert forgotten["forget_po"] and forgotten["clears"][0]["what"] == "PO-kept themes"
    assert [c.forget_po for c in store.counted] == [False, True]

    run_id = client.post("/console/reset", json={"scope": "grouping"}).json()["run_id"]
    assert read_events(client, run_id)[-1]["report"]["forget_po"] is False
    run_id = client.post("/console/reset", json={"scope": "grouping", "forget_po": True}).json()["run_id"]
    assert read_events(client, run_id)[-1]["report"]["forget_po"] is True
    assert [c.forget_po for c in store.cleared] == [False, True]
    assert log.runs[run_id]["stats"]["forget_po"] is True


def test_a_scope_must_be_named_correctly(client: TestClient) -> None:
    assert client.post("/console/reset", json={"scope": "all"}).status_code == 422
    assert client.post("/console/reset", json={}).status_code == 422
