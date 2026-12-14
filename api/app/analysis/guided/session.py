"""The guided analysis as the Flux page and René's chat see it (P7, G9/G10, TC.37; rev 2, ADR-113, ADR-116):
each person's session on the checkpointer, its view, and the ways the PO moves it on: start, decide, resume.

**One session per person.** Each signed-in person has their own guided analysis, on their own checkpointed
thread (`session_of`): the owner's keeps the thread it had before rev 2 (`graph.SESSION`), so a card parked
there still resumes; anyone else's is `guided-analysis:<username>`. It survives a restart, and « Reprendre »
finds it where it stopped, whatever page or day. A session that went through its queue is done; starting again
runs the graph from `load_queue` on the same thread (a fresh queue, a fresh tally). The product's data stays
shared: what one person's session would read, another's skips while it is claimed (`claims.py`).

**One step at a time, one run per step.** Each start, decision or resume runs the graph until it waits for the
PO again (or ends): a step. The step is a `run` row of its own (graph `guided_analysis`), opened before the
graph runs and closed after, whatever happens (an error, a cancellation), so what it read is recorded as read
by that run, its model calls are in the call log, and the console lists it. A second step of the same session
while one runs is refused (`Busy`). Steps of different people's sessions wait for one another on the model
(`runtime.guided.steps`: one model job at a time on the model server), never refuse. The model is the one
the console assigns to the analysis (`analyze`), pinned for the step.

**A step outlives the request that started it.** It runs in a task of its own, awaited through
`asyncio.shield`, as a story draft is: a chat turn stopped, a connection dropped, leave it to finish to the
next card. **A step that died is seen:** when the graph stopped with a node still to run and no `interrupt()`
waiting, the session is `crashed`, not `done`; « Reprendre », or a start, runs it on from its last checkpoint
(`ainvoke(None)`). A crash never changes a feedback's state: nothing was written past the last checkpoint but
what a node writes whole (a reading, a decision).

**Idempotent decisions.** A decision names the proposal it answers. One that is not the proposal on screen (a
second click on a card already decided, a tab left open) resumes nothing and answers the session as it is; and
the change service applies a proposal once whatever happens (`Changes.decide`). Resume does nothing on a
session that is neither paused nor crashed.

**The two-step analysis** (ADR-127): the card on screen is a feedback's needs (step 1) or their routes (step
2), answered by a `StageAnswer` that names the feedback and the step; one that is not the card on screen
resumes nothing, as a decision does. A need's route the PO chooses is checked first (`RouteRefused`, a 422).

**The view** says what the page shows: the status (`idle`: never started; `waiting`: a proposal on screen;
`paused`: stopped, with why; `running`: a step runs now (`waiting_model`: it waits for the model another
person's step holds); `crashed`: a step died, « Reprendre » runs it on;
`done`: the queue went through), the progress through the queue, the current feedback and its proposal's place
among its proposals, what the PO was told of each feedback taken, the tally of her decisions, the feedback
passed over because another person held them, and how many feedback a new session would take: the new ones
(`unread`, the default scope) and the partial ones (`partial`).
"""

import logging
import time
from collections.abc import Sequence
from dataclasses import replace
from typing import Any, cast

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, StateSnapshot
from pydantic import BaseModel

from app.analysis.context import RUN_GRAPH
from app.analysis.guided.decisions import card_answered, edit_args, need_edited
from app.analysis.guided.graph import (
    GRAPH_NAME,
    SESSION,
    Claimed,
    GuidedContext,
    GuidedDecision,
    GuidedState,
    PauseReason,
    Seen,
    Stage,
    StageAnswer,
    build_graph,
    route_words,
)
from app.analysis.guided.queue import Note, Progress, Scope, progress, queue_of
from app.analysis.guided.routing import Drafted, NeedRoute, choose
from app.analysis.guided.states import FeedbackFacts, status_counts
from app.runtime.call_numbers import CallNumbers
from app.runtime.calls import CallLog
from app.runtime.guided.status import Status, status_of, waiting_for
from app.runtime.guided.steps import Busy, exclusive, gates_here, is_running, waits_for_model
from app.runtime.outcome import s1_alarms, severities_before
from app.runtime.recorder import StepRecorder
from app.runtime.work import work_of

# The shared guided loop (`app/runtime/guided/`, rev 2 layer 4b): read from here by the chat's port, the
# Flux panel's routes and their tests, as before it moved.
__all__ = ["Busy", "Status", "is_running", "status_of", "waiting_for", "waits_for_model"]

log = logging.getLogger(__name__)

SEEN_SHOWN = 8  # the last feedback taken, listed under the panel's current one
# A step goes through at most a few feedback (`graph.QUIET_LIMIT`) and their proposals; the default limit (25
# supersteps) is enough, this leaves room.
RECURSION_LIMIT = 200

