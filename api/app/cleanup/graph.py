"""The guided cleanup's graph (LT 5c): one person's queue of candidates, each a card the PO decides at an
`interrupt()`. Code only: no node calls a model.

    START ─ load_candidates ─ propose_card ─┬─ await_decision ⏸ ─ apply_decision ─┬─ propose_card (next)
                                            └─ END (none left)                     └─ pause_session ⏸ (stop)
    pause_session ─ await_decision | propose_card   (« Reprendre »: where it left off)

- `load_candidates` (code): the backlog read, its candidates in their fixed order (`candidates.py`), minus
  those the PO ignored in an earlier session on this thread (`ignored`, kept from one session to the next);
  the tally at zero; what was found, by kind.
- `propose_card` (code): the next candidate's card (`cards.card_of`), proposed through the change service in
  the conversation that drives the step. A candidate whose objects changed since it was found (a request a
  merge above absorbed, a request no longer thin, a need placed meanwhile) or that the service refuses (a
  story or the PO's priority holds the request) is passed over, `moot`, not shown: the PO decides what still
  holds. None left: END.
- `await_decision`: `interrupt()` and nothing else (LangGraph runs an interrupted node again from its start).
- `apply_decision` (code): Appliquer, Modifier (a new request's title), Ignorer (the card closed, the
  candidate remembered: not proposed again), Passer (the card closed, back next time), Plus tard / Sans suite
  (a « Pas une demande » card applied with that choice for its need; a new request's card: its need set aside
  so), all through the change service, actor `rene`, via `chat`; « Arrêter » pauses with the card waiting.
- `pause_session`: `interrupt()`; « Reprendre » goes back to the card on screen, or to the queue.

Node, action and outcome names are added, never renamed: a session checkpointed before resumes. No node writes
PO-shaped data but `apply_decision`, and only on the PO's resume (hard rule 4's spirit).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, TypedDict, get_args

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, model_validator

from app.activity.scope import LOCAL
from app.changes.cleanup import RequestFacts
from app.changes.service import Changes, Decision, ProposalView
from app.cleanup.candidates import KINDS, Candidate, candidates_of
from app.cleanup.cards import NoCard, card_of
from app.cleanup.facts import Backlog, BacklogReader
from app.domain.changes import OperationRefused, TargetNotFound, TitleRefused
from app.runtime.guided.queue import tally_with

GRAPH_NAME = "guided_cleanup"
SESSION = "guided-cleanup"  # each person's session's thread is `guided-cleanup:<username>`

# The PO's answers to the card on screen: Appliquer, Modifier (a new request's title), Ignorer, Passer, Plus
# tard, Sans suite (a need's fate), Arrêter. Added, never renamed.
Action = Literal["apply", "edit", "reject", "skip", "later", "excluded", "stop"]
# What became of a card: applied as proposed, with the PO's title, ignored (remembered), passed (back next
# time), its need kept « plus tard » or classed « sans suite », stale (its rows changed before the click), or
# done (the PO made that change on a page meanwhile, « déjà fait par vous »). Added, never renamed.
Outcome = Literal["applied", "edited", "rejected", "skipped", "later", "excluded", "stale", "done"]
OUTCOMES: tuple[Outcome, ...] = get_args(Outcome)
ResumeAt = Literal["await_decision", "propose_card"]


class CleanupDecision(BaseModel):
    """The PO's answer to the card on screen (`proposal_id`: a second click on a card already decided resumes
    nothing); `title` with Modifier only."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: int
    action: Action
    title: str | None = None

    @model_validator(mode="after")
    def _title_with_edit(self) -> "CleanupDecision":
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        return self

    def change_decision(self) -> Decision:
        """The change service's decision on the card: Ignorer and Passer close it unapplied; Plus tard and
        Sans suite are applied by `apply_decision` with their choice."""
        match self.action:
            case "apply":
                return Decision(action="apply")
            case "edit":
                return Decision(action="edit", title=self.title)
            case "later" | "excluded":
                return Decision(action="apply", choice=self.action)
            case _:
                return Decision(action="reject")


class Last(TypedDict):
    """The card the PO's last answer decided: its proposal, how it ended, and the candidate it was."""

    proposal_id: int
    outcome: Outcome
    candidate: dict[str, Any]


