"""The requests stage (lane Q, ADR-057, plan §5.2 as amended by §13 and §14): open needs → requests,
matched to the backlog.

    START ─ load_open_needs ─ attach_to_requests ─ group_new_needs ─ write_requests ─┬─ match_to_backlog ─┐
                                                                                     └─ save_requests ←───┘
    save_requests ─ END    (the provider stopped while writing: straight to save_requests, saved unchecked)

- `load_open_needs`: the needs with a vector, no request, and a grounding resolution that asks for something
  (`vocabulary.REQUESTABLE`: a known limit, a defect, a new capability; a need not grounded yet waits), and
  the saved requests with their needs' vectors (`RequestStore`).
- `attach_to_requests` (code, `requests/group.attach`): an open need joins the saved request of its kind that
  clustering would have merged it into; the request keeps its title, its evidence grows. Each growing request
  is told to the work log from here to its save (« rattache 2 besoins »).
- `group_new_needs` (code, `requests/group.new_groups`): the rest, per kind, average linkage at
  `NEED_DISTANCE`; a group may be one need.
- `write_requests` (model, `requests/write.py`): one call per group; a low-cohesion group is partitioned by
  the model into 1 to 4 requests, the partition checked by code (one retry, then completed by code).
- `match_to_backlog` (code shortlist + model judge, `analysis/requests/match.match_needs` unchanged): the new
  requests, and saved ones never checked, against the live Plane work items. **No fold**: several requests may
  point at one work item (BL-27 and the import gaps). Plane or the model server unreachable: the requests are
  saved unchecked and the next run matches them.
- `save_requests`: one transaction (`RequestStore.save_requests`): requests, each need's `request_id`,
  backlog checks, centroids, evidence derived from the needs.

Each request is told to the run's work log (ADR-126): under its group's key while it is written and matched
(a `draft`), then under its id from its save on.

A re-run with nothing open groups nothing and calls no model. Compiled as `plan_requests`, it is a node of the
`analyze` run (`pipeline.py`) and runs alone too: `python -m app.analysis.graphs.plan_requests`.
"""

import asyncio
import sys
from collections.abc import Callable
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.analysis.context import AnalysisContext
from app.analysis.requests.backlog import MATCH_FLOOR, need_for_matching, saved_for_matching
from app.analysis.requests.group import ATTACH_SIMILARITY, NEED_DISTANCE, attach, new_groups
from app.analysis.requests.match import BacklogMatch, BacklogUnavailable, match_needs
from app.analysis.requests.model import NeedGroup, OpenNeed
from app.analysis.requests.store import RequestStore, SavedRequest, saved_key
from app.analysis.requests.write import Writing
from app.analysis.requests.write import write_requests as write_texts
from app.analysis.work import attaching_requests, matching_watch, saved_requests, writing_watch
from app.core.embeddings import EmbeddingError
from app.core.model_io import CallReport
from app.runtime.work import Target


class PlanOutput(TypedDict, total=False):
    """What the stage reports to the run (its parent's state keys)."""

    open_needs: int  # needs open for a request when the stage started
    attached: int  # of them, joined a saved request
    clusters: int  # new groups formed
    partitioned: int  # groups the model partitioned (low cohesion)
    requests: list[int]  # requests created
    recovered: list[int]  # of them, the ones code completed or wrote after the retry (the console's badge)
    repaired: int  # groups whose partition code completed after the retry
    write_failed: int  # groups written by code after the retry (one request each)
    flagged_only: int  # groups of flagged needs only: no request, the needs stay open
    matched: int  # requests (new or re-checked) matched to a work item
    match_failed: int  # judged invalid twice: saved unchecked, matched next run
    backlog_error: str | None  # the backlog could not be read: requests saved unchecked
    stopped: str | None  # the provider became unreachable
    stopped_limit: dict[str, Any] | None  # the provider's limit when that is why (`limits.limit_view`, rev 3)


class PlanState(PlanOutput, total=False):
    needs: list[OpenNeed]
    saved: list[SavedRequest]
    joins: dict[int, tuple[int, ...]]
    left: list[OpenNeed]
    groups: list[NeedGroup]
    writing: Writing
    matches: dict[str, BacklogMatch]


Context = Runtime[AnalysisContext]


def _store(ctx: AnalysisContext) -> RequestStore:
    if ctx.requests is None:
        raise RuntimeError("the analysis context has no request store")
    return ctx.requests


def _log(ctx: AnalysisContext, step: str) -> Callable[[CallReport], None]:
    return lambda c: ctx.log_call(f"{step} {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s")


async def load_open_needs(state: PlanState, runtime: Context) -> PlanState:
    store = _store(runtime.context)
    needs = await store.open_needs()
    return {"needs": needs, "saved": await store.saved_requests(), "open_needs": len(needs)}