Given = GuidedState | Command[Any] | None  # a new session's input, a resume, or None: on from the checkpoint
_gates_here = gates_here  # the locks of this event loop (`runtime.guided.steps`)


def session_of(username: str, owner: str) -> str:
    """The thread of `username`'s session: the owner keeps the one from before rev 2 (ADR-116)."""
    return SESSION if username == owner else f"{SESSION}:{username}"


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
    # Of the taken feedback's needs, those set aside now (« Parmi eux : {l} gardés pour plus tard, {s} sans
    # suite. »): read from the rows, so a need set aside then placed meanwhile is not counted.
    later: int = 0
    excluded: int = 0


def found_in(seen: list[Seen], facts: Sequence[FeedbackFacts] = ()) -> Found:
    taken = {s["feedback_id"] for s in seen}
    aside = [n for f in facts if f.id in taken for n in f.needs if n.request_id is None]
    return Found(
        feedback=len(seen),
        needs=sum(s.get("needs", 0) for s in seen),
        joins=sum(s.get("joins", 0) for s in seen),
        creates=sum(s.get("creates", 0) for s in seen),
        flagged=[s["feedback_id"] for s in seen if "flagged" in s["notes"]],
        later=sum(1 for n in aside if n.later and not n.excluded),
        excluded=sum(1 for n in aside if n.excluded),
    )


class GuidedView(BaseModel):
    status: Status
    unread: int  # the new feedback now (never read, or a need undecided): what a new session would queue
    partial: int = 0  # the partial feedback now (a need « plus tard », the others decided)
    progress: Progress | None = None
    feedback_id: int | None = None  # the feedback being analysed
    proposal_id: int | None = None  # the proposal on screen (`waiting`, or `paused` by the PO over one)
    step: int = 0  # its place among the current feedback's proposals, from 1
    steps: int = 0  # the current feedback's proposals, made and still to make
    notes: list[Note] = []  # what the PO is told of the current feedback besides its proposals
    reread_failed: bool = False  # « Réanalyser » could not read it again: the card on screen still waits
    seen: list[Seen] = []  # the last feedback taken, newest first
    found: Found = Found()  # what René found over the session (`found.feedback`: every feedback taken)
    tally: dict[str, int] = {}  # the PO's decisions over the session, by outcome
    claimed: list[Claimed] = []  # passed over: another person's session held them
    pause: PauseView | None = None
    run_id: int | None = None  # the last step's run (its call log, in the console)
    # `running`, and waiting for the model another person's step holds: it starts as soon as the model is free
    waiting_model: bool = False
    aside: int = 0  # the needs the PO's last answer set aside (« Plus tard », « Sans suite », « Passer »)
    # The PO's last answer found the feedback taken by another person: nothing was applied (« Un autre
    # utilisateur vient de décider ce besoin »).
    by_other: bool = False
    # The two-step analysis (ADR-127): the step on screen (`needs`, `routes`; None: a proposal, or none),
    # the routes card's lines and René's drafts, and the feedback « Retour suivant » takes next.
    stage: Stage | None = None
    routes: list[NeedRoute] = []
    drafted: list[Drafted] = []
    next_feedback: int | None = None


# ── Reading the session ─────────────────────────────────────────────────────────────────────────────


def _graph(ctx: GuidedContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=ctx.checkpointer, name=GRAPH_NAME)


def _config(ctx: GuidedContext, callbacks: list[BaseCallbackHandler] | None = None) -> RunnableConfig:
    config: RunnableConfig = {"configurable": {"thread_id": ctx.session}, "recursion_limit": RECURSION_LIMIT}
    if callbacks:
        config["callbacks"] = callbacks
    return config


