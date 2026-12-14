"""The grounding stage (ADR-059): each need the reading found, judged against the wiki, chunk by chunk.

    START ─ load_ungrounded_needs ─ retrieve_sections ─ judge_needs ─ save_groundings ─┬─ retrieve_sections
                                                                                       └─ END

- `load_ungrounded_needs`: the read feedback with needs not grounded yet (or the ids of the run's
  `Selection`, again if asked, or a stratified sample), each with those needs in reading order.
- `retrieve_sections` (code): the next `chunk_size` feedback; each need's statement and quotes embedded as a
  query, its `ground_k` nearest wiki sections (`grounding/retrieve.py`, the knowledge service René's
  `search_wiki` uses). The model server off, or the wiki not indexed: `stopped`, nothing of the chunk saved.
- `judge_needs` (model): one call per feedback, every need above the floor with its sections
  (`grounding/judge.py`, prompt `judge_needs`), one retry with the code check's problems; a need below the
  floor is decided by code, with no call. An answer invalid twice: code decides those needs on the floor's
  rule, marked `fallback` (`decide.fallback_by_code`), so they still reach the requests; the provider
  unreachable stops the run, the feedback judged so far still saved.
- `save_groundings`: each need's resolution, grounding and corrected kind, and the touched feedback's derived
  columns, one transaction (`grounding/store.py`); then the next chunk, or END when every feedback is grounded
  or the run stopped.

Compiled as `ground_needs`, it is the second node of the `analyze` run (`pipeline.py`), between the reading
and the requests (a need becomes a request only once grounded, `vocabulary.REQUESTABLE`), and runs alone too:
`python -m app.analysis.graphs.ground_needs [--limit N] [--ids 584,592] [--again]` (`make analysis-ground`).
"""

import asyncio
import operator
import sys
from collections import Counter
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.analysis.context import AnalysisContext
from app.analysis.graphs.read_feedback import add_counts
from app.analysis.grounding.judge import Judged, judge_feedback
from app.analysis.grounding.model import FeedbackToGround, Grounding, Section
from app.analysis.grounding.retrieve import EmptyIndex, retrieve
from app.analysis.grounding.store import GroundingStore
from app.analysis.reading.select import Selection, selected
from app.analysis.work import judged_outcome
from app.core.embeddings import EmbeddingError
from app.core.llm import LLMUnavailable, limit_of
from app.retrieval.knowledge_search import KnowledgeSearch


class GroundOutput(TypedDict, total=False):
    """What the stage reports to the run (its parent's state keys)."""

    ungrounded: int  # needs the run set out to ground
    grounded: int  # needs grounded and saved, by the model or by code
    ground_skipped: int  # of which decided by code, below the floor, with no model call
    ground_failed: int  # needs whose feedback got an answer invalid twice: decided by code's fallback
    resolutions: dict[str, int]  # the saved resolutions, counted
    stopped: str | None  # the provider or the model server became unreachable, or the wiki is not indexed
    stopped_limit: dict[str, Any] | None  # the provider's limit when that is why (`limits.limit_view`, rev 3)


class GroundState(GroundOutput, total=False):
    selection: Selection | None  # the run's input: None grounds every ungrounded need
    to_ground: list[FeedbackToGround]
    cursor: int  # how many of `to_ground` were sent to retrieval
    chunk: list[FeedbackToGround]
    retrieved: dict[int, tuple[Section, ...]]  # need id → its sections, best first
    judged: list[Grounding]
    # Summed over the chunks (the keys above, with their reducers).
    grounded: Annotated[int, operator.add]
    ground_skipped: Annotated[int, operator.add]
    ground_failed: Annotated[int, operator.add]
    resolutions: Annotated[dict[str, int], add_counts]


Context = Runtime[AnalysisContext]


def _wired(ctx: AnalysisContext) -> tuple[GroundingStore, KnowledgeSearch]:
    if ctx.groundings is None or ctx.knowledge is None:
        raise RuntimeError("the grounding stage needs a grounding store and the knowledge service")
    return ctx.groundings, ctx.knowledge


