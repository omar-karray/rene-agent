"""What every analysis stage talks to, injected (`AnalysisContext`): the real clients in the API, fakes in the
tests (hard rule 7), as `AnalyzeContext` did for v1. One context for the three stages: LangGraph hands the
parent run's context to each stage's graph, so a stage reads only the fields it needs.

`live_context` builds the live one: the active provider, the configured embedder (the self-hosted model server
or in process, never a cloud API, rule 12), Postgres, the Plane backlog, the canon's modules, the demo clock,
and the knowledge service the grounding stage reads the wiki through (the one René's chat searches, ADR-059).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.grounding.retrieve import GROUND_FLOOR, GROUND_K
from app.analysis.grounding.store import GroundingStore, SqlGroundingStore
from app.analysis.reading.store import ReadingStore, SqlReadingStore
from app.analysis.requests.match import Backlog, PlaneBacklog
from app.analysis.requests.store import RequestStore, SqlRequestStore
from app.analysis.themes.store import SqlThemeStore, ThemeStore
from app.core.clock import now
from app.core.embeddings import Embedder, get_embedder
from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.db import runs
from app.db.session import get_sessionmaker
from app.retrieval.knowledge_search import KnowledgeSearch, SqlChunkQueries
from app.runtime.calls import CallSink, SqlCallSink
from app.runtime.outcome import OutcomeSource, SqlOutcomeSource
from app.runtime.work import NULL_WORK, SqlWorkSink, WorkLog, WorkSink
from app.seed.world import Module, load_world

RUN_GRAPH = "analyze"  # the `run` row's graph: the console, provenance and the call log read this name

# Feedback read, embedded and saved per turn of the reading loop: a crash loses at most this much work (~1 min
# of the local model at ~2 s per item).
CHUNK_SIZE = 25


class RunStore(Protocol):
    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


class SqlRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], graph: str = RUN_GRAPH) -> None:
        """`graph`: the name its `run` rows carry (`analyze`, or the guided analysis's own)."""
        self._sessions = sessions
        self._graph = graph

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, self._graph, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)


@dataclass(frozen=True)
class AnalysisContext:
    router: LLMRouter
    embedder: Embedder
    runs: RunStore
    readings: ReadingStore  # lane R
    backlog: Backlog  # the live Plane work items: comments' parent titles (R), backlog matching (Q)
    modules: Sequence[Module]  # the product canon (`seed/world/product.yaml`)
    clock: Callable[[], datetime]  # the demo clock (`DEMO_NOW`, rule 13)
    groundings: GroundingStore | None = None  # lane G: the needs to ground, the verdicts saved
    knowledge: KnowledgeSearch | None = None  # lane G: the wiki, searched as René's `search_wiki` searches it
    ground_k: int = GROUND_K  # sections retrieved per need (`grounding/retrieve.py`)
    ground_floor: float = GROUND_FLOOR  # below this best similarity, code decides with no model call
    requests: RequestStore | None = None  # lane Q; None until its stage is built
    themes: ThemeStore | None = None  # lane T: the unthemed requests, the themes saved (ADR-069)
    calls: CallSink | None = None  # the LLM call log (TC.4); None: calls are not kept (tests)
    outcome: OutcomeSource | None = None  # the end-of-run summary (TC.9); None: none kept (tests)
    works: WorkSink | None = None  # where runs' work logs go (ADR-126); None: no log kept (tests)
    run_id: int = 0  # set by the run before the graph starts (needs record the run that read them)
    work: WorkLog = NULL_WORK  # set by the run with its id: what each step does to each object (ADR-126)
    chunk_size: int = CHUNK_SIZE
    log_call: Callable[[str], None] = field(default=lambda line: None)

    @property
    def module_keys(self) -> frozenset[str]:
        return frozenset(m.id for m in self.modules)


def live_context(settings: Settings, router: LLMRouter, log_call: Callable[[str], None]) -> AnalysisContext:
    """The live dependencies (the API's `POST /analysis/run`, `python -m app.analysis.graphs.*`)."""
    world = load_world(settings.repo_dir / "seed" / "world")
    sessions = get_sessionmaker()

    def clock() -> datetime:
        return now(settings)

    return AnalysisContext(
        router=router,
        embedder=get_embedder(),
        runs=SqlRunStore(sessions),
        readings=SqlReadingStore(sessions),
        requests=SqlRequestStore(sessions),
        themes=SqlThemeStore(sessions),
        backlog=PlaneBacklog(settings),
        modules=world.modules,
        clock=clock,
        groundings=SqlGroundingStore(sessions),
        knowledge=KnowledgeSearch(SqlChunkQueries(sessions), get_embedder, settings, clock),
        calls=SqlCallSink(sessions),
        outcome=SqlOutcomeSource(sessions, world.strategy.triage, clock),
        works=SqlWorkSink(sessions),
        log_call=log_call,
    )
