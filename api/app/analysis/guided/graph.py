"""The guided analysis's graph (P7, G9): the unread feedback as a queue, each read, grounded and placed, each
placement a proposal the PO decides at an `interrupt()`.

    START ─ load_queue ─ pick_feedback ─┬─ read_feedback ─ ground_needs ─ place_needs ─ propose_placement ─┐
                                        ├─ pause_session ⏸ (quiet)                                        │
                                        └─ END (the queue is done)                                         │
    propose_placement ─┬─ await_decision ⏸ ─ apply_decision ─┬─ propose_placement (the next one)
                       └─ pick_feedback (none left)          ├─ read_feedback (« Réanalyser »)
                                                             └─ pause_session ⏸ (« Arrêter »)
    read_feedback, ground_needs, place_needs ── pause_session ⏸ (the model server stopped answering)
    pause_session ─ await_decision | read_feedback | pick_feedback   (« Reprendre »: where it left off)

- `load_queue` (code): the feedback never read, oldest first, the one the session was started on ahead
  (`queue.queue_of`, `first`); the session's tally at zero.
- `pick_feedback` (code): the next of the queue; END when none is left. Feedback with nothing to propose are
  passed over without stopping, `QUIET_LIMIT` at most in one step: then `pause_session`, which the panel
  resumes at once unless the PO pressed « Arrêter » (one step of the PO's never waits on many model calls).
- `read_feedback` (model): the reading stage's own graph on that one id (`analysis/graphs/read_feedback.py`):
  the same prompt, check, retry, delimiting and flag as the automated run. Saved as the run saves it: a
  reading is derived data; nothing the PO shapes is written here. Before it reads, it tells who listens
  (`GuidedContext.on_reading`: René's chat says « René lit FB-412 » and the feedback's panel waits for it).
  After « Réanalyser » it reads the feedback again (its needs replaced), unless the feedback holds a need the
  PO kept: then its open needs are placed again, and the PO is told (`kept`).
- `ground_needs` (model): the grounding stage's graph on that id, the same way.
- `place_needs` (code, and the model for a new request): `requests/place.place` on the feedback's open needs;
  what it would write becomes drafts (`drafts.drafts_of`), and what it leaves, notes (`queue.notes_of`). What
  it found is counted (`Seen`: needs, joins, new requests) for René to say it.
- `propose_placement` (code): the next draft written as a proposal (`Changes.propose`, `propose_new_request`);
  one whose rows changed since the placement is counted `stale` and passed over.
- `await_decision`: `interrupt()` and nothing else (LangGraph runs an interrupted node again from its start).
- `apply_decision` (code): Valider, Modifier (a new request's title), Ignorer through `Changes.decide`,
  actor `rene`, via `screen`; « Passer » ignores this proposal and the rest of the feedback; « Réanalyser »
  ignores them too and reads the feedback again; « Arrêter » pauses. A feedback the PO named meanwhile
  (`/analyser FB-412` while a card waited: `GuidedDecision.next`) is taken next (`queue.put_next`).
- `pause_session`: `interrupt()`; « Reprendre » goes back where the session stopped: the proposal on screen,
  the feedback the model server failed on (read again: each stage skips what it already did), or the queue.

No node writes PO-shaped data but `apply_decision`, and only on the PO's resume (hard rule 4's spirit). The
model never resumes anything: the panel's buttons do, and the chat's messages code reads (`session.py`,
`app/assistant/guided/`, TC.37).
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, NotRequired, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, model_validator

from app.analysis.context import AnalysisContext
from app.analysis.graphs import ground_needs as grounding
from app.analysis.graphs import read_feedback as reading
from app.analysis.guided.drafts import Draft, drafts_of
from app.analysis.guided.queue import (
    OUTCOMES,
    Note,
    Outcome,
    arrivals,
    counted,
    notes_of,
    put_next,
    queue_of,
)
from app.analysis.reading.select import Selection
from app.analysis.requests.place import place
from app.changes.service import Changes, Decision, ProposalView
from app.domain.changes import OperationRefused, TargetNotFound
from app.screens.provenance import GeneratedBy

GRAPH_NAME = "guided_analysis"  # the `run` rows of its steps, and the console's name for it
QUIET_LIMIT = 3  # feedback with nothing to propose passed over in one step before the session pauses
WRITE_PROMPT = "write_requests"  # the prompt that writes a new request (its card's provenance)

# The two stages' own graphs, run inside this one's nodes with no checkpointer of their own: they finish
# within their node, so there is nothing of theirs to resume.
READ = reading.build_graph().compile(checkpointer=False, name="read_feedback")
GROUND = grounding.build_graph().compile(checkpointer=False, name="ground_needs")

Action = Literal["apply", "edit", "reject", "skip", "reread", "stop"]
PauseReason = Literal["po", "provider", "quiet"]
ResumeAt = Literal["await_decision", "read_feedback", "pick_feedback"]


class GuidedDecision(BaseModel):
    """The PO's answer to the proposal on screen: Valider, Modifier (with her title), Ignorer, Passer (this
    feedback), Réanalyser (this feedback, read again), Arrêter (the session, until « Reprendre »).
    `proposal_id`: the card she answered, so a second click on a card already decided resumes nothing. `next`:
    a feedback she named while the card waited (`/analyser FB-412`), taken next."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: int
    action: Action
    title: str | None = None
    next: int | None = None

    @model_validator(mode="after")
    def _title_with_edit(self) -> "GuidedDecision":
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        return self

    def change_decision(self) -> Decision:
        """The change service's decision: « Passer » ignores the proposal on screen (« Arrêter » decides
        nothing: `apply_decision` pauses before)."""
        match self.action:
            case "apply" | "reject":
                return Decision(action=self.action)
            case "edit":
                return Decision(action="edit", title=self.title)
            case "skip" | "reread" | "stop":
                return Decision(action="reject")


