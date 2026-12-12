"""The guided cleanup as René's chat sees it (LT 5c): each person's session on the checkpointer, its view,
and the ways the PO moves it on: start, decide, resume. The loop is the guided analysis's
(`app/runtime/guided/`): one step at a time per session (`Busy`), a step that outlives the request that
started it, a crash seen (`crashed`, never read as `done`) and run on by « Reprendre » or a start.

**One session per person** (ADR-116's rule): `guided-cleanup:<username>`. A session that went through its
queue is done; starting again runs the graph from `load_candidates` on the same thread (a fresh queue, a fresh
tally, what the PO ignored kept). No step calls a model: steps never wait for the model gate.

**Idempotent decisions.** A decision names the card it answers: another card's answer resumes nothing, and
the change service applies a card once whatever happens.

**The view** says what the chat shows: the status (`idle`, `waiting`: a card on screen, `paused`, `running`,
`crashed`, `done`), the progress through the queue (the cards shown so far, `taken`, of `total`), the
candidate whose card waits and its card, what was found by kind, the tally, and the card the last answer
decided (`last`: the chat says what it did).
"""

import logging
from typing import Any, cast

from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, StateSnapshot
from pydantic import BaseModel

from app.changes.ops.base import ChoiceRefused
from app.cleanup.candidates import Candidate
from app.cleanup.graph import GRAPH_NAME, CleanupContext, CleanupDecision, CleanupState, Outcome, build_graph
from app.runtime.guided.queue import Progress
from app.runtime.guided.status import Status, status_of, waiting_for
from app.runtime.guided.steps import exclusive, is_running

log = logging.getLogger(__name__)

Given = CleanupState | Command[Any] | None
CHOOSING = frozenset({"delete", "create"})  # the cards « Plus tard » / « Sans suite » answer


class LastView(BaseModel):
    proposal_id: int
    outcome: Outcome
    candidate: Candidate | None = None


class CleanupView(BaseModel):
    status: Status
    progress: Progress | None = None  # `taken`: the cards shown so far; `left`: candidates not reached yet
    candidate: Candidate | None = None  # the one whose card waits (`waiting`, or `paused` over it)
    proposal_id: int | None = None
    found: dict[str, int] = {}  # the candidates found at the start, by kind
    tally: dict[str, int] = {}  # the PO's decisions over the session, by outcome
    moot: int = 0  # candidates passed over because their objects changed since they were found
    last: LastView | None = None  # the card the PO's last answer decided


def _graph(ctx: CleanupContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=ctx.checkpointer, name=GRAPH_NAME)


def _config(ctx: CleanupContext) -> RunnableConfig:
    return {"configurable": {"thread_id": ctx.session}}


async def _snapshot(ctx: CleanupContext) -> StateSnapshot:
    return await _graph(ctx).aget_state(_config(ctx))


def view_of(snapshot: StateSnapshot, *, running: bool = False) -> CleanupView:
    status = status_of(snapshot, running)
    if status == "idle":
        return CleanupView(status=status)
    values = cast(CleanupState, snapshot.values)
    queue = values.get("queue", [])
    cursor = values.get("cursor", 0)
    on_card = status in ("waiting", "paused")
    candidate = values.get("candidate") if on_card else None
    last = values.get("last")
    taken = values.get("taken", 0)
    return CleanupView(
        status=status,
        progress=Progress(total=taken + len(queue) - cursor, taken=taken, left=len(queue) - cursor),
        candidate=None if candidate is None else Candidate.model_validate(candidate),
        proposal_id=values.get("proposal_id") if on_card else None,
        found=values.get("found", {}),
        tally=values.get("tally", {}),
        moot=values.get("moot", 0),
        last=None
        if last is None
        else LastView(
            proposal_id=last["proposal_id"],
            outcome=last["outcome"],
            candidate=Candidate.model_validate(last["candidate"]) if last["candidate"] else None,
        ),
    )


async def session_view(ctx: CleanupContext) -> CleanupView:
    return view_of(await _snapshot(ctx), running=is_running(ctx.session))


async def _step(ctx: CleanupContext, given: Given) -> CleanupView:
    """Runs the graph until it waits for the PO again or ends, alone in its session (`Busy` otherwise). An
    error leaves the session `crashed` (logged by the caller's task) and is answered as the view."""

    async def run() -> CleanupView:
        try:
            await _graph(ctx).ainvoke(given, _config(ctx), context=ctx)
        except Exception:  # the session is `crashed`: « Reprendre » runs it on from its checkpoint
            log.exception("a step of the guided cleanup died (%s)", ctx.session)
        return view_of(await _snapshot(ctx))

    return await exclusive(ctx.session, run, model=False)


async def start(ctx: CleanupContext) -> CleanupView:
    """A new session, run to its first card. One that waits (a card on screen, or paused) is answered as it
    is: « Reprendre » continues it; one that crashed is run on. Raises `Busy` while a step runs."""
    status = status_of(await _snapshot(ctx), is_running(ctx.session))
    if status in ("waiting", "paused"):
        return await session_view(ctx)
    if status == "crashed":
        return await _step(ctx, None)
    return await _step(ctx, {})


async def check(ctx: CleanupContext, decision: CleanupDecision) -> None:
    """What is refused before anything runs: the change service's checks (an edit of a card with no title, a
    title refused), and « Plus tard » / « Sans suite » on a card that has no need to set aside
    (`ChoiceRefused`)."""
    if decision.action in ("later", "excluded"):
        card = await ctx.changes.proposal(decision.proposal_id)
        if card is not None and card.status == "waiting" and card.operation not in CHOOSING:
            raise ChoiceRefused(f"{card.operation} takes no « plus tard » / « sans suite » choice")
        return
    if decision.action in ("apply", "edit"):
        await ctx.changes.check_decision(decision.proposal_id, decision.change_decision())


async def decide(ctx: CleanupContext, decision: CleanupDecision) -> CleanupView:
    """The PO's answer to the card on screen, then on to the next. Another card's answer resumes nothing.
    Raises `ChoiceRefused`, `EditRefused`, `TitleRefused`, `Busy`."""
    waiting = waiting_for(await _snapshot(ctx))
    if waiting is None or waiting["kind"] != "proposal" or waiting["proposal_id"] != decision.proposal_id:
        return await session_view(ctx)
    await check(ctx, decision)
    return await _step(ctx, Command(resume=decision.model_dump(mode="json")))


async def resume(ctx: CleanupContext) -> CleanupView:
    """« Reprendre »: a paused session goes on where it stopped, a crashed one runs on from its last
    checkpoint; any other is answered as it is."""
    status = status_of(await _snapshot(ctx), is_running(ctx.session))
    if status == "crashed":
        return await _step(ctx, None)
    if status != "paused":
        return await session_view(ctx)
    return await _step(ctx, Command(resume={"action": "resume"}))
