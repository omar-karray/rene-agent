"""The knowledge index as a block (ADR-052, TU.4 B1 and B1.1): the rebuild (its run, trace, refusals,
incremental re-indexing), its status, the start-up refresh, and the check's lines. Offline: a temporary
repository, the in-memory table of `tests/retrieval/test_knowledge.py`, the hashing `FakeEmbedder`; no model,
no database."""

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError

from app.console import knowledge as console_knowledge
from app.console.graphs import RunView
from app.console.knowledge import (
    Indexer,
    get_chunk_store,
    get_knowledge_embedder,
    get_rebuilds,
    refresh_if_stale,
    refresh_quietly,
    run_index,
    start_refresh,
)
from app.console.seed import get_run_log
from app.core.embeddings import EmbeddingUnavailable, FakeEmbedder
from app.core.settings import Settings, get_settings
from app.db.models import Run
from app.main import app
from app.retrieval.knowledge import Key, Stored, knowledge_check, read_state
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_ingest_runner,
    get_knowledge_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from tests.console.support.seed import Busy, FakeRunLog, read_events
from tests.retrieval.support.knowledge import GANTT, FakeChunkQueries, FakeChunkStore, make_repo
from tests.support.fakes import DownEmbedder

RUNNERS = (
    (get_knowledge_runner, "knowledge"),
    (get_seed_runner, "seed"),
    (get_ingest_runner, "ingest"),
    (get_analysis_runner, "analyze"),
    (get_prioritize_runner, "prioritize"),
    (get_reset_runner, "reset"),
)


STARTED = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)


class FakeRebuilds:
    """The `run` table's newest `knowledge` row, read from the fake run log (no clock there: a fixed one)."""

    def __init__(self, log: FakeRunLog) -> None:
        self.log = log

    async def last(self) -> RunView | None:
        ids = [i for i, run in self.log.runs.items() if run["graph"] == "knowledge"]
        if not ids:
            return None
        run_id = max(ids)
        stats = self.log.runs[run_id]["stats"]  # None until the run finishes
        finished = None if stats is None else STARTED
        row = Run(id=run_id, graph="knowledge", started_at=STARTED, finished_at=finished, stats=stats or {})
        return RunView.of(row)


class NoTable(FakeChunkStore):
    """The table before `make migrate`: Postgres refuses the read."""

    async def stored(self) -> dict[Key, Stored]:
        raise ProgrammingError("SELECT …", {}, Exception('relation "knowledge_chunk" does not exist'))


def no_model() -> Any:
    raise AssertionError("the model must not be loaded when nothing is to embed")


class CountingEmbedder(FakeEmbedder):
    texts = 0

    def embed(self, texts: Any) -> Any:
        CountingEmbedder.texts += len(texts)
        return super().embed(texts)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


@pytest.fixture
def store() -> FakeChunkStore:
    return FakeChunkStore()


@pytest.fixture
def log() -> FakeRunLog:
    return FakeRunLog()


def provide(value: Any) -> Any:
    return lambda: value  # no parameter: FastAPI would read one as a query parameter


@pytest.fixture
def client(repo: Path, store: FakeChunkStore, log: FakeRunLog) -> Iterator[TestClient]:
    CountingEmbedder.texts = 0
    app.dependency_overrides[get_settings] = provide(Settings(repo_dir=repo))
    app.dependency_overrides[get_chunk_store] = provide(store)
    app.dependency_overrides[get_knowledge_embedder] = provide(CountingEmbedder)
    app.dependency_overrides[get_run_log] = provide(log)
    app.dependency_overrides[get_rebuilds] = provide(FakeRebuilds(log))
    app.dependency_overrides[get_trace_hub] = provide(TraceHub())
    for get, name in RUNNERS:
        app.dependency_overrides[get] = provide(GraphRunner(name))
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def rebuild(client: TestClient) -> tuple[int, list[dict[str, Any]]]:
    started = client.post("/console/knowledge/run")
    assert started.status_code == 202
    run_id = started.json()["run_id"]
    return run_id, read_events(client, run_id)


