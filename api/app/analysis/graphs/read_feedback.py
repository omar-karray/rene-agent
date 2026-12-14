"""The reading stage (lane R, ADR-057): unread feedback → needs, checked, embedded and saved, chunk by chunk.

    START ─ load_unread_feedback ─ read_feedback ─ check_readings ─ embed_needs ─ save_readings ─┬─ read_…
                                                                                                 └─ END

- `load_unread_feedback`: the feedback never read (or the ids of the run's `Selection`, a stratified sample),
  each comment with its parent work item's title from the backlog (Plane unreachable: read without it). Each
  is told to the work log with its place in the queue (« en file, 3e sur 12 »), until its reading begins.
- `read_feedback` (model): the next `chunk_size` items, one call each (`reading/read.py`), one retry with the
  code check's problems; an item invalid twice stays unread; the provider unreachable stops the run. Each
  feedback is told to the run's work log as it is read (ADR-126: « lit le retour », then « 2 besoins »).
- `check_readings` (code): grounded quotes, merged needs, canon modules, the derived columns (`check.py`).
- `embed_needs` (model server): a vector per need of the chunk (statement + quotes) and per feedback (its own
  text), plus any need or feedback an earlier run saved without one. The server off: no vector, `stopped`.
- `save_readings`: needs, derived feedback columns, `processed_at` and vectors, one transaction, each feedback
  told to the work log once saved (the screens read it again then); then the next
  chunk, or END when everything is read or the run stopped (a stop saves first: the model's work is never
  lost, and nothing is grouped on a partial set).

Compiled as `read_feedback`, it is the first node of the `analyze` run (`pipeline.py`) and runs alone too:
`python -m app.analysis.graphs.read_feedback [--limit N] [--ids 806,844] [--again]` (`make analysis-read`).
"""

import asyncio
import operator
import sys
from collections import Counter
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.analysis.context import AnalysisContext
from app.analysis.reading.check import Reading, checked
from app.analysis.reading.embed import Texts, Vectors, merged, need_document, refuse_foreign, vectors_for
from app.analysis.reading.read import ReadBatch, read_items
from app.analysis.reading.select import (
    Selection,
    UnreadFeedback,
    needs_parent_titles,
    selected,
    with_parent_titles,
)
from app.analysis.reading.store import SavedReading, need_key
from app.analysis.requests.match import BacklogUnavailable
from app.analysis.work import queued_feedback, reading_watch, saved_readings
from app.core.embeddings import EmbeddingError
from app.core.model_io import defuse


def add_counts(left: dict[str, int], right: dict[str, int]) -> dict[str, int]:
    """State reducer: counts by key summed over the chunks."""
    return dict(Counter(left) + Counter(right))


class ReadOutput(TypedDict, total=False):
    """What the stage reports to the run (its parent's state keys)."""

    unread: int  # feedback the run set out to read
    extracted: int  # read and saved
    extract_failed: int  # invalid twice: left unread
    needs: int  # needs saved
    mixed: int  # feedback whose needs are of two kinds
    dropped_quotes: int  # quotes that were no copy of the text
    embedded: int  # vectors made (needs and feedback, leftovers included)
    kinds: dict[str, int]  # the derived `feedback.kind`, counted
    stopped: str | None  # the provider or the model server became unreachable
    stopped_limit: dict[str, Any] | None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    titles_error: str | None  # the backlog could not be read: comments read without their parent's title


class ReadState(ReadOutput, total=False):
    selection: Selection | None  # the run's input: None reads everything unread
    pending: list[UnreadFeedback]
    cursor: int  # how many of `pending` were sent to the model
    batch: ReadBatch
    readings: dict[int, Reading]
    vectors: Vectors
    # Summed over the chunks (the keys above, with their reducers).
    extracted: Annotated[int, operator.add]
    extract_failed: Annotated[int, operator.add]
    needs: Annotated[int, operator.add]
    mixed: Annotated[int, operator.add]
    dropped_quotes: Annotated[int, operator.add]
    embedded: Annotated[int, operator.add]
    kinds: Annotated[dict[str, int], add_counts]


Context = Runtime[AnalysisContext]


async def load_unread_feedback(state: ReadState, runtime: Context) -> ReadState:
    ctx = runtime.context
    selection = state.get("selection") or Selection()
    items = selected(await ctx.readings.unread(selection.ids, again=selection.again), selection)
    titles_error = None
    if needs_parent_titles(items):
        try:
            items = with_parent_titles(items, await ctx.backlog.items())
        except BacklogUnavailable as e:  # read without the context: the comment's own words still count
            titles_error = str(e)
    queued_feedback(ctx.work, [i.id for i in items])
    return {"pending": items, "unread": len(items), "cursor": 0, "titles_error": titles_error}


