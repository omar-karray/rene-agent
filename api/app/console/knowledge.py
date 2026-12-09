"""The knowledge index as a block of its own (TU.4 lanes B1 and B1.1, ADR-052): its rebuild, its status, and
the refresh that keeps it in step with its sources without anyone thinking about it.

What is indexed and how is `app/retrieval/knowledge.py`; this module runs it, records it, publishes it live:

- `POST /console/knowledge/run`: 202 with the run id at once; the rebuild runs in the background like the
  other actions (`GraphRunner`), traced at `GET /runs/{id}/trace` with three steps, named like the graphs'
  nodes (verb + object, ARCHITECTURE §4): `read_sections` (the pages, cut into sections), `embed_sections`
  (only the new and changed ones, by the configured embedder) and `save_sections` (one transaction).
  Recorded as graph `knowledge`, its counts in `stats`. Refused (409) while any run of this API process goes
  on: the console runs one action at a time, and the embedder is the one analysis uses. The model server
  off, `embed_sections` fails, the run is closed with its error and the table is left as it was (ADR-055).
- `GET /console/knowledge/run`: the last rebuild of this process and whether it still runs (`RunStatus`).
- `GET /console/knowledge/status`: the index against its sources now (`read_state`: the pages read and cut,
  their hashes compared with the table's; no model, no vector read) and the last rebuild in the `run` table,
  whichever process ran it. The console's Knowledge card reads it.

**Start-up refresh** (`start_refresh`, from `main.lifespan`, when `KNOWLEDGE_REFRESH_ON_START` is on, as in
the stack): a background task reads the state and, only if a section is stale, missing or orphan, starts the
same rebuild through the same runner (a `knowledge` run, followed live by the console). Nothing changed: no
run, no model loaded. Never awaited by start-up or health; a missing table (before `make migrate`), missing
sources or a database down are logged and skipped. No file watcher, no service: a docs edit is picked up at
the next start, or by the console's button.

The check (stale, missing and orphan rows) is the console's « Knowledge index » check (`console/checks.py`).

`python -m app.console.knowledge index|check` (`make knowledge-index`, `make knowledge-check`) runs the same
code from the container; `index` is recorded as a run too, so the console shows it as the last rebuild.
"""

import argparse
import asyncio
import logging
import sys
import time
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.console.graphs import RunView
from app.console.seed import RunLog, SqlRunLog, get_run_log
from app.core.checks import render
from app.core.embeddings import Embedder, Vector, get_embedder
from app.core.settings import Settings, get_settings
from app.db.models import Run
from app.db.session import dispose_engine, get_sessionmaker
from app.retrieval.chunking import Chunk
from app.retrieval.knowledge import (
    ChunkStore,
    IndexPlan,
    IndexState,
    Key,
    KnowledgeSourceError,
    SqlChunkStore,
    build_chunks,
    embed_chunks,
    knowledge_check,
    plan_index,
    read_pages,
    read_state,
)
from app.retrieval.knowledge_search import SqlChunkQueries
from app.runtime.graph_runs import (
    GraphRunner,
    OnStarted,
    RunStatus,
    Started,
    busy_graph,
    get_analysis_runner,
    get_ingest_runner,
    get_knowledge_runner,
    get_prioritize_runner,
    get_reset_runner,
    get_seed_runner,
    get_trace_hub,
    pipeline_runners,
)
from app.runtime.trace import TraceHub

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/console", tags=["console"])

RUN_NAME = "knowledge"  # the `run` row's graph, and the trace's
# The steps of `run_index`, in order, named like the graphs' nodes: the console's KNOWLEDGE_NODES
# mirrors them.
NODES = ("read_sections", "embed_sections", "save_sections")


class KnowledgeReport(BaseModel):
    """The `done` event's report; the run row keeps the same (without `run_id`)."""

    run_id: int
    pages: int
    chunks: int
    added: int  # new sections: embedded and inserted
    updated: int  # changed sections (embedded again) and moved ones (rewritten, vector kept)
    removed: int  # rows whose section is gone
    unchanged: int
    embedded: int  # vectors computed in this run
    seconds: float