def test_a_rebuild_reads_embeds_and_writes_and_is_recorded_as_a_run(
    client: TestClient, store: FakeChunkStore, log: FakeRunLog
) -> None:
    run_id, events = rebuild(client)

    assert events[0]["type"] == "run" and events[0]["graph"] == "knowledge"
    assert [e["node"] for e in events if e["type"] == "node_start"] == [
        "read_sections",
        "embed_sections",
        "save_sections",
    ]
    ends = {e["node"]: e["counts"] for e in events if e["type"] == "node_end"}
    assert ends["read_sections"] == {"pages": 4, "chunks": 6, "to_embed": 6}
    assert ends["embed_sections"] == {"embedded": 6} and ends["save_sections"] == {
        "added": 6,
        "updated": 0,
        "removed": 0,
    }
    report = events[-1]["report"]
    assert events[-1]["type"] == "done"
    assert {
        k: report[k] for k in ("pages", "chunks", "added", "updated", "removed", "unchanged", "embedded")
    } == {
        "pages": 4,
        "chunks": 6,
        "added": 6,
        "updated": 0,
        "removed": 0,
        "unchanged": 0,
        "embedded": 6,
    }
    assert len(store.rows) == 6 and CountingEmbedder.texts == 6
    row = log.runs[run_id]
    assert row["graph"] == "knowledge" and row["stats"]["added"] == 6
    assert [s["node"] for s in row["stats"]["steps"]] == list(console_knowledge.NODES)
    assert client.get("/console/knowledge/run").json() == {"run_id": run_id, "running": False}


def test_a_second_rebuild_embeds_nothing_and_a_section_edit_only_that_section(
    client: TestClient,
    repo: Path,
    store: FakeChunkStore,
) -> None:
    rebuild(client)
    ids = {key: row["id"] for key, row in store.rows.items()}
    again = rebuild(client)[1][-1]["report"]
    assert (again["embedded"], again["unchanged"], CountingEmbedder.texts) == (0, 6, 6)

    page = repo / "seed/docs/02-produit/03-vue-gantt.md"
    page.write_text(GANTT.replace("Export PDF absent", "Export PDF livré en 4.14"), encoding="utf-8")
    edited = rebuild(client)[1][-1]["report"]
    assert (edited["embedded"], edited["updated"], edited["unchanged"]) == (1, 1, 5)
    assert {key: row["id"] for key, row in store.rows.items()} == ids  # a section keeps its id

    page.write_text(GANTT.split("## Vue Gantt : limites")[0], encoding="utf-8")
    removed = rebuild(client)[1][-1]["report"]
    assert (removed["removed"], removed["embedded"]) == (1, 0) and len(store.rows) == 5


def test_a_source_that_cannot_be_read_fails_the_run_and_writes_nothing(
    client: TestClient,
    repo: Path,
    store: FakeChunkStore,
    log: FakeRunLog,
) -> None:
    (repo / "seed/docs/02-produit/03-vue-gantt.md").write_text(
        "---\nbook: Produit\n---\nno slug\n", encoding="utf-8"
    )
    run_id, events = rebuild(client)
    assert events[-1]["type"] == "error" and "slug" in events[-1]["detail"]
    assert store.writes == 0 and "slug" in log.runs[run_id]["stats"]["error"]


@pytest.mark.parametrize("get_name", RUNNERS, ids=[name for _, name in RUNNERS])
def test_a_rebuild_waits_for_any_run_to_end(client: TestClient, store: FakeChunkStore, get_name: Any) -> None:
    get, name = get_name
    app.dependency_overrides[get] = provide(Busy(name))
    refused = client.post("/console/knowledge/run")
    assert refused.status_code == 409 and f"a {name} run is going on" in refused.json()["detail"]
    assert store.writes == 0


# ── The status: the index against its sources, and its last rebuild ─────────────────────────────────


def status(client: TestClient) -> dict[str, Any]:
    response = client.get("/console/knowledge/status")
    assert response.status_code == 200
    return response.json()


def counts(**changed: int) -> dict[str, int]:
    """The test repository's index counts: 4 pages, 6 sections, then what changed."""
    base = {"pages": 4, "sections": 6, "rows": 6, "stale": 0, "missing": 0, "orphan": 0, "to_embed": 0}
    return base | changed


def test_before_the_first_rebuild_every_section_reads_missing(client: TestClient) -> None:
    assert status(client) == {
        "state": "stale",
        "index": counts(rows=0, missing=6, to_embed=6),
        "detail": None,
        "last": None,
    }