async def attach_to_requests(state: PlanState, runtime: Context) -> PlanState:
    """Open needs into the saved request clustering would have merged them into: code only."""
    attachment = attach(state.get("needs", []), state.get("saved", []), similarity=ATTACH_SIMILARITY)
    attaching_requests(runtime.context.work, attachment.joins)
    return {
        "joins": attachment.joins,
        "left": list(attachment.left),
        "attached": sum(len(ids) for ids in attachment.joins.values()),
    }


async def group_new_needs(state: PlanState, runtime: Context) -> PlanState:
    """The needs left, grouped per kind: code only."""
    groups = list(new_groups(state.get("left", []), distance=NEED_DISTANCE))
    return {"groups": groups, "clusters": len(groups)}


async def write_requests(state: PlanState, runtime: Context) -> PlanState:
    """One model call per group: its request(s), the partition checked by code."""
    ctx = runtime.context
    writing = await write_texts(
        ctx.router,
        state.get("groups", []),
        taken_titles=[s.title for s in state.get("saved", [])],
        on_call=_log(ctx, "write_requests"),
        watch=writing_watch(ctx.work),
    )
    return {
        "writing": writing,
        "partitioned": len(writing.partitioned),
        "repaired": len(writing.repaired),
        "write_failed": len(writing.failed),
        "flagged_only": len(writing.flagged_only),
        "stopped": writing.stopped,
        "stopped_limit": writing.stopped_limit,
    }


def after_write_requests(state: PlanState) -> str:
    """The backlog next, unless the provider stopped: what is written is saved unchecked."""
    return "save_requests" if state.get("stopped") else "match_to_backlog"


async def match_to_backlog(state: PlanState, runtime: Context) -> PlanState:
    """The new requests, and saved ones never checked, against the live backlog: shortlist, then judge."""
    ctx = runtime.context
    written = state["writing"].written
    unchecked = [s for s in state.get("saved", []) if not s.checked and s.need_vectors]
    needs = [need_for_matching(r, state.get("needs", [])) for r in written]
    needs += [saved_for_matching(s) for s in unchecked]
    if not needs:
        return {"matches": {}}
    try:
        items = await ctx.backlog.items()
    except BacklogUnavailable as e:
        return {"matches": {}, "backlog_error": str(e)}
    try:
        vectors = await asyncio.to_thread(ctx.embedder.embed, [i.title for i in items]) if items else []
    except EmbeddingError as e:  # as if Plane were down: saved unchecked, matched next run
        return {"matches": {}, "backlog_error": f"embeddings: {e}"}
    targets: dict[str, Target] = {r.key: r.key for r in written} | {saved_key(s.id): s.id for s in unchecked}
    matching = await match_needs(
        ctx.router,
        needs,
        items,
        vectors,
        floor=MATCH_FLOOR,
        on_call=_log(ctx, "match_to_backlog"),
        watch=matching_watch(ctx.work, targets, {i.id: i.ref for i in items}),
    )
    return {
        "matches": matching.matches,
        "matched": sum(1 for m in matching.matches.values() if m.work_item_id),
        "match_failed": len(matching.failed),
        "stopped": matching.stopped,
        "stopped_limit": matching.stopped_limit,
    }


async def save_requests(state: PlanState, runtime: Context) -> PlanState:
    """Requests, needs' links, backlog checks, centroids and evidence: one transaction."""
    ctx = runtime.context
    writing = state.get("writing", Writing())
    joins = state.get("joins", {})
    saved = await _store(ctx).save_requests(writing.written, joins, state.get("matches", {}), ctx.run_id)
    saved_requests(ctx.work, writing.written, saved, joins)
    # None: every need of that request was decided by the PO during the run, so it was not written.
    ids = [i for i in saved if i is not None]
    recovered = [i for i, r in zip(saved, writing.written, strict=True) if i is not None and r.recovered]
    return {"requests": ids, "recovered": recovered}


def build_graph() -> StateGraph[PlanState, AnalysisContext, PlanState, PlanOutput]:
    graph = StateGraph(PlanState, context_schema=AnalysisContext, output_schema=PlanOutput)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    for node in (
        load_open_needs,
        attach_to_requests,
        group_new_needs,
        write_requests,
        match_to_backlog,
        save_requests,
    ):
        graph.add_node(node)
    graph.add_edge(START, "load_open_needs")
    graph.add_edge("load_open_needs", "attach_to_requests")
    graph.add_edge("attach_to_requests", "group_new_needs")
    graph.add_edge("group_new_needs", "write_requests")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("write_requests", after_write_requests, ["match_to_backlog", "save_requests"])
    graph.add_edge("match_to_backlog", "save_requests")
    graph.add_edge("save_requests", END)
    return graph


GRAPH = build_graph().compile(name="plan_requests")
plan_requests = GRAPH  # the `analyze` run's node: `pipeline.py` adds it by this name


if __name__ == "__main__":
    from app.analysis.graphs.runner import main

    sys.exit(asyncio.run(main(GRAPH, sys.argv[1:])))
