"""The guided analysis as the Flux panel and René's chat see it (P7, G9/G10, TC.37): one session on the
checkpointer, its view, and the three ways the PO moves it on: start, decide, resume.

**One session.** The PO has one guided analysis at a time, on one checkpointed thread (`THREAD`): it survives
a restart, and « Reprendre » finds it where it stopped, whatever page or day. A session that went through its
queue is done; starting again runs the graph from `load_queue` on the same thread (a fresh queue, a fresh
tally).

**One step at a time, one run per step.** Each start, decision or resume runs the graph until it waits for the
PO again (or ends): a step. The step is a `run` row of its own (graph `guided_analysis`), opened before the
graph runs and closed after, so what it read is recorded as read by that run, its model calls are in the call
log, and the console lists it. A second step while one runs is refused (`Busy`): the panel's buttons are off
meanwhile anyway. The model is the one the console assigns to the analysis (`analyze`), pinned for the step.

**Idempotent decisions.** A decision names the proposal it answers. One that is not the proposal on screen (a
second click on a card already decided, a tab left open) resumes nothing and answers the session as it is; and
the change service applies a proposal once whatever happens (`Changes.decide`). Resume does nothing on a
session that is not paused.

**The view** says what the panel shows: the status (`idle`: never started; `waiting`: a proposal on screen;
`paused`: stopped, with why; `done`: the queue went through), the progress through the queue, the current
feedback and its proposal's place among its proposals, what the PO was told of each feedback taken, the tally
of her decisions, and how many feedback are unread now (what a new session would queue).
"""

import asyncio
import time
from dataclasses import replace
from typing import Any, Literal, cast

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, StateSnapshot
from pydantic import BaseModel

from app.analysis.context import RUN_GRAPH
from app.analysis.guided.graph import (
    GRAPH_NAME,
    GuidedContext,
    GuidedDecision,
    GuidedState,
    PauseReason,
    Seen,
    build_graph,
)
from app.analysis.guided.queue import Note, Progress, progress
from app.runtime.calls import CallLog
from app.runtime.recorder import StepRecorder

THREAD = "guided-analysis"
SEEN_SHOWN = 8  # the last feedback taken, listed under the panel's current one
# A step goes through at most a few feedback (`graph.QUIET_LIMIT`) and their proposals; the default limit (25
# supersteps) is enough, this leaves room.
RECURSION_LIMIT = 200

_step = asyncio.Lock()  # one step at a time in this process: two would read and propose the same feedback


class Busy(RuntimeError):
    """A step of the guided analysis is running."""


class PauseView(BaseModel):
    # `po`: « Arrêter »; `provider`: the model server stopped answering; `quiet`: a breath between steps.
    reason: PauseReason
    detail: str | None = None


class Found(BaseModel):
    """What René found over the session, counted by code: the feedback taken, their open needs, those that
    join a saved request, the new requests he wrote."""

    feedback: int = 0
    needs: int = 0
    joins: int = 0
    creates: int = 0
    flagged: list[int] = []  # the feedback whose text held an instruction aimed at the AI (rule 11), in order


def found_in(seen: list[Seen]) -> Found:
    return Found(
        feedback=len(seen),
        needs=sum(s.get("needs", 0) for s in seen),
        joins=sum(s.get("joins", 0) for s in seen),
        creates=sum(s.get("creates", 0) for s in seen),
        flagged=[s["feedback_id"] for s in seen if "flagged" in s["notes"]],
    )


class GuidedView(BaseModel):
    status: Literal["idle", "waiting", "paused", "done"]
    unread: int  # feedback never read now: what a new session would queue
    progress: Progress | None = None
    feedback_id: int | None = None  # the feedback being analysed
    proposal_id: int | None = None  # the proposal on screen (`waiting`, or `paused` by the PO over one)
    step: int = 0  # its place among the current feedback's proposals, from 1
    steps: int = 0  # the current feedback's proposals, made and still to make
    notes: list[Note] = []  # what the PO is told of the current feedback besides its proposals
    seen: list[Seen] = []  # the last feedback taken, newest first
    found: Found = Found()  # what René found over the session (`found.feedback`: every feedback taken)
    tally: dict[str, int] = {}  # the PO's decisions over the session, by outcome
    pause: PauseView | None = None
    run_id: int | None = None  # the last step's run (its call log, in the console)


# ── Reading the session ─────────────────────────────────────────────────────────────────────────────


def _graph(ctx: GuidedContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=ctx.checkpointer, name=GRAPH_NAME)


def _config(callbacks: list[BaseCallbackHandler] | None = None) -> RunnableConfig:
    config: RunnableConfig = {"configurable": {"thread_id": THREAD}, "recursion_limit": RECURSION_LIMIT}
    if callbacks:
        config["callbacks"] = callbacks
    return config


def waiting_for(snapshot: StateSnapshot) -> dict[str, Any] | None:
    """What the paused graph waits for: the interrupt's payload (`kind`: `proposal` or `paused`); None when it
    does not wait."""
    return dict(snapshot.interrupts[0].value) if snapshot.interrupts else None


