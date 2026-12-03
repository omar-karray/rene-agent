"""Console "Graphs & runs" (TC.3): graph views from LangGraph itself, runs and data through a fake reader."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.console_graphs import DataView, RunView, ThemeView, get_console_reader
from app.main import app

STARTED = datetime(2026, 12, 3, 18, 0, tzinfo=UTC)


class FakeReader:
    def __init__(self) -> None:
        self.limits: list[int] = []

    async def runs(self, limit: int) -> list[RunView]:
        self.limits.append(limit)
        run = RunView(
            id=10,
            graph="analyze",
            provider="local",
            model="gemma",
            started_at=STARTED,
            finished_at=None,
            seconds=None,
            stats={"steps": [{"node": "extract", "runs": 11, "seconds": 600.0, "llm_calls": 274}]},
        )
        return [run][:limit]

    async def data(self) -> DataView:
        return DataView(
            feedback=273,
            processed=273,
            embedded=273,
            flagged=1,
            by_channel={"email": 98},
            by_kind={"bug": 29},
            in_themes=209,
            themes=[ThemeView(id=1, label="Export PDF du Gantt complet", summary="…", size=39)],
        )


@pytest.fixture
def reader() -> Iterator[FakeReader]:
    fake = FakeReader()
    app.dependency_overrides[get_console_reader] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_console_reader, None)


def test_graphs_are_described_by_langgraph_itself() -> None:
    views = {g["name"]: g for g in TestClient(app).get("/console/graphs").json()}
    assert list(views) == ["ingest", "analyze"]
    ingest = views["ingest"]
    assert {"fetch_mailpit", "normalize", "archive_raw"} <= set(ingest["nodes"])
    assert not any(n.startswith("__") for n in ingest["nodes"])
    assert ingest["mermaid"].startswith("---") and "fetch_mailpit" in ingest["mermaid"]


def test_the_analyze_loop_and_its_exits_are_drawn() -> None:
    analyze = next(g for g in TestClient(app).get("/console/graphs").json() if g["name"] == "analyze")
    edges = {(e["source"], e["target"], e["conditional"]) for e in analyze["edges"]}
    # the routing after `embed` lists its targets, so the diagram shows the loop and both exits
    assert {("embed", "extract", True), ("embed", "cluster", True), ("embed", "__end__", True)} <= edges
    assert ("cluster", "name_themes", False) in edges


def test_runs_pass_the_limit_and_bound_it(reader: FakeReader) -> None:
    client = TestClient(app)
    body = client.get("/console/runs?limit=5").json()
    assert reader.limits == [5]
    assert body[0]["stats"]["steps"][0]["llm_calls"] == 274
    assert client.get("/console/runs?limit=0").status_code == 422
    assert client.get("/console/runs?limit=201").status_code == 422


def test_data_returns_counts_and_themes(reader: FakeReader) -> None:
    body = TestClient(app).get("/console/data").json()
    assert (body["feedback"], body["in_themes"], body["themes"][0]["size"]) == (273, 209, 39)