async def load_ungrounded_needs(state: GroundState, runtime: Context) -> GroundState:
    store, _ = _wired(runtime.context)
    selection = state.get("selection") or Selection()
    items = selected(await store.ungrounded(selection.ids, again=selection.again), selection)
    return {"to_ground": items, "ungrounded": sum(len(i.needs) for i in items), "cursor": 0}


async def retrieve_sections(state: GroundState, runtime: Context) -> GroundState:
    """The next chunk's needs, each with its nearest wiki sections; the server off or no index: stop."""
    ctx = runtime.context
    _, knowledge = _wired(ctx)
    cursor = state.get("cursor", 0)
    chunk = state.get("to_ground", [])[cursor : cursor + ctx.chunk_size]
    update: GroundState = {"chunk": chunk, "cursor": cursor + len(chunk), "retrieved": {}}
    try:
        update["retrieved"] = await retrieve(chunk, knowledge, ctx.ground_k)
    except EmbeddingError as e:
        update["stopped"] = f"embeddings: {e}"
    except EmptyIndex as e:
        update["stopped"] = f"knowledge: {e}"
    return update


async def judge_needs(state: GroundState, runtime: Context) -> GroundState:
    """The chunk's feedback, one model call each (none for a feedback whose needs are all below the floor)."""
    ctx = runtime.context
    if state.get("stopped"):
        return {"judged": []}
    retrieved = state.get("retrieved", {})
    judged: list[Grounding] = []
    failed = 0
    for item in state.get("chunk", []):
        for need in item.needs:
            ctx.work.start("judge_needs", "need", need.id, {"feedback_id": item.id})
        try:
            result: Judged = await judge_feedback(ctx.router, item, retrieved, ctx.ground_floor)
        except LLMUnavailable as e:
            return {
                "judged": judged,
                "ground_failed": failed,
                "stopped": str(e),
                "stopped_limit": limit_of(e),
            }
        for grounding in result.groundings:
            ctx.work.end("judge_needs", "need", grounding.need_id, judged_outcome(grounding))
        if result.call is not None:
            c = result.call
            ctx.log_call(
                f"judge_needs {c.feedback_id} {'ok' if c.ok else 'FAILED'} {c.needs} need(s) {c.seconds:.1f}s"
            )
        if result.failed:
            failed += len(item.needs)
        judged.extend(result.groundings)
    return {"judged": judged, "ground_failed": failed}


async def save_groundings(state: GroundState, runtime: Context) -> GroundState:
    ctx = runtime.context
    store, _ = _wired(ctx)
    judged = state.get("judged", [])
    await store.save_groundings(judged, ctx.run_id)
    return {
        "grounded": len(judged),
        "ground_skipped": sum(g.skipped for g in judged),
        "resolutions": dict(Counter(g.resolution for g in judged)),
    }


def after_save_groundings(state: GroundState) -> str:
    """The next chunk while feedback remains; END once all are grounded, or at once when the run stopped."""
    if state.get("stopped"):
        return END
    return "retrieve_sections" if state.get("cursor", 0) < len(state.get("to_ground", [])) else END


def build_graph() -> StateGraph[GroundState, AnalysisContext, GroundState, GroundOutput]:
    graph = StateGraph(GroundState, context_schema=AnalysisContext, output_schema=GroundOutput)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    for node in (load_ungrounded_needs, retrieve_sections, judge_needs, save_groundings):
        graph.add_node(node)
    graph.add_edge(START, "load_ungrounded_needs")
    graph.add_edge("load_ungrounded_needs", "retrieve_sections")
    graph.add_edge("retrieve_sections", "judge_needs")
    graph.add_edge("judge_needs", "save_groundings")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("save_groundings", after_save_groundings, ["retrieve_sections", END])
    return graph


GRAPH = build_graph().compile(name="ground_needs")


if __name__ == "__main__":
    from app.analysis.graphs.runner import main

    sys.exit(asyncio.run(main(GRAPH, sys.argv[1:])))