class CleanupState(TypedDict, total=False):
    queue: list[dict[str, Any]]  # the candidates, in order (`Candidate`, as JSON)
    cursor: int  # how many of the queue were taken
    candidate: dict[str, Any] | None  # the one whose card waits
    proposal_id: int | None  # its card
    taken: int  # the candidates whose card was shown (the PO's « point 2 sur 5 »)
    found: dict[str, int]  # the candidates found at the start, by kind
    tally: dict[str, int]  # the PO's decisions over the session, by outcome
    moot: int  # candidates passed over because their objects changed since they were found
    ignored: list[str]  # the candidates the PO ignored, by key: never proposed again on this thread
    decision: dict[str, Any]  # the PO's last answer (`CleanupDecision`, as JSON)
    last: Last | None  # the card that answer decided
    paused: bool  # « Arrêter »: the session waits at `pause_session`
    resume_at: ResumeAt | None  # where « Reprendre » goes


@dataclass(frozen=True)
class CleanupContext:
    """What the graph talks to: the change service that proposes and applies the cards, the checkpointer that
    keeps the session across steps, the backlog reader, the clock (`DEMO_NOW`), whose session it is
    (`username`, `session`: its thread), and the conversation that drives the step (its cards are that
    thread's)."""

    changes: Changes
    checkpointer: BaseCheckpointSaver[Any]
    backlog: BacklogReader
    clock: Callable[[], datetime]
    username: str = LOCAL
    session: str = SESSION
    thread_id: str | None = None


Context = Runtime[CleanupContext]


def session_of(username: str) -> str:
    return f"{SESSION}:{username}"


# ── The queue ───────────────────────────────────────────────────────────────────────────────────────


async def load_candidates(state: CleanupState, runtime: Context) -> CleanupState:
    """A fresh session: every key set but `ignored`, which the thread keeps from one session to the next."""
    ctx = runtime.context
    ignored = state.get("ignored", [])
    queue = candidates_of(await ctx.backlog.backlog(), now=ctx.clock(), ignored=ignored)
    return {
        "queue": [c.model_dump(mode="json") for c in queue],
        "cursor": 0,
        "candidate": None,
        "proposal_id": None,
        "taken": 0,
        "found": {kind: sum(1 for c in queue if c.kind == kind) for kind in KINDS},
        "tally": {outcome: 0 for outcome in OUTCOMES},
        "moot": 0,
        "ignored": ignored,
        "last": None,
        "paused": False,
        "resume_at": None,
    }


def still_holds(candidate: Candidate, backlog: Backlog) -> bool:
    """Whether what made the candidate is still so in the backlog read now (the module's note)."""
    requests: dict[int, RequestFacts] = {r.id: r for r in backlog.requests}
    match candidate.kind:
        case "duplicate":
            return candidate.subject in requests and candidate.into in requests
        case "thin_request":
            return candidate.subject in requests and requests[candidate.subject].needs == 1
        case "thin_theme":
            sizes = {t.id: t.requests for t in backlog.themes}
            return sizes.get(candidate.subject) == candidate.requests and (
                candidate.into is None or candidate.into in sizes
            )
        case "homeless_need" | "waiting_need":
            return candidate.subject in backlog.needs


async def propose_card(state: CleanupState, runtime: Context) -> CleanupState:
    """The next candidate that still holds, as a card in the driving conversation; none left: no card."""
    ctx = runtime.context
    queue, cursor, moot = state.get("queue", []), state.get("cursor", 0), state.get("moot", 0)
    backlog = await ctx.backlog.backlog() if cursor < len(queue) else Backlog()
    while cursor < len(queue):
        candidate, cursor = Candidate.model_validate(queue[cursor]), cursor + 1
        if not still_holds(candidate, backlog):
            moot += 1
            continue
        try:
            card = card_of(candidate, dict(backlog.needs))
            view = await ctx.changes.propose(card, thread_id=ctx.thread_id)
        except (NoCard, TargetNotFound, OperationRefused, TitleRefused):
            moot += 1
            continue
        return {
            "cursor": cursor,
            "candidate": candidate.model_dump(mode="json"),
            "proposal_id": view.id,
            "taken": state.get("taken", 0) + 1,
            "moot": moot,
        }
    return {"cursor": cursor, "candidate": None, "proposal_id": None, "moot": moot}