def test_after_a_rebuild_the_status_is_up_to_date_and_names_that_rebuild(client: TestClient) -> None:
    run_id, _ = rebuild(client)
    body = status(client)
    assert (body["state"], body["index"]) == ("up_to_date", counts())
    last = body["last"]
    assert (last["id"], last["graph"], last["finished_at"], last["seconds"]) == (
        run_id,
        "knowledge",
        "2026-12-05T09:00:00Z",
        0.0,
    )
    assert last["stats"]["embedded"] == 6 and "error" not in last["stats"]
    assert CountingEmbedder.texts == 6  # reading the status embeds nothing


def test_an_edited_section_a_new_page_and_a_removed_page_read_as_stale_missing_and_orphan(
    client: TestClient, repo: Path
) -> None:
    rebuild(client)
    gantt = repo / "seed/docs/02-produit/03-vue-gantt.md"
    gantt.write_text(GANTT.replace("La frise", "Le diagramme"), encoding="utf-8")
    (repo / "docs/site/src/content/docs/product/knowledge.md").write_text("---\ntitle: K\n---\n## A\n\nB.\n")
    (repo / "seed/docs/04-notes-de-version/03-version-4-12.md").unlink()
    body = status(client)
    assert body["state"] == "stale"
    assert body["index"] == counts(stale=1, missing=1, orphan=1, to_embed=2)


def test_a_failed_rebuild_is_the_last_one_with_its_error(client: TestClient, repo: Path) -> None:
    (repo / "seed/docs/02-produit/03-vue-gantt.md").write_text("---\nbook: Produit\n---\nno slug\n")
    run_id, _ = rebuild(client)
    body = status(client)
    assert body["state"] == "unavailable" and "slug" in body["detail"]  # the sources themselves are refused
    assert body["last"]["id"] == run_id and "slug" in body["last"]["stats"]["error"]


def test_without_sources_the_status_says_why_instead_of_failing(client: TestClient, repo: Path) -> None:
    for page in sorted((repo / "seed/docs").rglob("*"), reverse=True):
        page.unlink() if page.is_file() else page.rmdir()
    (repo / "seed/docs").rmdir()
    body = status(client)
    assert body["state"] == "unavailable" and body["index"] is None
    assert body["detail"].startswith("KnowledgeSourceError: seed/docs not found")


def test_before_make_migrate_the_status_says_the_table_is_missing(client: TestClient) -> None:
    app.dependency_overrides[get_chunk_store] = provide(NoTable())
    body = status(client)
    assert body["state"] == "unavailable"
    assert (
        body["detail"] == 'ProgrammingError: (builtins.Exception) relation "knowledge_chunk" does not exist'
    )


# ── Freshness: the start-up refresh ─────────────────────────────────────────────────────────────────


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def wait(runner: GraphRunner) -> None:
    assert runner.task is not None
    await runner.task


@pytest.mark.anyio
async def test_a_refresh_with_nothing_changed_starts_no_run_and_loads_no_model(repo: Path) -> None:
    store, log = FakeChunkStore(), FakeRunLog()
    await run_index(repo, store, FakeEmbedder, log)
    runner = GraphRunner("knowledge")
    assert await refresh_if_stale(Indexer(repo, store, no_model, log), runner, [runner]) is None
    assert len(log.runs) == 1 and runner.task is None and store.writes == 1


@pytest.mark.anyio
async def test_a_refresh_behind_its_sources_is_a_knowledge_run_followed_live(repo: Path) -> None:
    store, log, hub = FakeChunkStore(), FakeRunLog(), TraceHub()
    await run_index(repo, store, FakeEmbedder, log)
    gantt = repo / "seed/docs/02-produit/03-vue-gantt.md"
    gantt.write_text(GANTT.replace("La frise", "Le diagramme"), encoding="utf-8")
    runner = GraphRunner("knowledge")

    run_id = await refresh_if_stale(Indexer(repo, store, FakeEmbedder, log, hub), runner, [runner])
    await wait(runner)

    assert run_id == 2 and runner.status().run_id == 2  # the console's runner status follows it
    assert log.runs[2]["graph"] == "knowledge" and log.runs[2]["stats"]["embedded"] == 1
    assert (await read_state(repo, store)).up_to_date


@pytest.mark.anyio
async def test_a_refresh_waits_its_turn_while_another_run_goes_on(repo: Path) -> None:
    store, log = FakeChunkStore(), FakeRunLog()
    runner = GraphRunner("knowledge")
    indexer = Indexer(repo, store, no_model, log)
    assert await refresh_if_stale(indexer, runner, [runner, Busy("analyze")]) is None
    assert store.writes == 0 and log.runs == {}


