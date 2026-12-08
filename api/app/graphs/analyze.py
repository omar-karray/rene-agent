"""The `analyze` graph (T4.2, T4.4, ARCHITECTURE §4.2): feedback → insights, vectors, named themes,
requests matched to the backlog.

    START ─ load_unread_feedback ─ read_feedback ─ embed_feedback ─┬─ read_feedback   (more to read)
                                                                   ├─ END   (the provider stopped)
                                                                   └─ assign_to_themes ─ group_new_themes ─┐
    ┌──────────────────────────────────────────────────────────────────────────────────────────────────────┘
    └─ name_themes ─ save_themes ─┬─ END   (naming stopped)
                                  └─ plan_requests ─ match_to_backlog ─┬─ END   (the provider stopped)
                                                                       └─ write_requests ─ save_requests ─ END

Every step is named verb + object in the product's words, the node and its function alike (ARCHITECTURE §4).

- `read_feedback` is T4.1's node (`analyze_extract`) on the next `CHUNK_SIZE` unread items; `embed_feedback`
  writes their insights back to the `feedback` rows, then gives a vector to every read row without one, then
  the loop takes the next chunk. An item is read by the model once (`processed_at`), and a crash loses one
  chunk at most. An item the model failed twice stays unprocessed and the next run retries it.
- `embed_feedback` asks the configured embedder (the self-hosted model server, or in process: never a cloud
  API, hard rule 12, ADR-055): a feedback's vector combines its text and its need (`analyze_embed`). The
  server off: the readings are kept without vectors and the run stops before grouping (`stopped`); the next
  run's first `embed_feedback` embeds them. Stored vectors from another runtime: it refuses, and the run stops
  with the command that re-embeds them (`make embeddings-reembed`).
- `assign_to_themes` is code only (T4.3, ADR-022, ADR-041, `clustering.assign`): a residual item, or a group
  of new items as a whole, joins the existing theme clustering would have merged it into (average distance to
  its members within the threshold), so themes keep their identity as feedback arrives. The theme's label is
  never rewritten; its stored centroid is recomputed.
- `group_new_themes` is code only (`domain/clustering.py`): it groups the **residual**, i.e. processed
  feedback of the clustered kinds that no theme holds yet. On the first run that is everything; on a re-run
  with nothing new it is only what was too small to be a theme and too far from every theme, which forms the
  same small groups again: no new theme, so the graph is idempotent.
- `name_themes` asks the model for a label, a summary and the user problem per cluster (`analyze_themes`),
  `save_themes` writes each named theme and its member links in one transaction (evidence, hard rule 5).

Requests (T4.4, TU.8, ADR-037, ADR-051), after the themes:
- `plan_requests` is code only (`domain/requests.py`): up to two requests per theme, its feature asks and,
  from `bug_min_accounts` distinct accounts (`strategy.yaml` `triage:`), its bug reports apart (a theme of
  bugs only is a bug request); one per group of residual items that name a need (the single sales e-mail
  about Teams, signal #8), a near-duplicate joining the feature request it repeats; a theme that has its
  requests only adds its new members to them.
- `match_to_backlog` shortlists the live Plane work items by code (evidence centroid vs titles, top 3 above
  0.60) and asks the model which one, if any, is the same need (`request_match`).
- `write_requests` first folds a residual request matched to an item another request holds into that one
  (code), then asks the model for each remaining request's title and description (`request_write`).
- `save_requests` writes requests, evidence (with the extraction's verbatim quote) and backlog checks in one
  transaction (`request_store`). A re-run with nothing new plans nothing and calls no model.

Trends are computed when themes are read (`domain/trends.py`, `GET /themes`), not here: they follow the
demo clock. When the run ends, its outcome (themes, requests by kind, bugs by severity, feedback in no
theme, what it cost) is kept in its stats for the console's « compared with the previous run »
(`graphs/outcome.py`, TC.9). Dependencies come in the run's context
(`AnalyzeContext`), as in ingest: tests run the same graph on fakes, offline.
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

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from app.core.clock import now
from app.core.embeddings import Embedder, EmbeddingError, get_embedder
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.clustering import (
    DISTANCE_THRESHOLD,
    MIN_SIZE,
    REPRESENTATIVES,
    Clustering,
    assign,
    cluster,
    representatives,
)
from app.domain.requests import (
    BUG_MIN_ACCOUNTS,
    Draft,
    Gathering,
    Voice,
    combine,
    fold_by_backlog,
    gather,
)
from app.domain.vocabulary import FeedbackKind
from app.graphs.analyze_embed import embed_missing
from app.graphs.analyze_extract import Extraction, FeedbackItem, extract_insights
from app.graphs.analyze_store import AnalyzeStore, NewTheme, Point, Processed, SqlAnalyzeStore
from app.graphs.analyze_themes import Naming, name_clusters
from app.graphs.call_numbers import CallNumbers
from app.graphs.calls import CallLog, CallSink, SqlCallSink
from app.graphs.outcome import OutcomeSource, SqlOutcomeSource, analysis_outcome
from app.graphs.prioritize_llm import CallReport
from app.graphs.recorder import StepRecorder
from app.graphs.request_match import (
    Backlog,
    BacklogMatch,
    BacklogUnavailable,
    DraftCheck,
    PlaneBacklog,
    draft_checks,
    match_needs,
    need_of,
    need_of_known,
)
from app.graphs.request_store import NewRequest, RequestSources, RequestStore, SqlRequestStore
from app.graphs.request_write import RequestText, write_texts
from app.graphs.trace import TraceHandler, TraceHub
from app.model_assignments import live_router
from app.seed.world import Module, load_world

# Kinds that form themes (measured in T4.2, journal): needs and problems. Questions, praise and the churn
# threat are read and stored like the rest, but clustering them only adds noise themes (a how-to question
# about the Gantt is not the Gantt export request), and a churn threat is surfaced on its own, not averaged.
THEME_KINDS: tuple[FeedbackKind, ...] = ("feature_request", "bug", "ux")

# Items read, embedded and saved per turn of the read_feedback → embed_feedback loop: a crash loses at
# most this much work (~1 min of the local model at ~2 s per item), and 273 items take 11 short transactions.
CHUNK_SIZE = 25
# The loop takes two graph steps per chunk; LangGraph's default limit (25 steps) would stop a run after ~10
# chunks. This one allows ~12 000 items in one run.
RECURSION_LIMIT = 1_000


# ── State, context, report ──────────────────────────────────────────────────────────────────────────


def add_counts(left: dict[str, int], right: dict[str, int]) -> dict[str, int]:
    """State reducer: kind counts summed over the chunks."""
    return dict(Counter(left) + Counter(right))


class AnalyzeState(TypedDict, total=False):
    pending: list[FeedbackItem]  # load_unread_feedback: every unread item
    cursor: int  # read_feedback: how many of `pending` have been sent to the model
    chunk: Extraction  # read_feedback: the current chunk's result, saved by `embed_feedback`
    extracted: Annotated[int, operator.add]  # embed_feedback, summed over chunks
    embedded: Annotated[int, operator.add]  # embed_feedback: vectors added, a stopped run's leftovers too
    extract_failed: Annotated[int, operator.add]
    kinds: Annotated[dict[str, int], add_counts]
    stopped: str | None  # the provider or the embedder became unreachable
    joined: dict[int, list[str]]  # assign_to_themes: theme id → the feedback that joined it
    points: list[Point]  # group_new_themes: the residual it grouped
    clustering: Clustering  # group_new_themes
    naming: Naming  # name_themes
    theme_ids: list[int]  # save_themes
    sources: RequestSources  # plan_requests: themes, saved requests, residual items
    gathering: Gathering  # plan_requests: drafts and evidence to add
    matches: dict[str, BacklogMatch]  # match_to_backlog: draft key or `request-<id>` → its check
    match_failed: dict[str, str]
    backlog_error: str | None  # the backlog could not be read: requests are saved unchecked
    kept: list[Draft]  # write_requests: the drafts left once folded by backlog item
    folded: dict[int, tuple[Voice, ...]]  # write_requests: evidence a saved request takes over
    texts: dict[str, RequestText]  # write_requests
    write_failed: dict[str, str]
    request_ids: list[int]  # save_requests
    evidence_added: int  # save_requests: evidence rows added to saved requests


@dataclass(frozen=True)
class AnalyzeContext:
    """Everything a run talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    embedder: Embedder
    store: AnalyzeStore
    requests: RequestStore  # requests and evidence (T4.4)
    backlog: Backlog  # the live Plane work items requests are matched against
    modules: Sequence[Module]  # the product catalogue extraction reads (the canon)
    clock: Callable[[], datetime]  # the demo clock (`DEMO_NOW`)
    # The PO's policy (`strategy.yaml` `triage.bug_request_min_accounts`): a theme's bug reports make a bug
    # request of their own from this many accounts (TU.8). `analyze_context` reads the file.
    bug_min_accounts: int = BUG_MIN_ACCOUNTS
    calls: CallSink | None = None  # the LLM call log (TC.4); None: calls are not kept (tests)
    outcome: OutcomeSource | None = None  # the end-of-run summary (TC.9); None: none kept (tests)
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
    embedded: int = 0  # feedback given a vector this run (`analyze_embed.embed_missing`)
    joined: dict[int, int] = {}  # theme id → feedback that joined that existing theme this run
    clustered: int  # residual items grouped this run
    clusters: int  # groups of at least `min_size`
    residual: int  # items left in no group
    themes: list[int]  # ids of the themes created
    naming_failed: int
    requests: list[int] = []  # ids of the requests created
    evidence_added: int = 0  # evidence rows added to requests saved before
    matched: int = 0  # requests (new, or saved unchecked) judged the same need as a work item
    drafts: list[DraftCheck] = []  # each draft's backlog decision, before the fold (TR.2: the e2e scores it)
    match_failed: int = 0
    write_failed: int = 0
    backlog_error: str | None = None
    stopped: str | None = None
    seconds: float


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def load_unread_feedback(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    return {"pending": await runtime.context.store.unprocessed(), "cursor": 0}


async def read_feedback(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """The next chunk of unread items, through T4.1's extraction."""
    ctx = runtime.context
    cursor = state.get("cursor", 0)
    chunk = state.get("pending", [])[cursor : cursor + ctx.chunk_size]
    extraction = await extract_insights(
        ctx.router,
        chunk,
        modules=ctx.modules,
        on_call=lambda c: ctx.log_call(
            f"read_feedback {','.join(c.ids)} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
        ),
    )
    return {"chunk": extraction, "cursor": cursor + len(chunk)}


async def embed_feedback(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """The chunk's readings saved at once, then a vector for every read feedback without one
    (`analyze_embed.embed_missing`).

    The embedder failing does not lose the readings: they stay without vectors, and the run stops with the
    reason, before grouping (themes made without them would differ from themes made with them)."""
    ctx = runtime.context
    extraction = state["chunk"]
    items = [i for i in state.get("pending", []) if i.id in extraction.insights]
    insights = [extraction.insights[i.id] for i in items]
    readings = [Processed(id=i.id, insight=x) for i, x in zip(items, insights, strict=True)]
    await ctx.store.save_insights(readings, ctx.clock())
    stopped = extraction.stopped
    embedded = 0
    try:
        embedded = await embed_missing(ctx.store, ctx.embedder)
    except EmbeddingError as e:
        stopped = stopped or f"embeddings: {e}"
    return {
        "extracted": len(items),
        "embedded": embedded,
        "extract_failed": len(extraction.failed),
        "kinds": dict(Counter(i.kind for i in insights)),
        "stopped": stopped,
    }


def after_embed_feedback(state: AnalyzeState) -> str:
    """Next chunk while items remain; an unreachable provider or embedder stops the run once the finished work
    is saved (naming would fail too, or group without the items still to embed)."""
    if state.get("stopped"):
        return END
    return "read_feedback" if state.get("cursor", 0) < len(state.get("pending", [])) else "assign_to_themes"


async def assign_to_themes(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """The residual first joins the existing themes clustering would have merged it into (code only)."""
    ctx = runtime.context
    points = await ctx.store.residual(ctx.theme_kinds)
    themes = await ctx.store.theme_members()
    assignment = assign(
        [p.item.id for p in points],
        [p.vector for p in points],
        themes,
        threshold=ctx.threshold,
        min_size=ctx.min_size,
    )
    await ctx.store.join_themes(assignment.joins, assignment.centroids, ctx.run_id)
    return {"joined": {t: list(ids) for t, ids in assignment.joins.items()}}


async def group_new_themes(state: AnalyzeState, runtime: Context) -> AnalyzeState:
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
        on_call=lambda c: ctx.log_call(f"name_themes {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"),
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


def after_save_themes(state: AnalyzeState) -> str:
    """Requests next, unless the provider stopped while naming (writing would fail too)."""
    naming = state.get("naming")
    return END if naming is not None and naming.stopped else "plan_requests"


# ── Requests (T4.4, TU.8) ───────────────────────────────────────────────────────────────────────────


def _known_key(request_id: int) -> str:
    return f"request-{request_id}"


def _log(ctx: AnalyzeContext, step: str) -> Callable[[CallReport], None]:
    return lambda c: ctx.log_call(f"{step} {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s")


async def plan_requests(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """Which requests to create and which evidence to add: code only."""
    sources = await runtime.context.requests.request_sources()
    gathering = gather(
        sources.themes, sources.known, sources.residual, bug_min_accounts=runtime.context.bug_min_accounts
    )
    return {"sources": sources, "gathering": gathering}


async def match_to_backlog(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """The new drafts, and saved requests never checked, against the live backlog: shortlist, then judge."""
    ctx = runtime.context
    unchecked = [k for k in state["sources"].known if not k.checked and k.evidence]
    needs = [need_of(d) for d in state["gathering"].drafts] + [
        need_of_known(k, _known_key(k.id)) for k in unchecked
    ]
    if not needs:
        return {"matches": {}}
    try:
        items = await ctx.backlog.items()
    except BacklogUnavailable as e:
        return {"matches": {}, "backlog_error": str(e)}
    try:
        vectors = await asyncio.to_thread(ctx.embedder.embed, [i.title for i in items]) if items else []
    except EmbeddingError as e:  # as if Plane were down: requests saved unchecked, checked next run
        return {"matches": {}, "backlog_error": f"embeddings: {e}"}
    matching = await match_needs(ctx.router, needs, items, vectors, on_call=_log(ctx, "match_to_backlog"))
    return {"matches": matching.matches, "match_failed": matching.failed, "stopped": matching.stopped}


def after_match_to_backlog(state: AnalyzeState) -> str:
    return END if state.get("stopped") else "write_requests"


async def write_requests(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """Fold residual requests into the one holding their work item (code), then write the rest (model)."""
    ctx = runtime.context
    known = state["sources"].known
    matches = {key: m.work_item_id for key, m in state.get("matches", {}).items()}
    kept, folded = fold_by_backlog(state["gathering"].drafts, matches, known)
    answers = await write_texts(
        ctx.router, kept, taken_titles=[k.title for k in known], on_call=_log(ctx, "write_requests")
    )
    return {
        "kept": kept,
        "folded": folded,
        "texts": answers.values,
        "write_failed": answers.failed,
        "stopped": answers.stopped,
    }


async def save_requests(state: AnalyzeState, runtime: Context) -> AnalyzeState:
    """Requests that got a text, every evidence addition, the checks of saved requests: one transaction."""
    ctx = runtime.context
    matches = state.get("matches", {})
    texts = state.get("texts", {})
    new = [
        NewRequest(
            title=texts[d.key].title,
            description=texts[d.key].description,
            kind=d.kind,
            theme_id=d.theme_id,
            evidence=d.evidence,
            match=matches.get(d.key),
        )
        for d in state.get("kept", [])
        if d.key in texts
    ]
    additions = combine(state["gathering"].additions, state.get("folded", {}))
    checked = {k.id: matches[_known_key(k.id)] for k in state["sources"].known if _known_key(k.id) in matches}
    ids = await ctx.requests.save_requests(new, additions, checked, ctx.run_id)
    return {"request_ids": ids, "evidence_added": sum(len(v) for v in additions.values())}


# ── Graph and run ───────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[AnalyzeState, AnalyzeContext, AnalyzeState, AnalyzeState]:
    graph = StateGraph(AnalyzeState, context_schema=AnalyzeContext)
    # Each node is added by its function: its name is the function's, so the two can never drift apart.
    graph.add_node(load_unread_feedback)
    graph.add_node(read_feedback)
    graph.add_node(embed_feedback)
    graph.add_node(assign_to_themes)
    graph.add_node(group_new_themes)
    graph.add_node(name_themes)
    graph.add_node(save_themes)
    graph.add_node(plan_requests)
    graph.add_node(match_to_backlog)
    graph.add_node(write_requests)
    graph.add_node(save_requests)
    graph.add_edge(START, "load_unread_feedback")
    graph.add_edge("load_unread_feedback", "read_feedback")
    graph.add_edge("read_feedback", "embed_feedback")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges(
        "embed_feedback", after_embed_feedback, ["read_feedback", "assign_to_themes", END]
    )
    graph.add_edge("assign_to_themes", "group_new_themes")
    graph.add_edge("group_new_themes", "name_themes")
    graph.add_edge("name_themes", "save_themes")
    graph.add_conditional_edges("save_themes", after_save_themes, ["plan_requests", END])
    graph.add_edge("plan_requests", "match_to_backlog")
    graph.add_conditional_edges("match_to_backlog", after_match_to_backlog, ["write_requests", END])
    graph.add_edge("write_requests", "save_requests")
    graph.add_edge("save_requests", END)
    return graph


# v1, kept until the cutover to analysis v2 (ADR-057): `POST /analysis/run` launches `app/analysis/graphs/
# pipeline.py`, compiled as `analyze`. This one is `make analyze` and the Studio's until then; its runs are
# still recorded as graph `analyze` (`start_run`).
GRAPH = build_graph().compile(name="analyze_v1")


def report_of(run_id: int, provider: str, model: str, state: AnalyzeState, seconds: float) -> AnalyzeReport:
    clustering = state.get("clustering")
    naming = state.get("naming")
    matches = state.get("matches", {})
    saved = {d.key for d in state.get("kept", []) if d.key in state.get("texts", {})}
    matched = sum(
        1 for key, m in matches.items() if m.work_item_id and (key in saved or key.startswith("request-"))
    )
    return AnalyzeReport(
        run_id=run_id,
        provider=provider,
        model=model,
        pending=len(state.get("pending", [])),
        extracted=state.get("extracted", 0),
        extract_failed=state.get("extract_failed", 0),
        embedded=state.get("embedded", 0),
        joined={t: len(ids) for t, ids in state.get("joined", {}).items()},
        clustered=len(state.get("points", [])),
        clusters=len(clustering.clusters) if clustering else 0,
        residual=len(clustering.residual) if clustering else 0,
        themes=state.get("theme_ids", []),
        naming_failed=len(naming.failed) if naming else 0,
        requests=state.get("request_ids", []),
        evidence_added=state.get("evidence_added", 0),
        matched=matched,
        drafts=draft_checks(gathering.drafts, matches) if (gathering := state.get("gathering")) else [],
        match_failed=len(state.get("match_failed", {})),
        write_failed=len(state.get("write_failed", {})),
        backlog_error=state.get("backlog_error"),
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
    # v1 records its runs as `analyze` too: it runs on the console's choice for the analysis (ADR-062)
    llm = await context.router.for_graph("analyze")
    provider, model = llm.provider, llm.model_name
    context = replace(context, router=llm)
    run_id = await context.store.start_run(provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    numbers = CallNumbers()  # one `seq` per call, in the call log and the live trace alike
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls, numbers=numbers))
    if trace is not None:
        trace.open(run_id)
        callbacks.append(TraceHandler(run_id, trace, numbers=numbers))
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
        await context.store.finish_run(run_id, {"error": error, "steps": steps()})
        if trace is not None:
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        raise
    report = report_of(run_id, provider, model, state, time.perf_counter() - started)
    stats = report.model_dump(mode="json", exclude={"run_id", "provider", "model"}) | {
        "kinds": state.get("kinds", {}),
        "steps": steps(),
    }
    if context.outcome is not None:
        failed = report.extract_failed + report.naming_failed + report.match_failed + report.write_failed
        outcome = await analysis_outcome(
            context.outcome, run_id, stats["steps"], failed=failed, seconds=report.seconds
        )
        if outcome is not None:
            stats["outcome"] = outcome
    await context.store.finish_run(run_id, stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


def analyze_context(settings: Settings, router: LLMRouter, log_call: Callable[[str], None]) -> AnalyzeContext:
    """The live dependencies: the active provider, the configured embedder, Postgres, Plane, the canon."""
    world = load_world(settings.repo_dir / "seed" / "world")
    return AnalyzeContext(
        router=router,
        embedder=get_embedder(),
        store=SqlAnalyzeStore(get_sessionmaker()),
        requests=SqlRequestStore(get_sessionmaker()),
        backlog=PlaneBacklog(settings),
        modules=world.modules,
        clock=lambda: now(settings),
        bug_min_accounts=world.strategy.triage.bug_request_min_accounts,
        calls=SqlCallSink(get_sessionmaker()),
        outcome=SqlOutcomeSource(get_sessionmaker(), world.strategy.triage, lambda: now(settings)),
        log_call=log_call,
    )


# ── `python -m app.graphs.analyze` (make analyze) ───────────────────────────────────────────────────


async def _main() -> int:
    settings = get_settings()
    try:
        context = analyze_context(settings, live_router(), lambda line: print(line, flush=True))
        report = await run_analyze(context)
    finally:
        await dispose_engine()
    print(report.model_dump_json(indent=2))
    return 1 if report.stopped else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    sys.exit(asyncio.run(_main()))