def after_propose_card(state: CleanupState) -> str:
    return "await_decision" if state.get("proposal_id") is not None else END


# ── One card at a time ──────────────────────────────────────────────────────────────────────────────


async def await_decision(state: CleanupState) -> CleanupState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt({"kind": "proposal", "proposal_id": state.get("proposal_id")})
    return {"decision": CleanupDecision.model_validate(answer).model_dump(mode="json")}


def outcome_of(decision: CleanupDecision, view: ProposalView) -> Outcome:
    if view.status == "applied":
        if decision.action in ("later", "excluded"):
            return decision.action
        return "edited" if decision.action == "edit" else "applied"
    if view.status in ("stale", "done"):
        return view.status
    match decision.action:
        case "skip":
            return "skipped"
        case "later" | "excluded":  # a new request's card: its need set aside, the card closed unapplied
            return decision.action
        case _:
            return "rejected"


async def _decided(ctx: CleanupContext, decision: CleanupDecision) -> ProposalView:
    """The card decided through the change service (one transaction, idempotent): Plus tard / Sans suite
    apply a « Pas une demande » card with that choice, and set a new request's need aside."""
    card = decision.proposal_id
    if decision.action in ("later", "excluded"):
        found = await ctx.changes.proposal(card)
        if found is not None and found.operation == "create":
            view, _ = await ctx.changes.set_aside(
                card, decision.action, actor="rene", via="chat", thread_id=ctx.thread_id
            )
            return view
    return await ctx.changes.decide(
        card, decision.change_decision(), actor="rene", via="chat", thread_id=ctx.thread_id
    )


async def apply_decision(state: CleanupState, runtime: Context) -> CleanupState:
    """The PO's answer applied (the module's note); « Arrêter » pauses with the card still waiting."""
    ctx = runtime.context
    decision = CleanupDecision.model_validate(state["decision"])
    if decision.action == "stop":
        return {"paused": True}
    view = await _decided(ctx, decision)
    outcome = outcome_of(decision, view)
    candidate = state.get("candidate") or {}
    ignored = state.get("ignored", [])
    if outcome == "rejected" and candidate:
        ignored = [*ignored, Candidate.model_validate(candidate).key]
    last: Last = {"proposal_id": view.id, "outcome": outcome, "candidate": candidate}
    return {
        "tally": tally_with(state.get("tally", {}), outcome, OUTCOMES),
        "ignored": list(dict.fromkeys(ignored)),
        "last": last,
        "candidate": None,
        "proposal_id": None,
        "paused": False,
    }


def after_apply_decision(state: CleanupState) -> str:
    return "pause_session" if state.get("paused") else "propose_card"


async def pause_session(state: CleanupState) -> CleanupState:
    """Waits for « Reprendre ». Nothing before `interrupt()`: the node runs again from its start on resume."""
    interrupt({"kind": "paused", "reason": "po"})
    at: ResumeAt = "await_decision" if state.get("proposal_id") is not None else "propose_card"
    return {"paused": False, "resume_at": at, "last": None}


def after_pause_session(state: CleanupState) -> str:
    return state.get("resume_at") or "propose_card"


def build_graph() -> StateGraph[CleanupState, CleanupContext, CleanupState, CleanupState]:
    graph = StateGraph(CleanupState, context_schema=CleanupContext)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    for node in (load_candidates, propose_card, await_decision, apply_decision, pause_session):
        graph.add_node(node)
    graph.add_edge(START, "load_candidates")
    graph.add_edge("load_candidates", "propose_card")
    graph.add_conditional_edges("propose_card", after_propose_card, ["await_decision", END])
    graph.add_edge("await_decision", "apply_decision")
    graph.add_conditional_edges("apply_decision", after_apply_decision, ["propose_card", "pause_session"])
    graph.add_conditional_edges("pause_session", after_pause_session, ["await_decision", "propose_card"])
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)  # drawn by the console; the session compiles it with its saver