def view_of(
    snapshot: StateSnapshot,
    unread: int,
    run_id: int | None = None,
    *,
    partial: int = 0,
    running: bool = False,
    waiting_model: bool = False,
    facts: Sequence[FeedbackFacts] = (),
) -> GuidedView:
    status = status_of(snapshot, running)
    waiting_model = waiting_model and status == "running"
    if status == "idle":
        return GuidedView(status=status, unread=unread, partial=partial, run_id=run_id)
    values = cast(GuidedState, snapshot.values)
    waiting = waiting_for(snapshot)
    feedback_id = values.get("feedback_id")
    seen = values.get("seen", [])
    current = seen[-1] if seen and seen[-1]["feedback_id"] == feedback_id else None
    proposed = values.get("proposed", 0)
    on_card = status in ("waiting", "paused")
    pause = None
    if waiting is not None and waiting["kind"] == "paused":
        pause = PauseView(reason=waiting["reason"], detail=waiting.get("detail"))
    stage = values.get("stage") if on_card else None
    queue, cursor = values.get("queue", []), values.get("cursor", 0)
    return GuidedView(
        status=status,
        unread=unread,
        partial=partial,
        progress=progress(values.get("queue", []), values.get("cursor", 0)),
        feedback_id=None if status == "done" else feedback_id,
        proposal_id=values.get("proposal_id") if on_card else None,
        step=proposed if values.get("proposal_id") is not None else 0,
        steps=proposed + len(values.get("drafts", [])),
        notes=[] if current is None else current["notes"],
        reread_failed=on_card and values.get("reread_failed", False),
        seen=list(reversed(seen[-SEEN_SHOWN:])),
        found=found_in(seen, facts),
        tally=values.get("tally", {}),
        claimed=values.get("claimed", []),
        pause=pause,
        run_id=run_id,
        waiting_model=waiting_model,
        aside=values.get("aside", 0),
        by_other=values.get("by_other", False),
        stage=stage,
        routes=[NeedRoute.model_validate(r) for r in values.get("routes", [])] if stage == "routes" else [],
        drafted=[Drafted.model_validate(d) for d in values.get("drafted", [])] if stage == "routes" else [],
        next_feedback=queue[cursor] if status != "done" and cursor < len(queue) else None,
    )


async def session_view(
    ctx: GuidedContext, run_id: int | None = None, *, stepping: bool = False
) -> GuidedView:
    """The session now; `stepping`: asked by the step itself, once its graph stopped (not `running`)."""
    snapshot = await _graph(ctx).aget_state(_config(ctx))
    facts = await ctx.facts.facts()
    return view_of(
        snapshot,
        len(queue_of(facts)),
        run_id,
        partial=status_counts(facts)["partial"],
        running=not stepping and is_running(ctx.session),
        waiting_model=not stepping and waits_for_model(ctx.session),
        facts=facts,
    )


# ── Moving it on: one step, one run ─────────────────────────────────────────────────────────────────


async def _step_once(ctx: GuidedContext, given: Given) -> GuidedView:
    """Runs the graph until it waits for the PO again or ends, as one recorded run. The run row is closed
    whatever happens; an error leaves the session `crashed` (logged, and in the run row) and is answered as
    the session's view, a cancellation is passed on."""
    llm = await ctx.analysis.router.for_graph(RUN_GRAPH)  # the analysis's model, pinned for the step
    run_id = await ctx.analysis.runs.start_run(llm.provider, llm.model_name)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    numbers = CallNumbers()  # one `seq` per call, in the call log and the work log alike
    if ctx.analysis.calls is not None:
        callbacks.append(CallLog(run_id, ctx.analysis.calls, numbers=numbers))
    before = await severities_before(ctx.analysis.outcome)  # a decision may make a bug S1 (LB.5)
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        # The step's work log: the stages it runs on its feedback tell it, under the step's own run.
        async with work_of(run_id, GRAPH_NAME, ctx.analysis.works, numbers) as (work, handlers):
            analysis = replace(ctx.analysis, router=llm, run_id=run_id, work=work)
            stepped = replace(ctx, analysis=analysis)
            await _graph(ctx).ainvoke(given, _config(ctx, [*callbacks, *handlers]), context=stepped)
    except BaseException as e:
        await ctx.analysis.runs.finish_run(
            run_id, {"error": f"{type(e).__name__}: {e}"[:500], "steps": steps(), "status": "crashed"}
        )
        if not isinstance(e, Exception):  # a cancellation, an exit: not ours to swallow
            raise
        log.exception("a step of the guided analysis died (%s)", ctx.session)
        return await session_view(ctx, run_id, stepping=True)
    view = await session_view(ctx, run_id, stepping=True)
    stats = view.model_dump(mode="json", include={"status", "feedback_id", "proposal_id", "tally"})
    seconds = round(time.perf_counter() - started, 2)
    if alarms := await s1_alarms(ctx.analysis.outcome, before):
        stats["alarms"] = alarms  # a quiet run, but its alarm is told (`db/runs.end_event`)
    await ctx.analysis.runs.finish_run(run_id, stats | {"seconds": seconds, "steps": steps()})
    return view


async def _exclusive(ctx: GuidedContext, given: Given) -> GuidedView:
    """The step, alone in its session, after any other session's model job, in a task the caller's
    cancellation does not reach (`runtime.guided.steps.exclusive`). Refused first in the analysis's own
    words, as the panel's 409 says them."""
    if is_running(ctx.session):
        raise Busy("a step of the guided analysis is running")
    return await exclusive(ctx.session, lambda: _step_once(ctx, given))


async def _snapshot(ctx: GuidedContext) -> StateSnapshot:
    return await _graph(ctx).aget_state(_config(ctx))