@pytest.mark.anyio
@pytest.mark.parametrize("broken", ["sources", "table"])
async def test_the_start_up_refresh_logs_and_skips_instead_of_raising(
    repo: Path, broken: str, caplog: pytest.LogCaptureFixture
) -> None:
    store = NoTable() if broken == "table" else FakeChunkStore()
    root = repo / "missing" if broken == "sources" else repo
    runner = GraphRunner("knowledge")
    with caplog.at_level(logging.WARNING, logger="app.console.knowledge"):
        assert await refresh_quietly(Indexer(root, store, no_model, FakeRunLog()), runner, [runner]) is None
    assert "start-up refresh skipped" in caplog.text
    assert ("KnowledgeSourceError" if broken == "sources" else "ProgrammingError") in caplog.text


def test_the_start_up_refresh_is_off_unless_the_stack_turns_it_on() -> None:
    assert Settings().knowledge_refresh_on_start is False  # make test, a bare uvicorn
    assert start_refresh(Settings(knowledge_refresh_on_start=False)) is None


@pytest.mark.anyio
async def test_when_on_the_start_up_refresh_runs_in_the_background_through_the_knowledge_runner(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, log, runner = FakeChunkStore(), FakeRunLog(), GraphRunner("knowledge")
    for name, value in {
        "get_chunk_store": lambda: store,
        "get_embedder": FakeEmbedder,
        "get_run_log": lambda: log,
        "get_trace_hub": TraceHub,
        "get_knowledge_runner": lambda: runner,
        "pipeline_runners": lambda: (runner,),
    }.items():
        monkeypatch.setattr(console_knowledge, name, value)

    task = start_refresh(Settings(repo_dir=repo, knowledge_refresh_on_start=True))
    assert task is not None and not task.done()  # start-up goes on without waiting
    assert await task == 1
    await wait(runner)
    assert log.runs[1]["graph"] == "knowledge" and len(store.rows) == 6


# ── The check ───────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.anyio
async def test_the_check_passes_on_an_index_in_step_with_the_sources(repo: Path) -> None:
    store = FakeChunkStore()
    await run_index(repo, store, FakeEmbedder, FakeRunLog())
    lines = await knowledge_check(repo, store, FakeChunkQueries(store))
    assert [(line.name, line.ok) for line in lines] == [
        ("sources", True),
        ("freshness", True),
        ("full text", True),
    ]
    assert lines[0].detail.startswith("4 pages, 6 chunks (wiki fr 4, docs en 1, docs fr 1)")
    assert lines[1].detail == "6 rows: 0 stale, 0 missing, 0 orphan, in step with the sources"


@pytest.mark.anyio
async def test_the_model_server_off_fails_the_run_and_leaves_the_index_as_it_was(repo: Path) -> None:
    store, log = FakeChunkStore(), FakeRunLog()
    with pytest.raises(EmbeddingUnavailable):
        await run_index(repo, store, DownEmbedder, log)

    assert store.writes == 0 and store.rows == {}
    stats = log.runs[1]["stats"]
    assert stats["error"] == "EmbeddingUnavailable: the model server is unreachable (ConnectError)"
    assert [(s["node"], s["errors"]) for s in stats["steps"]] == [("read_sections", 0), ("embed_sections", 1)]


@pytest.mark.anyio
async def test_the_check_fails_on_a_stale_index_and_says_how_to_fix_it(repo: Path) -> None:
    store = FakeChunkStore()
    await run_index(repo, store, FakeEmbedder, FakeRunLog())
    page = repo / "seed/docs/02-produit/03-vue-gantt.md"
    page.write_text(GANTT.replace("La frise", "Le diagramme"), encoding="utf-8")
    (repo / "docs/site/src/content/docs/product/new.md").write_text("---\ntitle: New\n---\n## A\n\nB.\n")
    freshness = (await knowledge_check(repo, store, FakeChunkQueries(store)))[1]
    assert not freshness.ok and freshness.required
    assert freshness.detail.startswith(
        "IndexStale: 6 rows: 1 stale, 1 missing, 0 orphan; rebuild it (make knowledge-index"
    )


@pytest.mark.anyio
async def test_the_check_fails_on_an_empty_index(repo: Path) -> None:
    store = FakeChunkStore()
    lines = await knowledge_check(repo, store, FakeChunkQueries(store))
    assert [line.ok for line in lines] == [True, False, False]
    assert "Gantt" in lines[2].detail