async def read_feedback(state: ReadState, runtime: Context) -> ReadState:
    """The next chunk of unread items, one model call each, each told to the run's work log."""
    ctx = runtime.context
    cursor = state.get("cursor", 0)
    chunk = state.get("pending", [])[cursor : cursor + ctx.chunk_size]
    batch = await read_items(
        ctx.router,
        chunk,
        modules=ctx.modules,
        on_call=lambda c: ctx.log_call(
            f"read_feedback {c.feedback_id} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
        ),
        watch=reading_watch(ctx.work),
    )
    return {
        "batch": batch,
        "cursor": cursor + len(chunk),
        "stopped": batch.stopped,
        "stopped_limit": batch.stopped_limit,
    }


def _chunk(state: ReadState) -> dict[int, UnreadFeedback]:
    return {i.id: i for i in state.get("pending", [])}


async def check_readings(state: ReadState, runtime: Context) -> ReadState:
    """Each valid answer, grounded in the text the model saw, normalised by code."""
    items, batch = _chunk(state), state["batch"]
    work, keys = runtime.context.work, runtime.context.module_keys
    readings: dict[int, Reading] = {}
    for i, answer in batch.answers.items():
        work.start("check_readings", "feedback", i)
        readings[i] = checked(answer, defuse(items[i].text), keys)
        work.end("check_readings", "feedback", i, {"quotes_dropped": readings[i].dropped_quotes})
    return {
        "readings": readings,
        "extract_failed": len(batch.failed),
        "dropped_quotes": sum(r.dropped_quotes for r in readings.values()),
    }


def chunk_texts(readings: dict[int, Reading], items: dict[int, UnreadFeedback]) -> Texts:
    """What the chunk just read needs embedded: each need's document, each feedback's own text."""
    return Texts(
        needs={
            need_key(f, p): need_document(n.statement, n.quotes)
            for f, r in readings.items()
            for p, n in enumerate(r.needs)
        },
        feedback={f: items[f].text for f in readings},
    )


async def embed_needs(state: ReadState, runtime: Context) -> ReadState:
    """The chunk's vectors and every leftover's; the model server off: none, and the run stops after
    saving."""
    ctx = runtime.context
    texts = merged(chunk_texts(state.get("readings", {}), _chunk(state)), await ctx.readings.unembedded())
    try:
        refuse_foreign(await ctx.readings.embedding_models(), ctx.embedder)
        vectors = await vectors_for(texts, ctx.embedder)
    except EmbeddingError as e:
        return {"vectors": Vectors(), "stopped": state.get("stopped") or f"embeddings: {e}"}
    return {"vectors": vectors, "embedded": len(vectors)}


async def save_readings(state: ReadState, runtime: Context) -> ReadState:
    ctx = runtime.context
    readings = state.get("readings", {})
    rows = [SavedReading(f, r) for f, r in readings.items()]
    await ctx.readings.save_readings(rows, state.get("vectors", Vectors()), ctx.run_id, ctx.clock())
    saved_readings(ctx.work, {f: len(r.needs) for f, r in readings.items()})
    return {
        "extracted": len(rows),
        "needs": sum(len(r.needs) for r in readings.values()),
        "mixed": sum(1 for r in readings.values() if r.mixed),
        "kinds": dict(Counter(r.kind for r in readings.values())),
    }


def after_save_readings(state: ReadState) -> str:
    """The next chunk while items remain; END once all are read, or at once when the run stopped."""
    if state.get("stopped"):
        return END
    return "read_feedback" if state.get("cursor", 0) < len(state.get("pending", [])) else END


def build_graph() -> StateGraph[ReadState, AnalysisContext, ReadState, ReadOutput]:
    graph = StateGraph(ReadState, context_schema=AnalysisContext, output_schema=ReadOutput)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    for node in (load_unread_feedback, read_feedback, check_readings, embed_needs, save_readings):
        graph.add_node(node)
    graph.add_edge(START, "load_unread_feedback")
    graph.add_edge("load_unread_feedback", "read_feedback")
    graph.add_edge("read_feedback", "check_readings")
    graph.add_edge("check_readings", "embed_needs")
    graph.add_edge("embed_needs", "save_readings")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("save_readings", after_save_readings, ["read_feedback", END])
    return graph


GRAPH = build_graph().compile(name="read_feedback")


if __name__ == "__main__":
    from app.analysis.graphs.runner import main

    sys.exit(asyncio.run(main(GRAPH, sys.argv[1:])))