async def run_index(
    repo_dir: Path,
    store: ChunkStore,
    embedder: Callable[[], Embedder],
    log: RunLog,
    hub: TraceHub | None = None,
    on_started: OnStarted | None = None,
) -> KnowledgeReport:
    """read_sections → embed_sections → save_sections; recorded in the `run` table and, from the API,
    published live."""
    run_id = await log.start(RUN_NAME)
    if hub is not None:
        hub.open(run_id)
        await hub.publish(run_id, {"type": "run", "run_id": run_id, "graph": RUN_NAME})
    if on_started is not None:
        on_started(run_id)
    started = time.perf_counter()
    steps: list[dict[str, object]] = []

    async def step[T](
        node: str, work: Callable[[], Awaitable[T]], counts: Callable[[T], dict[str, int]]
    ) -> T:
        if hub is not None:
            await hub.publish(run_id, {"type": "node_start", "node": node})
        began = time.perf_counter()
        try:
            result = await work()
        except Exception:
            steps.append(recorded_step(node, began, error=True))
            raise
        steps.append(recorded_step(node, began))
        if hub is not None:
            seconds = steps[-1]["seconds"]
            await hub.publish(
                run_id, {"type": "node_end", "node": node, "seconds": seconds, "counts": counts(result)}
            )
        return result

    async def read_sections() -> tuple[int, list[Chunk], IndexPlan]:
        pages = await asyncio.to_thread(read_pages, repo_dir)
        chunks = build_chunks(pages)
        return len(pages), chunks, plan_index(chunks, await store.stored())

    async def embed_sections(plan: IndexPlan) -> dict[Key, Vector]:
        if not plan.to_embed:  # nothing new or changed: the model is not even loaded
            return {}
        return await asyncio.to_thread(lambda: embed_chunks(plan.to_embed, embedder()))

    async def save_sections(plan: IndexPlan, vectors: dict[Key, Vector]) -> None:
        await store.write(plan, vectors)

    try:
        pages, chunks, plan = await step(
            "read_sections",
            read_sections,
            lambda r: {"pages": r[0], "chunks": len(r[1]), "to_embed": len(r[2].to_embed)},
        )
        vectors = await step("embed_sections", lambda: embed_sections(plan), lambda v: {"embedded": len(v)})
        await step(
            "save_sections",
            lambda: save_sections(plan, vectors),
            lambda _: {"added": len(plan.add), "updated": plan.stale, "removed": len(plan.remove)},
        )
    # A source unreadable, the model missing, the database down: the follower first, then the row.
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        if hub is not None:
            await hub.publish(run_id, {"type": "error", "detail": error}, last=True)
        await log.finish(run_id, {"error": error, "steps": steps})
        raise
    report = KnowledgeReport(
        run_id=run_id,
        pages=pages,
        chunks=len(chunks),
        added=len(plan.add),
        updated=plan.stale,
        removed=len(plan.remove),
        unchanged=plan.unchanged,
        embedded=len(vectors),
        seconds=round(time.perf_counter() - started, 2),
    )
    await log.finish(run_id, report.model_dump(mode="json", exclude={"run_id"}) | {"steps": steps})
    if hub is not None:
        await hub.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


def recorded_step(node: str, began: float, *, error: bool = False) -> dict[str, object]:
    """One step in the step recorder's shape (`runtime/recorder.py`): the runs table reads it."""
    seconds = round(time.perf_counter() - began, 3)
    return {"node": node, "runs": 1, "seconds": seconds, "llm_calls": 0, "errors": int(error)}