async def start(
    ctx: GuidedContext,
    first: int | None = None,
    *,
    scope: Scope = "new",
    named: list[int] | None = None,
    again: bool = False,
) -> GuidedView:
    """A new session, run to its first proposal, over `scope` (the new feedback by default, or the partial
    ones), or over the feedback `named` only, in that order, read or not (`again`: read again, as the PO
    asked: « je le réanalyse ? » « oui »); `first` (a feedback id) is read
    before the others (Flux's « Recevoir un retour client »). A session that waits (a proposal on screen, or
    paused) is answered as it is: « Reprendre » continues it; one that crashed is run on. Raises `Busy` while
    a step of the session runs."""
    status = status_of(await _snapshot(ctx), is_running(ctx.session))
    if status in ("waiting", "paused"):
        return await session_view(ctx)
    if status == "crashed":
        return await _exclusive(ctx, None)
    given: GuidedState = {
        "first": first,
        "scope": scope,
        "named": list(named or []),
        "again": list(named or []) if again else [],
    }
    return await _exclusive(ctx, given)


async def decide(ctx: GuidedContext, decision: GuidedDecision | StageAnswer) -> GuidedView:
    """The PO's answer to the proposal on screen, then on to the next. Another proposal's answer resumes
    nothing. Raises `TitleRefused`, `EditRefused` (an edit refused before anything runs), `ChoiceRefused` (a
    « oui » to a card that needs « plus tard » or « sans suite »), `NeedEditRefused`, `RouteRefused`,
    `Busy`."""
    if isinstance(decision, StageAnswer):
        return await answer_stage(ctx, decision)
    waiting = waiting_for(await _snapshot(ctx))
    if waiting is None or waiting["kind"] != "proposal" or waiting["proposal_id"] != decision.proposal_id:
        return await session_view(ctx)
    if decision.action in ("apply", "edit"):  # the card René's replaced it with, if he did (`ChoiceRefused`)
        card, _ = await card_answered(ctx.changes, decision.proposal_id)
        await ctx.changes.check_decision(card, decision.change_decision())
    if decision.action == "edit_need":  # NeedEditRefused: which need, or its words, not right
        need = await need_edited(ctx.changes, decision.proposal_id, decision.need)
        edit_args(need, decision.statement, decision.kind)
    return await _exclusive(ctx, Command(resume=decision.model_dump(mode="json")))


async def answer_stage(ctx: GuidedContext, answer: StageAnswer) -> GuidedView:
    """The PO's answer to a step of the two-step analysis; one to a card no longer on screen (another
    feedback, the other step) resumes nothing. A need's route is checked first (`RouteRefused`)."""
    snapshot = await _snapshot(ctx)
    waiting = waiting_for(snapshot)
    if waiting is None or waiting["kind"] != answer.stage or waiting.get("feedback_id") != answer.feedback_id:
        return await session_view(ctx)
    if answer.route is not None:
        routes = [NeedRoute.model_validate(r) for r in cast(GuidedState, snapshot.values).get("routes", [])]
        choose(routes, answer.route, await route_words(ctx.analysis, answer.feedback_id))
    return await _exclusive(ctx, Command(resume=answer.model_dump(mode="json")))


async def go_on(ctx: GuidedContext) -> GuidedView | None:
    """René's card replaced the one the session waits on (`Changes._replace`), and the PO decided his on its
    own (its card's buttons, `POST /proposals/{id}/decision`): the session goes on to the next card, counting
    how his ended (`apply_decision` answers the session's card through his). None when the session does not
    wait on a card replaced so, or the card that replaced it still waits. Raises `Busy`."""
    waiting = waiting_for(await _snapshot(ctx))
    if waiting is None or waiting["kind"] != "proposal" or waiting.get("proposal_id") is None:
        return None
    proposal_id = int(waiting["proposal_id"])
    card, replaced = await card_answered(ctx.changes, proposal_id)
    found = await ctx.changes.proposal(card) if replaced else None
    if found is None or found.status == "waiting" or found.id == proposal_id:
        return None
    answer = GuidedDecision(
        proposal_id=proposal_id, action="reject"
    )  # the card is closed: it decides nothing
    return await _exclusive(ctx, Command(resume=answer.model_dump(mode="json")))


async def resume(ctx: GuidedContext, next: int | None = None) -> GuidedView:
    """« Reprendre »: a paused session goes on where it stopped, `next` (a feedback the PO named) taken after
    the current one; a crashed one runs on from its last checkpoint (`next` is not taken then: name it again
    on the next card); any other session is answered as it is."""
    status = status_of(await _snapshot(ctx), is_running(ctx.session))
    if status == "crashed":
        return await _exclusive(ctx, None)
    if status != "paused":
        return await session_view(ctx)
    return await _exclusive(ctx, Command(resume={"action": "resume", "next": next}))
