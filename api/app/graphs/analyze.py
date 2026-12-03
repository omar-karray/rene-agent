"""The `analyze` graph, first slice (T4.2, ARCHITECTURE §4.2): feedback → insights, vectors, named themes.

                                 ┌──────── more to read ────────┐
                                 ▼                              │
    START ─ load_unprocessed ─ extract ─ embed ─────────────────┴─ cluster ─ name_themes ─ save_themes ─ END
                                                 └─ END   (the provider stopped: nothing to name with)

- `extract` is T4.1's node (`analyze_extract`) on the next `CHUNK_SIZE` unread items; `embed` writes their
  insights back to the `feedback` rows with their vectors, then the loop takes the next chunk. An item is read
  by the model once (`processed_at`), and a crash loses one chunk at most. An item the model failed twice
  stays unprocessed and the next run retries it.
- `embed` is in-process (hard rule 12): a feedback's vector combines its text and its need, see
  `feedback_vectors` for what and why.
- `cluster` is code only (`domain/clustering.py`): it groups the **residual**, i.e. processed feedback of the
  clustered kinds that no theme holds yet. On the first run that is everything; on a re-run with nothing new
  it is only what was too small to be a theme, which forms the same small groups again: no new theme, so the
  graph is idempotent. Assigning new items to existing themes first is T4.3 (ADR-022).
- `name_themes` asks the model for a label, a summary and the user problem per cluster (`analyze_themes`),
  `save_themes` writes each named theme and its member links in one transaction (evidence, hard rule 5).

Trends, feature-request matching and the `/analysis/run` endpoint come in T4.3, T4.4 and T4.5. Dependencies
come in the run's context (`AnalyzeContext`), as in ingest: tests run the same graph on fakes, offline.
`python -m app.graphs.analyze` (`make analyze`) calls `run_analyze`.
"""

import asyncio
import logging
import operator
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Annotated, TypedDict, cast

import numpy as np
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from app.core.clock import now
from app.core.embeddings import Embedder, Vector, get_embedder
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.clustering import (
    DISTANCE_THRESHOLD,
    MIN_SIZE,
    REPRESENTATIVES,
    Clustering,
    centroid,
    cluster,
    representatives,
)
from app.domain.insight import FeedbackInsight
from app.domain.vocabulary import FeedbackKind
from app.graphs.analyze_extract import Extraction, FeedbackItem, extract_insights
from app.graphs.analyze_store import AnalyzeStore, NewTheme, Point, Processed, SqlAnalyzeStore
from app.graphs.analyze_themes import Naming, name_clusters
from app.graphs.calls import CallLog, CallSink, SqlCallSink
from app.graphs.recorder import StepRecorder
from app.graphs.trace import TraceHandler, TraceHub
from app.seed.world import Module, load_world

# Kinds that form themes (measured in T4.2, journal): needs and problems. Questions, praise and the churn
# threat are read and stored like the rest, but clustering them only adds noise themes (a how-to question
# about the Gantt is not the Gantt export request), and a churn threat is surfaced on its own, not averaged.
THEME_KINDS: tuple[FeedbackKind, ...] = ("feature_request", "bug", "ux")

# Items read, embedded and saved per turn of the extract → embed loop: a crash loses at most this much work
# (~1 min of the local model at ~2 s per item), and 273 items take 11 short transactions.
CHUNK_SIZE = 25
# The loop takes two graph steps per chunk; LangGraph's default limit (25 steps) would stop a run after ~10
# chunks. This one allows ~12 000 items in one run.
RECURSION_LIMIT = 1_000


def need_text(insight: FeedbackInsight) -> str:
    """What the model read as the need: the requested capabilities, else the verbatim key quote."""
    return "; ".join(insight.feature_requests) or insight.key_quote


def feedback_vectors(
    embedder: Embedder, items: Sequence[FeedbackItem], insights: Sequence[FeedbackInsight]
) -> list[Vector]:
    """A feedback's vector is the mean direction of two embeddings: its full text, and its need (`need_text`).

    Measured in T4.2 (journal, ADR-032) on the 273 dataset items: the full text alone splits themes (the
    context around the request, a robot fleet or a building site, weighs as much as the request), the need
    alone merges different themes phrased alike; their mean recovers all 11 themes. Both embeddings are
    in-process (hard rule 12); the need costs ~0.1 s more per item.
    """
    texts = embedder.embed([i.text for i in items])
    needs = embedder.embed([need_text(i) for i in insights])
    return [centroid(np.array([t, n])).tolist() for t, n in zip(texts, needs, strict=True)]


# ── State, context, report ──────────────────────────────────────────────────────────────────────────


def add_counts(left: dict[str, int], right: dict[str, int]) -> dict[str, int]:
    """State reducer: kind counts summed over the chunks."""
    return dict(Counter(left) + Counter(right))