class Seen(TypedDict):
    """A feedback the session took: how many proposals it made, and what else the PO was told; what René found
    in it (absent from a session checkpointed before they were counted: none)."""

    feedback_id: int
    proposals: int
    notes: list[Note]
    needs: NotRequired[int]  # its open needs, placed
    joins: NotRequired[int]  # of them, those that join a saved request (one proposal each)
    creates: NotRequired[int]  # the new requests René wrote for the others (one proposal each)


class Pause(TypedDict):
    reason: PauseReason
    detail: str | None
    resume_at: ResumeAt


class GuidedState(TypedDict, total=False):
    first: int | None  # the feedback the session was started on, read first (`session.start`); then cleared
    queue: list[int]  # the unread feedback when the session started, oldest first
    cursor: int  # how many of the queue were taken
    feedback_id: int | None  # the feedback being analysed
    read_failed: bool  # its reading was invalid twice: it stays unread
    reread: bool  # « Réanalyser »: read the current feedback again
    kept: bool  # it could not be read again: it holds a need the PO kept
    drafts: list[dict[str, Any]]  # its placements not proposed yet (`Draft`, as JSON)
    proposal_id: int | None  # the proposal waiting for the PO
    proposed: int  # proposals made for the current feedback
    seen: list[Seen]  # every feedback taken, in order
    tally: dict[str, int]  # the PO's decisions over the session, by outcome
    quiet: int  # feedback in a row with nothing to propose, in this step
    decision: dict[str, Any]  # the PO's last answer (`GuidedDecision`, as JSON)
    pause: Pause | None  # why the session waits at `pause_session`
    resume_at: ResumeAt | None  # where « Reprendre » goes


@dataclass(frozen=True)
class GuidedContext:
    """What the graph talks to: the analysis stages' context (its run id is the step's run), the change
    service that applies the PO's decisions, and the checkpointer that keeps the session across steps."""

    analysis: AnalysisContext
    changes: Changes
    checkpointer: BaseCheckpointSaver[Any]
    # Told the feedback about to be read (René's chat streams it: « René lit FB-412 »); None: no one listens.
    on_reading: Callable[[int], Awaitable[None]] | None = None


Context = Runtime[GuidedContext]


def _pause(reason: PauseReason, resume_at: ResumeAt, detail: str | None = None) -> GuidedState:
    return {"pause": {"reason": reason, "detail": detail, "resume_at": resume_at}}


def _requests(ctx: AnalysisContext) -> Any:
    if ctx.requests is None:
        raise RuntimeError("the guided analysis needs the request store")
    return ctx.requests


# ── The queue ───────────────────────────────────────────────────────────────────────────────────────


async def load_queue(state: GuidedState, runtime: Context) -> GuidedState:
    """A fresh session: every key set, so a session started on the thread of a finished one starts clean."""
    queue = queue_of(await runtime.context.analysis.readings.unread(), state.get("first"))
    return {
        "first": None,  # the thread keeps its keys: a later session must not inherit this one's start
        "queue": queue,
        "cursor": 0,
        "feedback_id": None,
        "drafts": [],
        "proposal_id": None,
        "proposed": 0,
        "seen": [],
        "tally": {outcome: 0 for outcome in OUTCOMES},
        "quiet": 0,
        "pause": None,
        "resume_at": None,
    }


