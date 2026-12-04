"""Console "Graphs & runs" (TC.3): graph views from LangGraph itself, runs and data through a fake reader."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.console_graphs import (
    CallsPage,
    CallView,
    DataView,
    PromptView,
    RunView,
    ThemeView,
    get_console_reader,
)
from app.core.llm import RETRY_PROMPT
from app.main import app

STARTED = datetime(2026, 12, 3, 18, 0, tzinfo=UTC)


class FakeReader:
    def __init__(self) -> None:
        self.limits: list[int] = []
        self.call_queries: list[tuple[int, str | None, int, int]] = []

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

    async def calls(self, run_id: int, node: str | None, offset: int, limit: int) -> CallsPage:
        self.call_queries.append((run_id, node, offset, limit))
        first = CallView(
            id=1,
            seq=1,
            node="extract",
            model="gemma",
            system_sha="abc",
            messages=[{"role": "human", "content": "x"}],
            response='{"ok": true}',
            error=None,
            input_tokens=10,
            output_tokens=2,
            seconds=2.1,
        )
        retry = first.model_copy(
            update={
                "id": 2,
                "seq": 2,
                "messages": [*first.messages, {"role": "human", "content": RETRY_PROMPT.format(error="bad")}],
            }
        )
        return CallsPage(graph="analyze", total=2, calls=[first, retry])

    async def prompt(self, sha: str) -> PromptView | None:
        return PromptView(sha=sha, text="Tu aides la PO.") if sha == "abc" else None


@pytest.fixture
def reader() -> Iterator[FakeReader]:
    fake = FakeReader()
    app.dependency_overrides[get_console_reader] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_console_reader, None)


def test_graphs_are_described_by_langgraph_itself() -> None:
    views = {g["name"]: g for g in TestClient(app).get("/console/graphs").json()}
    assert list(views) == ["ingest", "analyze", "prioritize", "stories", "assistant"]
    chat = {(e["source"], e["target"], e["conditional"]) for e in views["assistant"]["edges"]}
    assert {("agent", "tools", True), ("agent", "agent", True), ("tools", "agent", False)} <= chat
    edges = {(e["source"], e["target"]) for e in views["prioritize"]["edges"]}
    assert {("llm_assess", "__end__"), ("propose_moscow", "__end__")} <= edges  # the provider-lost exits
    ingest = views["ingest"]
    assert {"fetch_mailpit", "normalize", "archive_raw"} <= set(ingest["nodes"])
    assert not any(n.startswith("__") for n in ingest["nodes"])
    assert ingest["mermaid"].startswith("---") and "fetch_mailpit" in ingest["mermaid"]


def test_the_analyze_loop_and_its_exits_are_drawn() -> None:
    analyze = next(g for g in TestClient(app).get("/console/graphs").json() if g["name"] == "analyze")
    edges = {(e["source"], e["target"], e["conditional"]) for e in analyze["edges"]}
    # the routing after `embed` lists its targets, so the diagram shows the loop and both exits
    assert {
        ("embed", "extract", True),
        ("embed", "assign_to_themes", True),
        ("embed", "__end__", True),
    } <= edges
    assert {("assign_to_themes", "cluster", False), ("cluster", "name_themes", False)} <= edges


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


def test_calls_of_a_run_are_paged_and_filtered_by_node(reader: FakeReader) -> None:
    client = TestClient(app)
    body = client.get("/console/runs/10/calls?node=extract&offset=20&limit=20").json()
    assert reader.call_queries == [(10, "extract", 20, 20)]
    assert body["total"] == 2 and body["calls"][0]["response"] == '{"ok": true}'
    assert client.get("/console/runs/10/calls?limit=101").status_code == 422


def test_each_call_names_the_prompt_files_it_used(reader: FakeReader) -> None:
    body = TestClient(app).get("/console/runs/10/calls?node=extract").json()
    assert body["graph"] == "analyze"
    assert [c["prompts"] for c in body["calls"]] == [
        ["extract_feedback"],
        ["extract_feedback", "retry_invalid_output"],  # a retry sends the node's prompt, then the retry's
    ]


def test_a_system_prompt_is_served_by_its_hash_and_an_unknown_one_is_404(reader: FakeReader) -> None:
    client = TestClient(app)
    assert client.get("/console/system-prompts/abc").json() == {"sha": "abc", "text": "Tu aides la PO."}
    assert client.get("/console/system-prompts/nope").status_code == 404