def view_of(snapshot: StateSnapshot, unread: int, run_id: int | None = None) -> GuidedView:
    values = cast(GuidedState, snapshot.values or {})
    if not values:
        return GuidedView(status="idle", unread=unread, run_id=run_id)
    waiting = waiting_for(snapshot)
    feedback_id = values.get("feedback_id")
    seen = values.get("seen", [])
    current = seen[-1] if seen and seen[-1]["feedback_id"] == feedback_id else None
    proposed = values.get("proposed", 0)
    status: Literal["waiting", "paused", "done"] = (
        "done" if waiting is None else "waiting" if waiting["kind"] == "proposal" else "paused"
    )
    pause = None
    if waiting is not None and waiting["kind"] == "paused":
        pause = PauseView(reason=waiting["reason"], detail=waiting.get("detail"))
    return GuidedView(
        status=status,
        unread=unread,
        progress=progress(values.get("queue", []), values.get("cursor", 0)),
        feedback_id=None if status == "done" else feedback_id,
        proposal_id=values.get("proposal_id") if status != "done" else None,
        step=proposed if values.get("proposal_id") is not None else 0,
        steps=proposed + len(values.get("drafts", [])),
        notes=[] if current is None else current["notes"],
        seen=list(reversed(seen[-SEEN_SHOWN:])),
        found=found_in(seen),
        tally=values.get("tally", {}),
        pause=pause,
        run_id=run_id,
    )


async def session_view(ctx: GuidedContext, run_id: int | None = None) -> GuidedView:
    snapshot = await _graph(ctx).aget_state(_config())
    return view_of(snapshot, len(await ctx.analysis.readings.unread()), run_id)


# ── Moving it on: one step, one run ─────────────────────────────────────────────────────────────────


async def _step_once(ctx: GuidedContext, given: GuidedState | Command[Any]) -> GuidedView:
    """Runs the graph until it waits for the PO again or ends, as one recorded run."""
    llm = await ctx.analysis.router.for_graph(RUN_GRAPH)  # the analysis's model, pinned for the step
    run_id = await ctx.analysis.runs.start_run(llm.provider, llm.model_name)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if ctx.analysis.calls is not None:
        callbacks.append(CallLog(run_id, ctx.analysis.calls))
    stepped = replace(ctx, analysis=replace(ctx.analysis, router=llm, run_id=run_id))
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        await _graph(ctx).ainvoke(given, _config(callbacks), context=stepped)
    except Exception as e:
        await ctx.analysis.runs.finish_run(
            run_id, {"error": f"{type(e).__name__}: {e}"[:500], "steps": steps()}
        )
        raise
    view = await session_view(ctx, run_id)
    stats = view.model_dump(mode="json", include={"status", "feedback_id", "proposal_id", "tally"})
    seconds = round(time.perf_counter() - started, 2)
    await ctx.analysis.runs.finish_run(run_id, stats | {"seconds": seconds, "steps": steps()})
    return view


async def _exclusive(ctx: GuidedContext, given: GuidedState | Command[Any]) -> GuidedView:
    if _step.locked():
        raise Busy("a step of the guided analysis is running")
    async with _step:
        return await _step_once(ctx, given)


async def start(ctx: GuidedContext, first: int | None = None) -> GuidedView:
    """A new session over the unread feedback, run to its first proposal; `first` (a feedback id) is read
    before the others when it is unread (Flux's « Recevoir un retour client »). A session that waits (a
    proposal on screen, or paused) is answered as it is: « Reprendre » continues it."""
    snapshot = await _graph(ctx).aget_state(_config())
    if waiting_for(snapshot) is not None:
        return await session_view(ctx)
    return await _exclusive(ctx, {"first": first})


async def decide(ctx: GuidedContext, decision: GuidedDecision) -> GuidedView:
    """The PO's answer to the proposal on screen, then on to the next. Another proposal's answer resumes
    nothing. Raises `TitleRefused`, `EditRefused` (an edit refused before anything runs), `Busy`."""
    waiting = waiting_for(await _graph(ctx).aget_state(_config()))
    if waiting is None or waiting["kind"] != "proposal" or waiting["proposal_id"] != decision.proposal_id:
        return await session_view(ctx)
    if decision.action == "edit":
        await ctx.changes.check_decision(decision.proposal_id, decision.change_decision())
    return await _exclusive(ctx, Command(resume=decision.model_dump(mode="json")))


async def resume(ctx: GuidedContext, next: int | None = None) -> GuidedView:
    """« Reprendre »: a paused session goes on where it stopped, `next` (a feedback the PO named) taken after
    the current one; any other session is answered as it is."""
    waiting = waiting_for(await _graph(ctx).aget_state(_config()))
    if waiting is None or waiting["kind"] != "paused":
        return await session_view(ctx)
    return await _exclusive(ctx, Command(resume={"action": "resume", "next": next}))