@dataclass(frozen=True)
class Indexer:
    """What a rebuild needs, in one place for the button, the start-up refresh and (B4) the analysis: the
    sources, the table, the model (loaded only when something is to embed), the run log, the live trace."""

    repo_dir: Path
    store: ChunkStore
    embedder: Callable[[], Embedder]
    log: RunLog
    hub: TraceHub | None = None  # None from the command line: no live view

    async def state(self) -> IndexState:
        return await read_state(self.repo_dir, self.store)

    async def run(self, on_started: OnStarted | None = None) -> KnowledgeReport:
        return await run_index(self.repo_dir, self.store, self.embedder, self.log, self.hub, on_started)


# ── Status: the index against its sources, and its last rebuild ─────────────────────────────────────


class KnowledgeStatus(BaseModel):
    """`up_to_date`: every section in step with its source; `stale`: a rebuild has work (`index` says how
    much); `unavailable`: the state could not be read (`detail` says why: sources not mounted, table not
    migrated, database down). `last`: the newest `knowledge` run, whoever started it (the console, `make
    knowledge-index`, a start-up), in the runs table's shape: the runs list may have pushed it out."""

    state: Literal["up_to_date", "stale", "unavailable"]
    index: IndexState | None
    detail: str | None
    last: RunView | None


class Rebuilds(Protocol):
    async def last(self) -> RunView | None: ...


class SqlRebuilds:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def last(self) -> RunView | None:
        query = select(Run).where(Run.graph == RUN_NAME).order_by(Run.id.desc()).limit(1)
        async with self._sessions() as session:
            run = await session.scalar(query)
        return None if run is None else RunView.of(run)


# What makes the state unreadable without being a bug of ours: a source missing or refused, a page the chunker
# refuses, a file unreadable, the table not migrated yet or the database down.
UNAVAILABLE = (KnowledgeSourceError, ValueError, OSError, SQLAlchemyError)


def reason(error: BaseException) -> str:
    """One line for a person: the error's kind and its first line (a SQL error goes on with the statement)."""
    first = (str(error).splitlines() or [""])[0]
    return f"{type(error).__name__}: {first}"[:300]


async def read_status(repo_dir: Path, store: ChunkStore, rebuilds: Rebuilds) -> KnowledgeStatus:
    """What the console's Knowledge card shows. Sources refused but the database up: the last rebuild still
    shows (often the failed one, with its error)."""
    last: RunView | None = None
    try:
        last = await rebuilds.last()
        state = await read_state(repo_dir, store)
    except UNAVAILABLE as e:
        return KnowledgeStatus(state="unavailable", index=None, detail=reason(e), last=last)
    return KnowledgeStatus(
        state="up_to_date" if state.up_to_date else "stale", index=state, detail=None, last=last
    )


# ── Freshness: a rebuild when the sources moved, never one for nothing ──────────────────────────────


async def refresh_if_stale(
    indexer: Indexer, runner: GraphRunner, runners: Iterable[GraphRunner]
) -> int | None:
    """Starts a rebuild in the background when the index is behind its sources: its run id, or None.

    The one freshness path besides the console's button: API start-up calls it (`start_refresh`), and B4 (the
    analysis reading the index) will call it before an Analysis, then wait for the run, so René never reads a
    stale section. Nothing changed: no run, no model loaded. Another run going on: skipped, as the button
    would be refused (409); the console's status shows what is left. No await between the busy check and the
    launch, so a click cannot slip in between.
    """
    state = await indexer.state()
    if state.up_to_date:
        return None
    if busy := busy_graph(runners):
        logger.info(
            "knowledge index: %d sections behind, a %s run is going on: not refreshed", _behind(state), busy
        )
        return None
    return await runner.launch(indexer.run)


def _behind(state: IndexState) -> int:
    return state.stale + state.missing + state.orphan


async def refresh_quietly(
    indexer: Indexer, runner: GraphRunner, runners: Iterable[GraphRunner]
) -> int | None:
    """`refresh_if_stale` that never raises: at start-up, an index out of reach must not stop the API."""
    try:
        run_id = await refresh_if_stale(indexer, runner, runners)
    except Exception as e:  # the API serves anyway; the console's status says what is wrong
        logger.warning("knowledge index: start-up refresh skipped (%s)", reason(e))
        return None
    if run_id is None:
        logger.info("knowledge index: in step with its sources at start-up")
    else:
        logger.info("knowledge index: behind its sources at start-up, refreshing as run #%d", run_id)
    return run_id