class AnalyzeState(TypedDict, total=False):
    pending: list[FeedbackItem]  # load_unprocessed: every unread item
    cursor: int  # extract: how many of `pending` have been sent to the model
    chunk: Extraction  # extract: the current chunk's result, saved by `embed`
    extracted: Annotated[int, operator.add]  # embed, summed over chunks
    extract_failed: Annotated[int, operator.add]
    kinds: Annotated[dict[str, int], add_counts]
    stopped: str | None  # the provider became unreachable
    points: list[Point]  # cluster: the residual it grouped
    clustering: Clustering  # cluster
    naming: Naming  # name_themes
    theme_ids: list[int]  # save_themes


@dataclass(frozen=True)
class AnalyzeContext:
    """Everything a run talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    embedder: Embedder
    store: AnalyzeStore
    modules: Sequence[Module]  # the product catalogue extraction reads (the canon)
    clock: Callable[[], datetime]  # the demo clock (`DEMO_NOW`)
    calls: CallSink | None = None  # the LLM call log (TC.4); None: calls are not kept (tests)
    run_id: int = 0  # set by `run_analyze` before the graph starts (themes record the run that made them)
    threshold: float = DISTANCE_THRESHOLD
    min_size: int = MIN_SIZE
    chunk_size: int = CHUNK_SIZE
    theme_kinds: tuple[FeedbackKind, ...] = THEME_KINDS
    log_call: Callable[[str], None] = field(default=lambda line: None)


Context = Runtime[AnalyzeContext]


class AnalyzeReport(BaseModel):
    run_id: int
    provider: str
    model: str
    pending: int  # rows not yet analysed when the run started
    extracted: int
    extract_failed: int
    clustered: int  # residual items grouped this run
    clusters: int  # groups of at least `min_size`
    residual: int  # items left in no group
    themes: list[int]  # ids of the themes created
    naming_failed: int
    stopped: str | None = None
    seconds: float


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def load_unprocessed(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    return {"pending": await runtime.context.store.unprocessed(), "cursor": 0}


async def extract(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """The next chunk of unread items, through T4.1's extraction."""
    ctx = runtime.context
    cursor = state.get("cursor", 0)
    chunk = state.get("pending", [])[cursor : cursor + ctx.chunk_size]
    extraction = await extract_insights(
        ctx.router,
        chunk,
        modules=ctx.modules,
        on_call=lambda c: ctx.log_call(
            f"extract {','.join(c.ids)} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
        ),
    )
    return {"chunk": extraction, "cursor": cursor + len(chunk)}


