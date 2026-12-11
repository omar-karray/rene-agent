"""The `changes` graph (René v2 P3, ADR-063): one proposal René made in the chat, waiting for the PO.

  START ─ load_proposal ─ await_decision ⏸ ─ apply_decision ─ END

The same shape as `stories` (hard rule 4's pattern, extended from Plane to the analysis): code writes the
proposal (`Changes.propose_rename`, from the chat's `propose_rename` tool), this graph pauses at an
`interrupt()`, and only the PO's decision resumes it: `POST /proposals/{id}/decision` (the card's buttons) or
a typed « oui » / « non » the chat reads by code (`domain.changes.typed_decision`). No model is called here
and no model-visible tool can resume it.

- `load_proposal` (code): the proposal as the card shows it, the interrupt's payload.
- `await_decision`: `interrupt()` and nothing else (LangGraph runs an interrupted node again from its start on
  resume); the PO's `Decision` comes back as its return value.
- `apply_decision` (code): `Changes.decide`, one transaction: applied (actor `rene`, via `chat`), rejected,
  or stale when the target changed since.

One thread per proposal, `proposal-<id>`, checkpointed in Postgres with the stories' checkpointer: a waiting
proposal survives a restart, and `make demo-bake` keeps it with the checkpoint tables. A second decision finds
the proposal decided and returns its outcome without touching the graph (`resume_review`), so a double click
writes once. A card closed because the PO made its change on a page (`done`, « déjà fait par vous ») refuses
every decision (`ProposalClosed`, the route's 409): its graph stays paused and is never resumed.
"""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, TypedDict, cast

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt

from app.changes.service import Changes, Decision, ProposalClosed, ProposalNotFound, ProposalView

log = logging.getLogger(__name__)

# Who is told of a card the PO decided (`ChangesContext.after`). The change service names no listener: the
# app's assembly registers one (`main.py`: the guided analysis, which sits on top of this service).
After = Callable[[ProposalView], Awaitable[None]]

THREAD_PREFIX = "proposal-"


class NotWaiting(RuntimeError):
    """The proposal waits, but no graph is paused for it (its checkpoint is gone)."""


class ChangesState(TypedDict, total=False):
    proposal_id: int
    proposal: dict[str, Any]  # ProposalView, as JSON: the card the PO decides on
    decision: dict[str, Any]  # Decision, as JSON
    outcome: dict[str, Any]  # ProposalView once decided


@dataclass(frozen=True)
class ChangesContext:
    changes: Changes
    checkpointer: BaseCheckpointSaver[Any]
    # Told each card the PO decided here: René's card that replaced the guided analysis's (rev 2 layer 4a, the
    # owner's decision 2) lets that session go on (registered by `main.py`). Best effort: what it raises is
    # logged, never the PO's decision's error.
    after: After | None = None


Context = Runtime[ChangesContext]


async def load_proposal(state: ChangesState, runtime: Context) -> ChangesState:
    view = await runtime.context.changes.proposal(state["proposal_id"])
    if view is None:
        raise ProposalNotFound(f"proposal {state['proposal_id']} does not exist")
    return {"proposal": view.model_dump(mode="json")}


async def await_decision(state: ChangesState) -> ChangesState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt(state["proposal"])
    return {"decision": Decision.model_validate(answer).model_dump(mode="json")}


async def apply_decision(state: ChangesState, runtime: Context) -> ChangesState:
    decision = Decision.model_validate(state["decision"])
    thread_id = state["proposal"].get("thread_id")  # decided on the card, in the conversation that shows it
    view = await runtime.context.changes.decide(
        state["proposal_id"], decision, actor="rene", via="chat", thread_id=thread_id
    )
    return {"outcome": view.model_dump(mode="json")}


def build_graph() -> StateGraph[ChangesState, ChangesContext, ChangesState, ChangesState]:
    graph = StateGraph(ChangesState, context_schema=ChangesContext)
    graph.add_node("load_proposal", load_proposal)
    graph.add_node("await_decision", await_decision)
    graph.add_node("apply_decision", apply_decision)
    graph.add_edge(START, "load_proposal")
    graph.add_edge("load_proposal", "await_decision")
    graph.add_edge("await_decision", "apply_decision")
    graph.add_edge("apply_decision", END)
    return graph


GRAPH = build_graph().compile(name="changes")  # drawn by the console; runs compile with the checkpointer


# ── Opening and deciding ────────────────────────────────────────────────────────────────────────────


def thread_of(proposal_id: int) -> str:
    return f"{THREAD_PREFIX}{proposal_id}"


def _graph(context: ChangesContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=context.checkpointer, name="changes")


def _config(proposal_id: int) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_of(proposal_id)}}


async def open_review(context: ChangesContext, proposal_id: int) -> ProposalView:
    """Runs a written proposal's graph to its interrupt. Called again for a proposal already open (the same
    proposal asked twice), it leaves the paused graph as it is."""
    graph, config = _graph(context), _config(proposal_id)
    if not (await graph.aget_state(config)).values:
        await graph.ainvoke({"proposal_id": proposal_id}, config, context=context)
    view = await context.changes.proposal(proposal_id)
    assert view is not None  # read by `load_proposal` just before
    return view


_locks: dict[int, asyncio.Lock] = {}  # one decision at a time per proposal, in this process


async def resume_review(context: ChangesContext, proposal_id: int, decision: Decision) -> ProposalView:
    """The PO's decision. A decided proposal answers its outcome and nothing runs; a waiting one resumes its
    graph. A card the PO did on a page meanwhile (`done`) is refused: it can no longer be applied. Raises
    `ProposalNotFound`, `ProposalClosed`, `TitleRefused` (an edited title), `NotWaiting`."""
    await context.changes.check_decision(proposal_id, decision)
    async with _locks.setdefault(proposal_id, asyncio.Lock()):
        view = await context.changes.proposal(proposal_id)
        if view is None:
            raise ProposalNotFound(f"proposal {proposal_id} does not exist")
        if view.status == "done":
            raise ProposalClosed(view)
        if view.status != "waiting":
            return view
        graph, config = _graph(context), _config(proposal_id)
        if not (await graph.aget_state(config)).interrupts:
            raise NotWaiting(f"proposal {proposal_id} waits, but its graph is not paused")
        state = cast(
            ChangesState,
            await graph.ainvoke(Command(resume=decision.model_dump(mode="json")), config, context=context),
        )
        outcome = ProposalView.model_validate(state["outcome"])
    if context.after is not None:
        try:
            await context.after(outcome)
        except Exception:
            log.exception("after deciding proposal %s, its follower failed", proposal_id)
    return outcome