async def pick_feedback(state: GuidedState, runtime: Context) -> GuidedState:
    """The next feedback of the queue; at its end, the feedback that arrived since join it (`arrivals`); none
    left, or `QUIET_LIMIT` passed over in this step: no feedback."""
    queue, cursor = state.get("queue", []), state.get("cursor", 0)
    joined: GuidedState = {}
    if cursor >= len(queue):
        queue = [*queue, *arrivals(await runtime.context.analysis.readings.unread(), queue)]
        if cursor >= len(queue):
            return {"feedback_id": None}
        joined = {"queue": queue}
    if state.get("quiet", 0) >= QUIET_LIMIT:
        return {"feedback_id": None, "quiet": 0} | _pause("quiet", "pick_feedback")
    return joined | {
        "feedback_id": queue[cursor],
        "cursor": cursor + 1,
        "read_failed": False,
        "reread": False,
        "kept": False,
        "drafts": [],
        "proposed": 0,
    }


def after_pick_feedback(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    return "read_feedback" if state.get("feedback_id") is not None else END


# ── One feedback: read, ground, place ───────────────────────────────────────────────────────────────


def _only(state: GuidedState) -> Selection:
    """The current feedback alone, as a stage's run input."""
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None  # routed here with one
    return Selection(ids=(feedback_id,))


async def read_feedback(state: GuidedState, runtime: Context) -> GuidedState:
    """The reading stage on this feedback alone; one already read is left as it is, unless the PO asked to
    read it again (« Réanalyser ») and its reading is not hers (it holds no need she kept)."""
    ctx = runtime.context
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None  # routed here with one
    again = state.get("reread", False)
    kept = again and not await ctx.analysis.readings.unread([feedback_id], again=True)
    if ctx.on_reading is not None:
        await ctx.on_reading(feedback_id)
    selection = Selection(ids=(feedback_id,), again=again and not kept)
    out = await READ.ainvoke({"selection": selection}, context=ctx.analysis)
    if out.get("stopped"):
        return _pause("provider", "read_feedback", str(out["stopped"]))
    return {"pause": None, "read_failed": bool(out.get("extract_failed")), "reread": False, "kept": kept}


async def ground_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """The grounding stage on this feedback's needs; needs already grounded are left as they are."""
    out = await GROUND.ainvoke({"selection": _only(state)}, context=runtime.context.analysis)
    if out.get("stopped"):
        return _pause("provider", "read_feedback", str(out["stopped"]))
    return {"pause": None}


def after_read_feedback(state: GuidedState) -> str:
    return "pause_session" if state.get("pause") else "ground_needs"


def after_ground_needs(state: GuidedState) -> str:
    return "pause_session" if state.get("pause") else "place_needs"


async def place_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """Where this feedback's open needs go, as drafts; nothing is written."""
    ctx = runtime.context.analysis
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None
    store = _requests(ctx)
    needs = await store.open_needs(feedback_ids=[feedback_id])
    placement = await place(
        store,
        ctx.router,
        [n.id for n in needs],
        on_call=lambda c: ctx.log_call(
            f"write_requests {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
        ),
    )
    if placement.stopped:
        return _pause("provider", "read_feedback", placement.stopped)
    written_by = GeneratedBy(
        provider=ctx.router.provider,
        model=ctx.router.model_name,
        run_id=ctx.run_id or None,
        at=None,
        prompts=[WRITE_PROMPT],
    )
    drafts = drafts_of(placement, written_by)
    notes = notes_of(
        placement,
        read_failed=state.get("read_failed", False),
        proposals=len(drafts),
        kept=state.get("kept", False),
    )
    seen: Seen = {
        "feedback_id": feedback_id,
        "proposals": len(drafts),
        "notes": notes,
        "needs": len(needs),
        "joins": sum(1 for d in drafts if d.operation == "place"),
        "creates": sum(1 for d in drafts if d.operation == "create"),
    }
    taken = state.get("seen", [])
    if taken and taken[-1]["feedback_id"] == feedback_id:  # read again: what René found now replaces it
        taken = taken[:-1]
    return {
        "drafts": [d.model_dump(mode="json") for d in drafts],
        "seen": [*taken, seen],
        "quiet": state.get("quiet", 0) + (0 if drafts else 1),
        "pause": None,
    }


# ── One proposal at a time ──────────────────────────────────────────────────────────────────────────


async def _propose(changes: Changes, draft: Draft) -> ProposalView:
    if draft.place is not None:
        return await changes.propose(draft.place, thread_id=None)
    assert draft.new is not None
    return await changes.propose_new_request(draft.new, thread_id=None, annex=draft.annex)


async def propose_placement(state: GuidedState, runtime: Context) -> GuidedState:
    """The next draft as a proposal; drafts whose rows changed since the placement are passed over, stale."""
    drafts = [Draft.model_validate(d) for d in state.get("drafts", [])]
    tally = state.get("tally", {})
    while drafts:
        draft, drafts = drafts[0], drafts[1:]
        try:
            view = await _propose(runtime.context.changes, draft)
        except (TargetNotFound, OperationRefused):
            tally = counted(tally, "stale")
            continue
        return {
            "proposal_id": view.id,
            "proposed": state.get("proposed", 0) + 1,
            "drafts": [d.model_dump(mode="json") for d in drafts],
            "tally": tally,
            "quiet": 0,
        }
    return {"proposal_id": None, "drafts": [], "tally": tally}


def after_place_needs(state: GuidedState) -> str:
    return "pause_session" if state.get("pause") else "propose_placement"


def after_propose_placement(state: GuidedState) -> str:
    return "await_decision" if state.get("proposal_id") is not None else "pick_feedback"


async def await_decision(state: GuidedState) -> GuidedState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt({"kind": "proposal", "proposal_id": state.get("proposal_id")})
    return {"decision": GuidedDecision.model_validate(answer).model_dump(mode="json")}


def outcome_of(decision: GuidedDecision, view: ProposalView) -> Outcome:
    if view.status == "applied":
        return "edited" if decision.action == "edit" else "applied"
    if view.status == "stale":
        return "stale"
    if decision.action in ("skip", "reread"):
        return "skipped" if decision.action == "skip" else "reread"
    return "rejected"


def _next(state: GuidedState, feedback_id: int | None) -> GuidedState:
    """The queue with the feedback the PO named taken next; nothing when she named none."""
    if feedback_id is None:
        return {}
    return {"queue": put_next(state.get("queue", []), state.get("cursor", 0), feedback_id)}


async def apply_decision(state: GuidedState, runtime: Context) -> GuidedState:
    """The PO's answer applied through the change service (one transaction, idempotent); « Arrêter » pauses
    with the proposal still waiting."""
    decision = GuidedDecision.model_validate(state["decision"])
    if decision.action == "stop":
        return _next(state, decision.next) | _pause("po", "await_decision")
    view = await runtime.context.changes.decide(
        decision.proposal_id, decision.change_decision(), actor="rene", via="screen"
    )
    update: GuidedState = _next(state, decision.next) | {
        "proposal_id": None,
        "tally": counted(state.get("tally", {}), outcome_of(decision, view)),
    }
    if decision.action == "skip":  # the rest of this feedback is passed over: its needs stay open
        update["drafts"] = []
    if decision.action == "reread":  # the rest is set aside too: René reads the feedback again
        update |= {"drafts": [], "proposed": 0, "reread": True}
    return update


def after_apply_decision(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    return "read_feedback" if state.get("reread") else "propose_placement"


async def pause_session(state: GuidedState) -> GuidedState:
    """Waits for « Reprendre ». Nothing before `interrupt()`: the node runs again from its start on resume."""
    pause = state.get("pause")
    assert pause is not None  # routed here with one
    answer = interrupt({"kind": "paused", **pause})
    named = answer.get("next") if isinstance(answer, dict) else None
    return _next(state, named) | {"pause": None, "resume_at": pause["resume_at"]}


def after_pause_session(state: GuidedState) -> str:
    return state.get("resume_at") or "pick_feedback"


def build_graph() -> StateGraph[GuidedState, GuidedContext, GuidedState, GuidedState]:
    graph = StateGraph(GuidedState, context_schema=GuidedContext)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    for node in (
        load_queue,
        pick_feedback,
        read_feedback,
        ground_needs,
        place_needs,
        propose_placement,
        await_decision,
        apply_decision,
        pause_session,
    ):
        graph.add_node(node)
    graph.add_edge(START, "load_queue")
    graph.add_edge("load_queue", "pick_feedback")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("pick_feedback", after_pick_feedback, ["read_feedback", "pause_session", END])
    graph.add_conditional_edges("read_feedback", after_read_feedback, ["ground_needs", "pause_session"])
    graph.add_conditional_edges("ground_needs", after_ground_needs, ["place_needs", "pause_session"])
    graph.add_conditional_edges("place_needs", after_place_needs, ["propose_placement", "pause_session"])
    graph.add_conditional_edges(
        "propose_placement", after_propose_placement, ["await_decision", "pick_feedback"]
    )
    graph.add_edge("await_decision", "apply_decision")
    graph.add_conditional_edges(
        "apply_decision", after_apply_decision, ["propose_placement", "read_feedback", "pause_session"]
    )
    graph.add_conditional_edges(
        "pause_session", after_pause_session, ["await_decision", "read_feedback", "pick_feedback"]
    )
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)  # drawn by the console; the session compiles it with its saver