async def embed(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """Vectors for the items just extracted (CPU-bound, off the event loop), saved with their insights."""
    ctx = runtime.context
    extraction = state["chunk"]
    items = [i for i in state.get("pending", []) if i.id in extraction.insights]
    insights = [extraction.insights[i.id] for i in items]
    vectors = await asyncio.to_thread(feedback_vectors, ctx.embedder, items, insights) if items else []
    rows = [
        Processed(id=i.id, insight=insight, embedding=v, embedding_model=ctx.embedder.model)
        for i, insight, v in zip(items, insights, vectors, strict=True)
    ]
    await ctx.store.save_insights(rows, ctx.clock())
    return {
        "extracted": len(rows),
        "extract_failed": len(extraction.failed),
        "kinds": dict(Counter(i.kind for i in insights)),
        "stopped": extraction.stopped,
    }


def after_embed(state: AnalyzeState) -> str:
    """Next chunk while items remain; an unreachable provider stops the run once the finished work is saved
    (naming would fail too)."""
    if state.get("stopped"):
        return END
    return "extract" if state.get("cursor", 0) < len(state.get("pending", [])) else "cluster"


async def cluster_residual(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    ctx = runtime.context
    points = await ctx.store.residual(ctx.theme_kinds)
    clustering = cluster(
        [p.item.id for p in points],
        [p.vector for p in points],
        threshold=ctx.threshold,
        min_size=ctx.min_size,
    )
    return {"points": points, "clustering": clustering}


async def name_themes(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """Each cluster is shown to the model through its representatives (closest to the centroid, unflagged)."""
    ctx = runtime.context
    by_id = {p.item.id: p for p in state.get("points", [])}
    shown: list[tuple[str, list[FeedbackItem]]] = []
    for c in state["clustering"].clusters:
        candidates = [by_id[i] for i in c.ids if not by_id[i].suspicious]
        picked = representatives(
            [p.item.id for p in candidates], [p.vector for p in candidates], c.centroid, REPRESENTATIVES
        )
        shown.append((c.ids[0], [by_id[i].item for i in picked]))
    naming = await name_clusters(
        ctx.router,
        [(key, items) for key, items in shown if items],  # a cluster of flagged items only is left unnamed
        taken_labels=await ctx.store.theme_labels(),
        on_call=lambda c: ctx.log_call(f"name {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"),
    )
    return {"naming": naming}


async def save_themes(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    ctx = runtime.context
    names = state["naming"].names
    themes = [
        NewTheme(
            label=names[c.ids[0]].label,
            summary=names[c.ids[0]].summary,
            user_problem=names[c.ids[0]].user_problem,
            centroid=c.centroid,
            member_ids=c.ids,
        )
        for c in state["clustering"].clusters
        if c.ids[0] in names
    ]
    return {"theme_ids": await ctx.store.save_themes(themes, ctx.run_id)}


# ── Graph and run ───────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[AnalyzeState, AnalyzeContext, AnalyzeState, AnalyzeState]:
    graph = StateGraph(AnalyzeState, context_schema=AnalyzeContext)
    graph.add_node("load_unprocessed", load_unprocessed)
    graph.add_node("extract", extract)
    graph.add_node("embed", embed)
    graph.add_node("cluster", cluster_residual)
    graph.add_node("name_themes", name_themes)
    graph.add_node("save_themes", save_themes)
    graph.add_edge(START, "load_unprocessed")
    graph.add_edge("load_unprocessed", "extract")
    graph.add_edge("extract", "embed")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("embed", after_embed, ["extract", "cluster", END])
    graph.add_edge("cluster", "name_themes")
    graph.add_edge("name_themes", "save_themes")
    graph.add_edge("save_themes", END)
    return graph


GRAPH = build_graph().compile(name="analyze")


def report_of(run_id: int, provider: str, model: str, state: AnalyzeState, seconds: float) -> AnalyzeReport:
    clustering = state.get("clustering")
    naming = state.get("naming")
    return AnalyzeReport(
        run_id=run_id,
        provider=provider,
        model=model,
        pending=len(state.get("pending", [])),
        extracted=state.get("extracted", 0),
        extract_failed=state.get("extract_failed", 0),
        clustered=len(state.get("points", [])),
        clusters=len(clustering.clusters) if clustering else 0,
        residual=len(clustering.residual) if clustering else 0,
        themes=state.get("theme_ids", []),
        naming_failed=len(naming.failed) if naming else 0,
        stopped=state.get("stopped") or (naming.stopped if naming else None),
        seconds=round(seconds, 2),
    )


async def run_analyze(
    context: AnalyzeContext,
    *,
    trace: TraceHub | None = None,
    on_started: Callable[[int], None] | None = None,
) -> AnalyzeReport:
    """One analyze run, recorded in the `run` table with the provider and model that read the feedback.

    `trace`: publish the run live (TT.8, the API's `/runs/{id}/trace`); `on_started`: told the run id as soon
    as the row exists, before any work (the API answers `POST /analysis/run` with it). A run that crashes is
    still closed, with its error in `stats`, and its trace ends: nothing waits on a dead run.
    """
    router = context.router
    provider = router.active
    model = router.configs[provider].model if provider != "replay" else "replay"
    run_id = await context.store.start_run(context.clock(), provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    if trace is not None:
        trace.open(run_id)
        callbacks.append(TraceHandler(run_id, trace))
        await trace.publish(run_id, {"type": "run", "run_id": run_id, "graph": "analyze", "model": model})
    if on_started is not None:
        on_started(run_id)
    started = time.perf_counter()
    config: RunnableConfig = {"recursion_limit": RECURSION_LIMIT, "callbacks": callbacks}

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        state = cast(AnalyzeState, await GRAPH.ainvoke({}, config, context=replace(context, run_id=run_id)))
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.store.finish_run(run_id, context.clock(), {"error": error, "steps": steps()})
        if trace is not None:
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        raise
    report = report_of(run_id, provider, model, state, time.perf_counter() - started)
    stats = report.model_dump(mode="json", exclude={"run_id", "provider", "model"}) | {
        "kinds": state.get("kinds", {}),
        "steps": steps(),
    }
    await context.store.finish_run(run_id, context.clock(), stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


def analyze_context(settings: Settings, router: LLMRouter, log_call: Callable[[str], None]) -> AnalyzeContext:
    """The live dependencies: the active provider, the in-process embedder, Postgres, the canon's modules."""
    return AnalyzeContext(
        router=router,
        embedder=get_embedder(),
        store=SqlAnalyzeStore(get_sessionmaker()),
        modules=load_world(settings.repo_dir / "seed" / "world").modules,
        clock=lambda: now(settings),
        calls=SqlCallSink(get_sessionmaker()),
        log_call=log_call,
    )


# ── `python -m app.graphs.analyze` (make analyze) ───────────────────────────────────────────────────


async def _main() -> int:
    settings = get_settings()
    try:
        context = analyze_context(settings, LLMRouter(), lambda line: print(line, flush=True))
        report = await run_analyze(context)
    finally:
        await dispose_engine()
    print(report.model_dump_json(indent=2))
    return 1 if report.stopped else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    sys.exit(asyncio.run(_main()))