def start_refresh(settings: Settings) -> asyncio.Task[int | None] | None:
    """At API start-up, when `KNOWLEDGE_REFRESH_ON_START` is on: the refresh as a background task, which
    start-up and health never wait for. None when off (`make test`, a bare `uvicorn`)."""
    if not settings.knowledge_refresh_on_start:
        return None
    indexer = Indexer(settings.repo_dir, get_chunk_store(), get_embedder, get_run_log(), get_trace_hub())
    return asyncio.create_task(refresh_quietly(indexer, get_knowledge_runner(), pipeline_runners()))


# ── Routes ──────────────────────────────────────────────────────────────────────────────────────────


def get_chunk_store() -> ChunkStore:
    return SqlChunkStore(get_sessionmaker())


def get_knowledge_embedder() -> Callable[[], Embedder]:
    """The process-wide model, loaded on the first rebuild that has something to embed."""
    return get_embedder


def get_rebuilds() -> Rebuilds:
    return SqlRebuilds(get_sessionmaker())


Runner = Annotated[GraphRunner, Depends(get_knowledge_runner)]
Store = Annotated[ChunkStore, Depends(get_chunk_store)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


@router.post("/knowledge/run", status_code=202)
async def knowledge_run(
    store: Store,
    embedder: Annotated[Callable[[], Embedder], Depends(get_knowledge_embedder)],
    settings: SettingsDep,
    log: Annotated[RunLog, Depends(get_run_log)],
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Runner,
    seed: Annotated[GraphRunner, Depends(get_seed_runner)],
    ingest: Annotated[GraphRunner, Depends(get_ingest_runner)],
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
) -> Started:
    """Starts the rebuild; follow it at `GET /runs/{run_id}/trace`, whose `done` event holds the counts."""
    if busy := busy_graph((runner, seed, ingest, analysis, prioritize, reset)):
        raise HTTPException(status_code=409, detail=f"a {busy} run is going on: rebuild once it is done")
    indexer = Indexer(settings.repo_dir, store, embedder, log, hub)
    return Started(run_id=await runner.launch(indexer.run))


@router.get("/knowledge/run")
async def knowledge_run_status(runner: Runner) -> RunStatus:
    """The last rebuild this API process started and whether it still runs (like `GET /console/reset/run`)."""
    return runner.status()


@router.get("/knowledge/status")
async def knowledge_status(
    store: Store, settings: SettingsDep, rebuilds: Annotated[Rebuilds, Depends(get_rebuilds)]
) -> KnowledgeStatus:
    """The index against its sources now, and its last rebuild: cheap enough to poll (no model is loaded)."""
    return await read_status(settings.repo_dir, store, rebuilds)


# ── `python -m app.console.knowledge index|check` (make knowledge-index, make knowledge-check) ──────


async def _main(command: str) -> int:
    settings = get_settings()
    sessions = get_sessionmaker()
    try:
        if command == "check":
            return render(
                await knowledge_check(settings.repo_dir, SqlChunkStore(sessions), SqlChunkQueries(sessions))
            )
        report = await run_index(
            settings.repo_dir, SqlChunkStore(sessions), get_embedder, SqlRunLog(sessions)
        )
    finally:
        await dispose_engine()
    print(
        f"knowledge #{report.run_id}: {report.pages} pages, {report.chunks} chunks; added {report.added}, "
        f"updated {report.updated}, removed {report.removed}, unchanged {report.unchanged}; "
        f"{report.embedded} embedded in {report.seconds:.1f} s"
    )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="The knowledge index of the wiki and the docs site (ADR-052)."
    )
    parser.add_argument("command", choices=("index", "check"))
    sys.exit(asyncio.run(_main(parser.parse_args().command)))
