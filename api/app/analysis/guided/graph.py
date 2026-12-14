"""The guided analysis's graph (P7, G9; rev 2, ADR-113, ADR-116, ADR-127): one person's queue of feedback,
each read, grounded, then analysed in two steps the PO settles at an `interrupt()` each: its needs (step 1),
then where each goes (step 2).

    START ─ load_queue ─ pick_feedback ─┬─ read_feedback ─ ground_needs ─ show_needs ─ await_needs ⏸ ─┐
                                        ├─ pause_session ⏸ (quiet)                                    │
                                        └─ END (the queue is done)                                     │
    settle_needs ─┬─ route_needs ─ await_routes ⏸ ─ settle_routes ─┬─ await_routes (a need's route)
                  ├─ read_feedback (« Réanalyser »)                ├─ pause_session ⏸ (done: « Retour
                  ├─ pick_feedback (« Plus tard », « Sortir »)     │   suivant » or « Arrêter là »)
                  └─ pause_session ⏸ (« Arrêter »)                 └─ pick_feedback (« Plus tard »)
    route_needs ─ explain_routes ─ await_routes   (René's why under each route, before the card waits)
    show_needs ── pick_feedback (nothing to settle: passed over, quiet)
    read_feedback ── await_needs ⏸ (« Réanalyser » failed: the needs card waits again)
    read_feedback, ground_needs, route_needs ── pause_session ⏸ (the model server stopped answering)
    pause_session ─ await_needs | await_routes | read_feedback | pick_feedback   (« Reprendre »)

    Before the two steps (ADR-127), one proposal at a time; kept so a session parked on a card resumes:
    place_needs ─ propose_placement ─┬─ await_decision ⏸ ─ apply_decision ─┬─ propose_placement
                                     └─ pick_feedback                       ├─ read_feedback | place_needs
                                                                            └─ pause_session ⏸

- `load_queue` (code): the session's scope from the feedback's states (`queue.queue_of`): the new ones (the
  default), the partial ones, or only the feedback the PO named, read or not; the one the session was started
  on ahead (`first`); never one « hors analyse »; the session's tally at zero.
- `pick_feedback` (code): frees the feedback it leaves, then claims the next of the queue (`claims.py`): one
  another person's session holds is passed over (`claimed`). END when none is left. Feedback with nothing to
  propose are passed over without stopping, `QUIET_LIMIT` at most in one step: then `pause_session`, which
  the panel resumes at once unless the PO pressed « Arrêter » (one step of the PO's never waits on many model
  calls).
- `read_feedback` (model): the reading stage's own graph on that one id (`analysis/graphs/read_feedback.py`):
  the same prompt, check, retry, delimiting and flag as the automated run. Saved as the run saves it: a
  reading is derived data; nothing the PO shapes is written here. Before it reads, it tells who listens
  (`GuidedContext.on_reading`: René's chat says « René lit FB-412 » and the feedback's panel waits for it).
  After « Réanalyser » it reads the feedback again into a draft (`reread.py`): written, and the card on screen
  set aside, only once the new reading is whole; a failed one leaves the card waiting. A feedback holding a
  need the PO kept is not read again: its open needs are placed again, and the PO is told (`kept`).
- `ground_needs` (model): the grounding stage's graph on that id, the same way.
- `show_needs` (code): the feedback's needs still to settle (in no request, not « sans suite »), counted for
  René to say them (`Seen`); none: the feedback is passed over, quiet, as one with nothing to propose.
- `await_needs`, `await_routes`: `interrupt()` and nothing else, each with its card's kind (`needs`, `routes`)
  and the feedback.
- `settle_needs` (code): the PO's answer to step 1 (`StageAnswer`): « Valider les besoins » goes on to step 2;
  « Plus tard » keeps every need of it « plus tard » (it comes back, partial); « Réanalyser » reads it again;
  « Sortir le retour de l'analyse » takes it out (`exclude`); « Arrêter » pauses. A need's own changes in
  between (reworded, removed, judged, added) are change operations of their own, applied from the card or
  the panel at once (`/changes`): the step reads the needs as they are when it goes on.
- `route_needs` (code, and the model for a new request): `requests/place.placement_of` on the feedback's
  needs still in play (`in_play`: a need left without a vector embedded first), « plus tard » ones
  included, as one card of routes (`routing.routes_of`), the nearest saved request of each need beside
  (`routing.nearest`); a need the documentation answers is on it too, routed `answered` by code (no model
  writes for it; a card of such needs only makes no call). Nothing is written. None left (settled on a page
  meanwhile): passed over, and René says so (`settled_meanwhile`).
- `explain_routes` (model): René's one sentence under each route (`explain.py`, prompt `explain_routes`), one
  call for the card, after code chose every route; it changes none. A flagged feedback's needs are not shown,
  nor an answered one, and a failure leaves them without: code's reasons stand. Each need told to the work
  log (ADR-126).
- `settle_routes` (code, `decisions.apply_routes`): a need's route the PO chose (`route`) is kept beside
  René's and the card waits again; « Valider » applies every final route, each through the change service,
  and the session pauses between feedback (`between`) so the PO reads the end line: « Retour suivant »
  resumes, « Arrêter là » leaves it paused; « Plus tard » keeps the card's needs « plus tard ». A need moved
  on a page since the card (placed, « sans suite », deleted) is not applied: counted stale, said so.
- `place_needs` (code, and the model for a new request; the one-proposal path): `requests/place.place` on
  the feedback's open needs, each need and each request written told to the step's work log (ADR-126,
  `analysis/work.py`); what it would write becomes drafts (`drafts.drafts_of`), and what it leaves, notes
  (`queue.notes_of`). What it found is counted (`Seen`: needs, joins, new requests) for René to say it.
- `propose_placement` (code): the next draft written as a proposal (`Changes.propose`, `propose_new_request`);
  one whose rows changed since the placement is counted `stale` and passed over.
- `await_decision`: `interrupt()` and nothing else (LangGraph runs an interrupted node again from its start).
- `apply_decision` (code, `decisions.py`): Valider, Modifier (a new request's title) through
  `Changes.decide`, actor `rene`, via `screen`; « Plus tard », « Sans suite » set the card's needs aside;
  « Passer » keeps this card's and the rest of the feedback's needs « plus tard » (it comes back, partial);
  « Modifier le besoin » rewords the need and places it again (`place_needs`), counting nothing; an answer to
  a card René replaced goes to his; « Réanalyser » reads the feedback again; « Arrêter » pauses and frees the
  feedback. Each answer renews the claim. A
  feedback the PO named meanwhile (`/analyser FB-412` while a card waited: `GuidedDecision.next`) is taken
  next (`queue.put_next`).
- `pause_session`: `interrupt()`; « Reprendre » goes back where the session stopped: the proposal on screen
  (claimed again), the feedback the model server failed on (read again: each stage skips what it already
  did), or the queue.

Node, action and outcome names are added, never renamed: a session checkpointed before rev 2 resumes.

No node writes PO-shaped data but `apply_decision`, `settle_needs` and `settle_routes`, and only on the PO's
resume (hard rule 4's spirit). The
model never resumes anything: the panel's buttons do, and the chat's messages code reads (`session.py`,
`app/assistant/guided/`, TC.37).
"""

import logging
from collections.abc import Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import Any, Literal, NotRequired, TypedDict, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, model_validator

from app.activity.scope import LOCAL
from app.analysis.context import AnalysisContext
from app.analysis.graphs import ground_needs as grounding
from app.analysis.graphs import read_feedback as reading
from app.analysis.guided import explain as explaining
from app.analysis.guided.claims import ClaimStore
from app.analysis.guided.decisions import (
    Routed,
    answer_card,
    apply_routes,
    edit_args,
    edit_need,
    embed_again,
    exclude_feedback,
    keep_for_later,
    need_edited,
)
from app.analysis.guided.drafts import Draft, drafts_of
from app.analysis.guided.facts import FactsReader
from app.analysis.guided.queue import (
    OUTCOMES,
    Held,
    Note,
    Outcome,
    Scope,
    arrivals,
    counted,
    notes_of,
    put_next,
    queue_of,
)
from app.analysis.guided.reread import DraftReadings
from app.analysis.guided.routing import (
    Drafted,
    NeedRoute,
    RouteChoice,
    RouteRefused,
    choose,
    documented,
    drafted_of,
    nearest,
    routes_of,
)
from app.analysis.reading.select import Selection
from app.analysis.requests.model import OpenNeed
from app.analysis.requests.place import Placement, place, placement_of
from app.analysis.work import explained_needs, explaining_needs, placed_needs, writing_watch
from app.changes.service import Changes, Decision, ProposalView
from app.core.embeddings import EmbeddingError
from app.domain.changes import OperationRefused, TargetNotFound
from app.domain.vocabulary import NeedAside, NeedKind
from app.screens.provenance import GeneratedBy

log = logging.getLogger(__name__)

GRAPH_NAME = "guided_analysis"  # the `run` rows of its steps, and the console's name for it
SESSION = (
    "guided-analysis"  # the owner's session's thread, as before rev 2 (ADR-116); others add `:<username>`
)
QUIET_LIMIT = 3  # feedback with nothing to propose passed over in one step before the session pauses
WRITE_PROMPT = "write_requests"  # the prompt that writes a new request (its card's provenance)

# The two stages' own graphs, run inside this one's nodes with no checkpointer of their own: they finish
# within their node, so there is nothing of theirs to resume.
READ = reading.build_graph().compile(checkpointer=False, name="read_feedback")
GROUND = grounding.build_graph().compile(checkpointer=False, name="ground_needs")

# The PO's answers to the card on screen (rev 2 layer 4a, the owner's decision 1: Valider · Modifier · Plus
# tard · Sans suite · Réanalyser, « Passer » on the feedback, « Arrêter » on the session): `later` and
# `excluded` set the card's need aside (« Plus tard », « Sans suite »), `edit_need` rewords it (LN.4,
# « Modifier le besoin ») before its placement is proposed again. `reject` (« Ignorer ») is gone from the
# card but stays: a card parked before rev 2 resumes with it. Added, never renamed.
Action = Literal["apply", "edit", "reject", "skip", "reread", "stop", "later", "excluded", "edit_need"]
# `between` (ADR-127): a feedback's routes applied, the session waits for « Retour suivant » so the PO reads
# its end line.
PauseReason = Literal["po", "provider", "quiet", "between"]
ResumeAt = Literal["await_decision", "read_feedback", "pick_feedback", "await_needs", "await_routes"]

# The two-step analysis (ADR-127): the card on screen, and the PO's answers to it. Step 1 (`needs`):
# « Valider les besoins », « Plus tard », « Réanalyser », « Sortir le retour de l'analyse », « Arrêter ».
# Step 2 (`routes`): one need's route (`route`), « Valider les n », « Plus tard », « Arrêter ».
Stage = Literal["needs", "routes"]
StageAction = Literal["validate", "later", "reread", "exclude", "route", "stop"]
STAGE_ACTIONS: dict[Stage, frozenset[StageAction]] = {
    "needs": frozenset({"validate", "later", "reread", "exclude", "stop"}),
    "routes": frozenset({"validate", "later", "route", "stop"}),
}


class StageAnswer(BaseModel):
    """The PO's answer to a step of the two-step analysis: which feedback and which step they answered (an
    answer to a card no longer on screen resumes nothing), what they did, the need's route with `route`;
    `next`: a feedback named while the card waited, taken next."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    feedback_id: int
    stage: Stage
    action: StageAction
    route: RouteChoice | None = None
    next: int | None = None

    @model_validator(mode="after")
    def _fits_its_step(self) -> "StageAnswer":
        if self.action not in STAGE_ACTIONS[self.stage]:
            raise ValueError(f"`{self.action}` does not answer the {self.stage} step")
        if (self.route is not None) != (self.action == "route"):
            raise ValueError("a route comes with `route`, and only with it")
        return self


class GuidedDecision(BaseModel):
    """The PO's answer to the proposal on screen: Valider, Modifier (a new request's title: `title`), Plus
    tard, Sans suite (its need set aside), Modifier le besoin (`statement` and / or `kind`, LN.4), Réanalyser
    (this feedback, read again), Passer (this feedback), Arrêter (the session, until « Reprendre »); Ignorer
    from a card parked before rev 2. `proposal_id`: the card the PO answered, so a second click on a card
    already decided resumes nothing. `next`: a feedback named while the card waited (`/analyser FB-412`),
    taken next."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    proposal_id: int
    action: Action
    title: str | None = None  # `edit` only
    statement: str | None = None  # `edit_need` only: her sentence for the need
    kind: NeedKind | None = None  # `edit_need` only: the need's kind, when she changes it
    need: int | None = None  # `edit_need` only: which of the card's needs (a new request may hold several)
    next: int | None = None

    @model_validator(mode="after")
    def _words_with_their_action(self) -> "GuidedDecision":
        if (self.title is not None) != (self.action == "edit"):
            raise ValueError("a title comes with `edit`, and only with it")
        need_words = self.statement is not None or self.kind is not None
        if need_words != (self.action == "edit_need"):
            raise ValueError("a statement or a kind comes with `edit_need`, and `edit_need` with one of them")
        if self.need is not None and self.action != "edit_need":
            raise ValueError("a need is named with `edit_need` only")
        return self

    def change_decision(self) -> Decision:
        """The change service's decision on the card itself: « Passer », « Plus tard », « Sans suite » and
        « Modifier le besoin » close it unapplied (the need is set aside, or reworded and proposed again, by
        the operation of its own the session applies); « Arrêter » decides nothing (`apply_decision` pauses
        before)."""
        match self.action:
            case "apply" | "reject":
                return Decision(action=self.action)
            case "edit":
                return Decision(action="edit", title=self.title)
            case "skip" | "reread" | "stop" | "later" | "excluded" | "edit_need":
                return Decision(action="reject")


class Seen(TypedDict):
    """A feedback the session took: how many proposals it made, and what else the PO was told; what René found
    in it (absent from a session checkpointed before they were counted: none)."""

    feedback_id: int
    proposals: int
    notes: list[Note]
    kind: NotRequired[Held]  # what it held (absent from a session checkpointed before rev 2 layer 4a)
    needs: NotRequired[int]  # its open needs, placed
    joins: NotRequired[int]  # of them, those that join a saved request (one proposal each)
    creates: NotRequired[int]  # the new requests René wrote for the others (one proposal each)
    routed: NotRequired[list[dict[str, Any]]]  # step 2 validated: each need's route as applied (`Routed`)


class Pause(TypedDict):
    reason: PauseReason
    detail: str | None
    resume_at: ResumeAt


class Claimed(TypedDict):
    """A feedback of the queue another person's session held when this one reached it: passed over."""

    feedback_id: int
    by: str


class GuidedState(TypedDict, total=False):
    first: int | None  # the feedback the session was started on, read first (`session.start`); then cleared
    scope: Scope  # what the session walks (absent from a session started before rev 2: the new ones)
    named: list[int]  # the feedback the PO named: the session's whole queue (absent or empty: the scope)
    again: list[int]  # of them, those the PO asked to read again, already read (`/analyser FB-n`, « oui »)
    queue: list[int]  # the feedback the session walks, in order (`queue.queue_of`)
    cursor: int  # how many of the queue were taken
    feedback_id: int | None  # the feedback being analysed
    read_failed: bool  # its reading was invalid twice: it stays unread
    reread: bool  # « Réanalyser »: read the current feedback again (the card on screen waits meanwhile)
    reread_failed: bool  # the new reading failed: nothing written, the card on screen still waits
    kept: bool  # it could not be read again: it holds a need the PO kept
    drafts: list[dict[str, Any]]  # its placements not proposed yet (`Draft`, as JSON)
    proposal_id: int | None  # the proposal waiting for the PO
    proposed: int  # proposals made for the current feedback
    seen: list[Seen]  # every feedback taken, in order
    tally: dict[str, int]  # the PO's decisions over the session, by outcome
    quiet: int  # feedback in a row with nothing to propose, in this step
    claimed: list[Claimed]  # the feedback passed over because another person's session held them
    decision: dict[str, Any]  # the PO's last answer (`GuidedDecision`, as JSON)
    aside: int  # the needs the PO's last answer set aside (« Plus tard », « Sans suite », « Passer »)
    by_other: bool  # the PO's last answer found the feedback taken by another person: nothing applied
    edited: list[
        int
    ]  # « Modifier le besoin »: the needs placed again (the edited one, those still in drafts)
    pause: Pause | None  # why the session waits at `pause_session`
    resume_at: ResumeAt | None  # where « Reprendre » goes
    # The two-step analysis (ADR-127): the step on screen, its routes (`NeedRoute`) and René's drafts
    # (`Drafted`) as JSON, the PO's last answer to it (`StageAnswer`).
    stage: Stage | None
    routes: list[dict[str, Any]]
    drafted: list[dict[str, Any]]
    answer: dict[str, Any]


@dataclass(frozen=True)
class GuidedContext:
    """What the graph talks to: the analysis stages' context (its run id is the step's run), the change
    service that applies the PO's decisions, the checkpointer that keeps the session across steps, the
    feedback's facts (their states, `states.py`) and the claims (`claims.py`). Each person has their own
    session (ADR-116): `username` claims what it takes, `session` is its thread (`session.session_of`)."""

    analysis: AnalysisContext
    changes: Changes
    checkpointer: BaseCheckpointSaver[Any]
    facts: FactsReader
    claims: ClaimStore
    username: str = LOCAL
    session: str = SESSION
    # Told the feedback about to be read (René's chat streams it: « René lit FB-412 »); None: no one listens.
    on_reading: Callable[[int], Awaitable[None]] | None = None
    # The conversation that drives the step (René's chat, rev 2 layer 2): its proposals are that thread's;
    # None: the Flux panel.
    thread_id: str | None = None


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
    queue = queue_of(
        await runtime.context.facts.facts(),
        scope=state.get("scope", "new"),
        first=state.get("first"),
        named=state.get("named") or (),
    )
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
        "claimed": [],
        "pause": None,
        "resume_at": None,
    }


async def _claim(ctx: GuidedContext, feedback_id: int) -> str | None:
    """Takes or renews this person's claim on the feedback; the other person who holds it, if one does."""
    return await ctx.claims.claim(feedback_id, ctx.username, ctx.analysis.clock())


async def _release(ctx: GuidedContext, feedback_id: int | None) -> None:
    if feedback_id is not None:
        await ctx.claims.release(feedback_id, ctx.username)


def _pulls_arrivals(state: GuidedState) -> bool:
    """A session of the new feedback takes those that turn new meanwhile; a named or partial one does not."""
    return state.get("scope", "new") == "new" and not state.get("named")


async def pick_feedback(state: GuidedState, runtime: Context) -> GuidedState:
    """Leaves the current feedback (its claim released), then takes the next of the queue no other person's
    session holds (those are passed over, `claimed`); at the queue's end, the feedback that turned new since
    join it (`arrivals`); none left, or `QUIET_LIMIT` passed over in this step: no feedback."""
    ctx = runtime.context
    await _release(ctx, state.get("feedback_id"))
    queue, cursor = state.get("queue", []), state.get("cursor", 0)
    joined: GuidedState = {}
    if cursor >= len(queue) and _pulls_arrivals(state):
        queue = [*queue, *arrivals(await ctx.facts.facts(), queue)]
        joined = {"queue": queue}
    if cursor >= len(queue):
        return joined | {"feedback_id": None}
    if state.get("quiet", 0) >= QUIET_LIMIT:
        return joined | {"feedback_id": None, "quiet": 0} | _pause("quiet", "pick_feedback")
    claimed = list(state.get("claimed", []))
    while cursor < len(queue):
        feedback_id, cursor = queue[cursor], cursor + 1
        if (holder := await _claim(ctx, feedback_id)) is not None:
            claimed.append({"feedback_id": feedback_id, "by": holder})
            continue
        return joined | {
            "feedback_id": feedback_id,
            "cursor": cursor,
            "claimed": claimed,
            "read_failed": False,
            "reread": False,
            "reread_failed": False,
            "kept": False,
            "drafts": [],
            "proposed": 0,
            "edited": [],
            "stage": None,
            "routes": [],
            "drafted": [],
        }
    return joined | {"feedback_id": None, "cursor": cursor, "claimed": claimed, "stage": None}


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
    read it again (« Réanalyser »): then the new reading is a draft until it is whole (`_read_again`)."""
    ctx = runtime.context
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None  # routed here with one
    if ctx.on_reading is not None:
        await ctx.on_reading(feedback_id)
    if state.get("reread", False):
        return await _read_again(state, ctx, feedback_id)
    if feedback_id in state.get("again", []):
        return await _read_named_again(ctx, feedback_id)
    out = await READ.ainvoke({"selection": Selection(ids=(feedback_id,))}, context=ctx.analysis)
    if out.get("stopped"):
        return _pause("provider", "read_feedback", str(out["stopped"]))
    return {"pause": None, "read_failed": bool(out.get("extract_failed")), "kept": False}


async def _read_again(state: GuidedState, ctx: GuidedContext, feedback_id: int) -> GuidedState:
    """« Réanalyser » (L4.6, `reread.py`): the card on screen is set aside and the new reading written only
    once it came back whole; a failed reading writes nothing and the card waits again. A feedback whose
    reading is the PO's is not read again: its open needs are proposed again (`kept`)."""
    if not await ctx.analysis.readings.unread([feedback_id], again=True):
        return await _set_aside(state, ctx) | {"reread": False, "read_failed": False, "kept": True}
    draft = DraftReadings(ctx.analysis.readings)
    selection = Selection(ids=(feedback_id,), again=True)
    out = await READ.ainvoke({"selection": selection}, context=replace(ctx.analysis, readings=draft))
    if out.get("stopped"):  # « Reprendre » reads it again; the card waits meanwhile
        return _pause("provider", "read_feedback", str(out["stopped"]))
    if not draft.read(feedback_id):
        return {"pause": None, "reread": False, "reread_failed": True}
    update = await _set_aside(state, ctx)
    await draft.commit()
    return update | {"pause": None, "reread": False, "read_failed": False, "kept": False}


async def _read_named_again(ctx: GuidedContext, feedback_id: int) -> GuidedState:
    """A feedback already read the PO asked to read again (« je le réanalyse ? » « oui »): read into a draft
    and written only once whole, so a failed reading leaves the one it had (`read_failed`). One holding a need
    the PO kept is not read again: its open needs are proposed again (`kept`)."""
    if not await ctx.analysis.readings.unread([feedback_id], again=True):
        return {"pause": None, "read_failed": False, "kept": True}
    draft = DraftReadings(ctx.analysis.readings)
    selection = Selection(ids=(feedback_id,), again=True)
    out = await READ.ainvoke({"selection": selection}, context=replace(ctx.analysis, readings=draft))
    if out.get("stopped"):
        return _pause("provider", "read_feedback", str(out["stopped"]))
    if not draft.read(feedback_id):
        return {"pause": None, "read_failed": True, "kept": False}
    await draft.commit()
    return {"pause": None, "read_failed": False, "kept": False}


async def _set_aside(state: GuidedState, ctx: GuidedContext) -> GuidedState:
    """The card « Réanalyser » answered, declined through the change service, with the rest of the
    feedback's drafts: René proposes again from the new reading. Step 1's card has no proposal to decline:
    the needs card shows the new reading."""
    if state.get("stage") == "needs":
        return {"tally": counted(state.get("tally", {}), "reread")}
    decision = GuidedDecision.model_validate(state["decision"])
    view = await ctx.changes.decide(
        decision.proposal_id, decision.change_decision(), actor="rene", via="screen"
    )
    return {
        "proposal_id": None,
        "drafts": [],
        "proposed": 0,
        "tally": counted(state.get("tally", {}), outcome_of(decision, view)),
    }


async def ground_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """The grounding stage on this feedback's needs; needs already grounded are left as they are."""
    out = await GROUND.ainvoke({"selection": _only(state)}, context=runtime.context.analysis)
    if out.get("stopped"):
        return _pause("provider", "read_feedback", str(out["stopped"]))
    return {"pause": None}


def after_read_feedback(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    if state.get("reread_failed"):  # the card on screen waits again
        return "await_needs" if state.get("stage") == "needs" else "await_decision"
    return "ground_needs"


def after_ground_needs(state: GuidedState) -> str:
    return "pause_session" if state.get("pause") else "show_needs"


def held(needs: list[OpenNeed], notes: list[Note], *, praise: bool) -> Held:
    """What a feedback held, for René to say it (« c'est un bug », « c'est un compliment »): instructions
    aimed at René first, then its needs (a bug when they all are), else a compliment or a question."""
    if "flagged" in notes or "flagged_only" in notes:
        return "flagged"
    if needs:
        return "bug" if all(n.kind == "bug" for n in needs) else "need"
    return "compliment" if praise else "question"


async def place_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """Where this feedback's open needs go, as drafts; nothing is written."""
    ctx = runtime.context.analysis
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None
    store = _requests(ctx)
    await embed_again(ctx)  # a need reworded on a page without its vector (a safety net: `Changes` embeds)
    needs = await store.open_needs(feedback_ids=[feedback_id])
    if edited := state.get(
        "edited"
    ):  # after « Modifier le besoin »: the needs still in play, not those set aside
        needs = [n for n in needs if n.id in edited]
    for need in needs:
        ctx.work.start("place_needs", "need", need.id, {"feedback_id": feedback_id})
    placement = await place(
        store,
        ctx.router,
        [n.id for n in needs],
        on_call=lambda c: ctx.log_call(
            f"write_requests {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
        ),
        watch=writing_watch(ctx.work),
    )
    placed_needs(ctx.work, placement, feedback_id)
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
    facts = await runtime.context.facts.facts([feedback_id])
    seen["kind"] = held(needs, notes, praise=any(f.praise for f in facts))
    taken = state.get("seen", [])
    if taken and taken[-1]["feedback_id"] == feedback_id:  # read again: what René found now replaces it
        if edited:  # the same reading, one need reworded: what René found stands; its proposals are those
            # made before the edited card and the drafts placed again (the edited card is not counted)
            seen = taken[-1] | {"proposals": state.get("proposed", 0) + len(drafts)}
        taken = taken[:-1]
    return {
        "drafts": [d.model_dump(mode="json") for d in drafts],
        "seen": [*taken, seen],
        "quiet": state.get("quiet", 0) + (0 if drafts else 1),
        "pause": None,
        "edited": [],
    }


# ── The two-step analysis (ADR-127) ─────────────────────────────────────────────────────────────────


def _settling(state: GuidedState) -> int:
    feedback_id = state.get("feedback_id")
    assert feedback_id is not None  # routed here with one
    return feedback_id


async def show_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """Step 1's card: the feedback's needs still to settle (in no request, not « sans suite »), counted for
    René to say them. None: nothing to show, the feedback passed over (quiet); a flagged one says so."""
    ctx = runtime.context
    feedback_id = _settling(state)
    facts = await ctx.facts.facts([feedback_id])
    settling = [n for f in facts for n in f.needs if n.request_id is None and not n.excluded]
    placeable = await _requests(ctx.analysis).open_needs(feedback_ids=[feedback_id], include_later=True)
    notes: list[Note] = []
    if state.get("read_failed", False):
        notes.append("read_failed")
    if state.get("kept", False):
        notes.append("kept")
    if any(n.flagged for n in settling):
        notes.append("flagged")
    if not settling:
        notes.append("nothing_to_place")
    seen: Seen = {
        "feedback_id": feedback_id,
        "proposals": 1 if settling else 0,
        "notes": notes,
        "needs": len(settling),
        "joins": 0,
        "creates": 0,
        "kind": held(placeable, notes, praise=any(f.praise for f in facts)),
    }
    taken = state.get("seen", [])
    if taken and taken[-1]["feedback_id"] == feedback_id:  # read again: what René found now replaces it
        taken = taken[:-1]
    stage: Stage | None = "needs" if settling else None
    return {
        "seen": [*taken, seen],
        "stage": stage,
        "routes": [],
        "drafted": [],
        "quiet": 0 if settling else state.get("quiet", 0) + 1,
        "pause": None,
    }


def after_show_needs(state: GuidedState) -> str:
    return "await_needs" if state.get("stage") == "needs" else "pick_feedback"


async def await_needs(state: GuidedState) -> GuidedState:
    """Waits for the PO on step 1. Nothing before `interrupt()`: the node runs again from its start."""
    answer = interrupt({"kind": "needs", "feedback_id": state.get("feedback_id")})
    return {"answer": StageAnswer.model_validate(answer).model_dump(mode="json")}


async def _taken_by_other(state: GuidedState, ctx: GuidedContext, feedback_id: int) -> GuidedState | None:
    """Each answer renews this person's claim; a feedback another person took meanwhile is theirs now:
    nothing is applied here, the card is counted stale and the session moves on."""
    if await _claim(ctx, feedback_id) is None:
        return None
    stale = counted(state.get("tally", {}), "stale")
    return {"stage": None, "routes": [], "drafted": [], "tally": stale, "by_other": True}


async def settle_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """The PO's answer to step 1 (see the module's note)."""
    ctx = runtime.context
    answer = StageAnswer.model_validate(state["answer"])
    feedback_id = _settling(state)
    update: GuidedState = _next(state, answer.next) | {"reread_failed": False, "aside": 0, "by_other": False}
    if answer.action == "stop":
        await _release(ctx, feedback_id)
        return update | _pause("po", "await_needs")
    if (other := await _taken_by_other(state, ctx, feedback_id)) is not None:
        return update | other
    tally = state.get("tally", {})
    match answer.action:
        case "validate":
            return update | {"stage": "routes"}
        case "reread":
            return update | {"reread": True}
        case "exclude":
            await exclude_feedback(ctx.changes, feedback_id, via=_via(ctx), thread_id=ctx.thread_id)
            return update | {"stage": None, "tally": counted(tally, "excluded")}
        case _:  # « Plus tard »: every need of it kept « plus tard »; it comes back, partial
            placeable = await in_play(ctx.analysis, feedback_id, later=False, answered=False)
            kept = await keep_for_later(ctx.changes, [n.id for n in placeable], ctx.thread_id)
            return update | {"stage": None, "tally": counted(tally, "skipped"), "aside": kept}


def _via(ctx: GuidedContext) -> Literal["chat", "screen"]:
    return "chat" if ctx.thread_id is not None else "screen"


def after_settle_needs(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    if state.get("reread"):
        return "read_feedback"
    return "route_needs" if state.get("stage") == "routes" else "pick_feedback"


async def in_play(
    ctx: AnalysisContext, feedback_id: int, *, later: bool = True, answered: bool = True
) -> list[OpenNeed]:
    """The feedback's needs still in play for step 2 (in no request, not « sans suite »; « plus tard » ones
    and those the documentation answers too, unless told otherwise), each with a vector: a need left without
    one is embedded first, in process (rule 12). `Changes` embeds a need at the PO's change already; this is
    the safety net for one saved while the embedder failed, so a need never drops out of step 2 unsaid. The
    embedder failing here too: logged, the needs read as they are (one still without a vector waits)."""
    try:
        await embed_again(ctx)
    except EmbeddingError as e:
        log.warning("needs of FB-%s not embedded again before step 2: %s", feedback_id, e)
    needs: list[OpenNeed] = await _requests(ctx).open_needs(
        feedback_ids=[feedback_id], include_later=later, include_answered=answered
    )
    return needs


def _noted(seen: list[Seen], feedback_id: int, note: Note) -> list[Seen]:
    """The feedback's own entry with one more note (the last taken, when it is this one)."""
    if not seen or seen[-1]["feedback_id"] != feedback_id or note in seen[-1]["notes"]:
        return seen
    current: Seen = seen[-1] | {"notes": [*seen[-1]["notes"], note]}
    return [*seen[:-1], current]


async def route_needs(state: GuidedState, runtime: Context) -> GuidedState:
    """Step 2's card: René's route for each need still in play, « plus tard » ones included (a partial
    feedback comes back for them) and those the documentation answers (`answered`: no model writes for them),
    and the nearest saved request beside each. Nothing is written. None left (all settled on a page
    meanwhile): the feedback is passed over and René says so (`settled_meanwhile`)."""
    ctx = runtime.context.analysis
    feedback_id = _settling(state)
    store = _requests(ctx)
    needs = await in_play(ctx, feedback_id)
    if not needs:
        seen = _noted(state.get("seen", []), feedback_id, "settled_meanwhile")
        return {"stage": None, "routes": [], "drafted": [], "pause": None, "seen": seen}
    answered = [n for n in needs if documented(n.resolution) is not None]
    placeable = [n for n in needs if documented(n.resolution) is None]
    for need in placeable:
        ctx.work.start("place_needs", "need", need.id, {"feedback_id": feedback_id})
    saved = await store.saved_requests()
    placement = Placement()
    if placeable:  # a card of answered needs only makes no model call
        placement = await placement_of(
            ctx.router,
            placeable,
            saved,
            on_call=lambda c: ctx.log_call(
                f"write_requests {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s"
            ),
            watch=writing_watch(ctx.work),
        )
        placed_needs(ctx.work, placement, feedback_id)
    if placement.stopped:
        return _pause("provider", "await_needs", placement.stopped) | {"stage": "needs"}
    positions = {n.id: n.position for n in needs}
    routes = routes_of(placement, nearest(needs, saved), positions, answered)
    seen = state.get("seen", [])
    if seen and seen[-1]["feedback_id"] == feedback_id:
        current = seen[-1] | {
            "joins": sum(1 for r in routes if r.suggested.to == "request"),
            "creates": len(placement.writing.written),
        }
        seen = [*seen[:-1], current]
    return {
        "stage": "routes",
        "routes": [r.model_dump(mode="json") for r in routes],
        "drafted": [d.model_dump(mode="json") for d in drafted_of(placement.writing.written)],
        "seen": seen,
        "pause": None,
    }


def after_route_needs(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    return "explain_routes" if state.get("stage") == "routes" else "pick_feedback"


async def explain_routes(state: GuidedState, runtime: Context) -> GuidedState:
    """René's sentence under each route of the card (`explain.py`, prompt `explain_routes`): one call for the
    card, after code chose every route; it changes none. A failure, or a provider out of reach, leaves the
    routes without one: code's reasons stand, and the card waits no longer than the call."""
    ctx = runtime.context.analysis
    feedback_id = _settling(state)
    routes = _routes(state)
    store = _requests(ctx)
    needs = await in_play(ctx, feedback_id)
    shown = [r.need for r in explaining.explained_routes(routes, {n.id: n for n in needs})]
    if not shown:  # every need flagged (rule 11) or answered by the documentation: no model call
        return {}
    drafted = [Drafted.model_validate(d) for d in state.get("drafted", [])]
    explaining_needs(ctx.work, shown, feedback_id)
    saved = await store.saved_requests()
    explained = await explaining.explain_routes(ctx.router, routes, needs, saved, drafted)
    explained_needs(ctx.work, shown, feedback_id, explained.whys, unavailable=explained.unavailable)
    if (call := explained.call) is not None:
        ctx.log_call(f"explain_routes {call.key} {'ok' if call.ok else 'FAILED'} {call.seconds:.1f}s")
    return {"routes": [r.model_dump(mode="json") for r in explaining.with_whys(routes, explained.whys)]}


async def await_routes(state: GuidedState) -> GuidedState:
    """Waits for the PO on step 2. Nothing before `interrupt()`: the node runs again from its start."""
    answer = interrupt({"kind": "routes", "feedback_id": state.get("feedback_id")})
    return {"answer": StageAnswer.model_validate(answer).model_dump(mode="json")}


def _routes(state: GuidedState) -> list[NeedRoute]:
    return [NeedRoute.model_validate(r) for r in state.get("routes", [])]


async def route_words(ctx: AnalysisContext, feedback_id: int) -> dict[int, tuple[str, NeedKind]]:
    """The feedback's needs still in play, as a route reads them: the sentence shown and the kind. A need
    not among them moved since the card (placed or « sans suite » on a page, deleted): its route is not
    applied."""
    return {n.id: (n.statement, n.kind) for n in await in_play(ctx, feedback_id)}


def routed_tally(tally: dict[str, int], routed: list[Routed]) -> dict[str, int]:
    """Each route counted once: René's applied, the PO's own « edited », set aside as chosen, a need that
    moved meanwhile stale; a need left as the documentation answers it is no decision: not counted."""
    for r in routed:
        if r.done and r.to == "answered":
            continue
        if not r.done:
            outcome: Outcome = "stale"
        elif r.to in ("later", "excluded"):
            outcome = r.to
        else:
            outcome = "applied" if r.by == "rene" else "edited"
        tally = counted(tally, outcome)
    return tally


async def settle_routes(state: GuidedState, runtime: Context) -> GuidedState:
    """The PO's answer to step 2 (see the module's note)."""
    ctx = runtime.context
    answer = StageAnswer.model_validate(state["answer"])
    feedback_id = _settling(state)
    update: GuidedState = _next(state, answer.next) | {"aside": 0, "by_other": False}
    if answer.action == "stop":
        await _release(ctx, feedback_id)
        return update | _pause("po", "await_routes")
    if (other := await _taken_by_other(state, ctx, feedback_id)) is not None:
        return update | other
    routes = _routes(state)
    if answer.action == "route":
        assert answer.route is not None  # `StageAnswer` holds one with `route`
        with suppress(RouteRefused):  # the session checked it; a need that moved meanwhile leaves the card
            routes = choose(routes, answer.route, await route_words(ctx.analysis, feedback_id))
        chosen: GuidedState = {"routes": [r.model_dump(mode="json") for r in routes]}
        return update | chosen
    tally = state.get("tally", {})
    if answer.action == "later":
        kept = await keep_for_later(ctx.changes, [r.need for r in routes], ctx.thread_id)
        return update | {"stage": None, "routes": [], "tally": counted(tally, "skipped"), "aside": kept}
    drafted = [Drafted.model_validate(d) for d in state.get("drafted", [])]
    routed = await apply_routes(
        ctx.changes,
        routes,
        drafted,
        in_play=await route_words(ctx.analysis, feedback_id),
        run_id=ctx.analysis.run_id or None,
        via=_via(ctx),
        thread_id=ctx.thread_id,
    )
    seen = state.get("seen", [])
    if seen and seen[-1]["feedback_id"] == feedback_id:
        ended: Seen = seen[-1] | {"routed": [r.model_dump(mode="json") for r in routed]}
        seen = [*seen[:-1], ended]
    aside = sum(1 for r in routed if r.done and r.to in ("later", "excluded"))
    done: GuidedState = {
        "stage": None,
        "routes": [],
        "drafted": [],
        "seen": seen,
        "tally": routed_tally(tally, routed),
        "aside": aside,
    }
    return update | done | _pause("between", "pick_feedback")


def after_settle_routes(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    return "await_routes" if state.get("stage") == "routes" else "pick_feedback"


# ── One proposal at a time ──────────────────────────────────────────────────────────────────────────


async def _propose(changes: Changes, draft: Draft, thread_id: str | None) -> ProposalView:
    """The draft as a proposal, in the conversation that drives the step (rev 2 layer 2, L7.1: its card and
    its decision are that conversation's); a step from the Flux panel has none."""
    if draft.place is not None:
        return await changes.propose(draft.place, thread_id=thread_id)
    assert draft.new is not None
    return await changes.propose_new_request(draft.new, thread_id=thread_id, annex=draft.annex)


async def propose_placement(state: GuidedState, runtime: Context) -> GuidedState:
    """The next draft as a proposal; drafts whose rows changed since the placement are passed over, stale."""
    drafts = [Draft.model_validate(d) for d in state.get("drafts", [])]
    tally = state.get("tally", {})
    while drafts:
        draft, drafts = drafts[0], drafts[1:]
        try:
            view = await _propose(runtime.context.changes, draft, runtime.context.thread_id)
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
        if view.operation == "release" and view.detail.choice is not None:  # René's card: « sortir » the need
            return view.detail.choice
        return "edited" if decision.action == "edit" else "applied"
    if view.status in ("stale", "done", "replaced"):
        return view.status
    match decision.action:
        case "skip":
            return "skipped"
        case "reread" | "later" | "excluded":
            return decision.action
        case _:
            return "rejected"


def _next(state: GuidedState, feedback_id: int | None) -> GuidedState:
    """The queue with the feedback the PO named taken next; nothing when she named none."""
    if feedback_id is None:
        return {}
    return {"queue": put_next(state.get("queue", []), state.get("cursor", 0), feedback_id)}


async def apply_decision(state: GuidedState, runtime: Context) -> GuidedState:
    """The PO's answer applied through the change service (one transaction, idempotent); « Arrêter » pauses
    with the proposal still waiting and frees the feedback for the others; « Réanalyser » leaves the card
    waiting until the new reading is whole (`read_feedback`). Each answer renews this person's claim; a
    feedback another person took meanwhile (the claim expired) is theirs now: nothing is decided here, the
    card is counted stale and the session moves on."""
    ctx = runtime.context
    decision = GuidedDecision.model_validate(state["decision"])
    feedback_id = state.get("feedback_id")
    if decision.action == "stop":
        await _release(ctx, feedback_id)
        return _next(state, decision.next) | _pause("po", "await_decision")
    update: GuidedState = _next(state, decision.next) | {
        "reread_failed": False,
        "aside": 0,
        "by_other": False,
        "edited": [],
    }
    if feedback_id is not None and await _claim(ctx, feedback_id) is not None:
        await ctx.changes.decide(decision.proposal_id, Decision(action="reject"), actor="rene", via="screen")
        stale = counted(state.get("tally", {}), "stale")
        return update | {"proposal_id": None, "drafts": [], "tally": stale, "by_other": True}
    if decision.action == "reread":
        return update | {"reread": True}
    waiting = [n for d in state.get("drafts", []) for n in Draft.model_validate(d).need_ids]
    if decision.action == "edit_need":  # not a decision: the edited need's placement is proposed next
        need = await need_edited(ctx.changes, decision.proposal_id, decision.need)
        await edit_need(
            ctx.changes,
            ctx.analysis,
            decision.proposal_id,
            edit_args(need, decision.statement, decision.kind),
        )
        others = [n for n in await ctx.changes.needs_of(decision.proposal_id) if n != need]
        # its card is not counted: the edited need is proposed again in its place (« Proposition 1 sur 3 »
        # stays 1 sur 3, René logic 2)
        proposed = max(state.get("proposed", 0) - 1, 0)
        edited = [need, *others, *waiting]
        return update | {"proposal_id": None, "drafts": [], "proposed": proposed, "edited": edited}
    aside = {"later": "later", "excluded": "excluded", "skip": "later"}.get(decision.action)
    answered = await answer_card(
        ctx.changes,
        decision.proposal_id,
        decision.change_decision(),
        aside=cast(NeedAside | None, aside),
        thread_id=ctx.thread_id,
    )
    tally = counted(state.get("tally", {}), outcome_of(decision, answered.view))
    if answered.replaced:
        tally = counted(tally, "replaced")
    update |= {"proposal_id": None, "tally": tally, "aside": answered.aside}
    if decision.action == "skip":  # the rest of this feedback is kept « plus tard »: it comes back, partial
        kept = await keep_for_later(ctx.changes, waiting, ctx.thread_id)
        update |= {"drafts": [], "aside": answered.aside + kept}
    return update


def after_apply_decision(state: GuidedState) -> str:
    if state.get("pause"):
        return "pause_session"
    if state.get("edited"):
        return "place_needs"
    return "read_feedback" if state.get("reread") else "propose_placement"


async def pause_session(state: GuidedState, runtime: Context) -> GuidedState:
    """Waits for « Reprendre ». Nothing before `interrupt()`: the node runs again from its start on resume.
    Back on a card, the feedback is claimed again (« Arrêter » freed it); if another person took it meanwhile,
    the PO's answer to the card finds it out (`apply_decision`)."""
    pause = state.get("pause")
    assert pause is not None  # routed here with one
    answer = interrupt({"kind": "paused", **pause})
    named = answer.get("next") if isinstance(answer, dict) else None
    on_card = pause["resume_at"] in ("await_decision", "await_needs", "await_routes")
    if on_card and (feedback_id := state.get("feedback_id")) is not None:
        await _claim(runtime.context, feedback_id)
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
        show_needs,
        await_needs,
        settle_needs,
        route_needs,
        explain_routes,
        await_routes,
        settle_routes,
    ):
        graph.add_node(node)
    graph.add_edge(START, "load_queue")
    graph.add_edge("load_queue", "pick_feedback")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("pick_feedback", after_pick_feedback, ["read_feedback", "pause_session", END])
    graph.add_conditional_edges(
        "read_feedback",
        after_read_feedback,
        ["ground_needs", "pause_session", "await_decision", "await_needs"],
    )
    # `place_needs` after grounding: the one-proposal path's own edge, which its tests still take (a session
    # parked on its card resumes past grounding into the two steps)
    graph.add_conditional_edges(
        "ground_needs", after_ground_needs, ["show_needs", "pause_session", "place_needs"]
    )
    graph.add_conditional_edges("show_needs", after_show_needs, ["await_needs", "pick_feedback"])
    graph.add_edge("await_needs", "settle_needs")
    graph.add_conditional_edges(
        "settle_needs",
        after_settle_needs,
        ["route_needs", "read_feedback", "pick_feedback", "pause_session"],
    )
    graph.add_conditional_edges(
        "route_needs", after_route_needs, ["explain_routes", "pick_feedback", "pause_session"]
    )
    graph.add_edge("explain_routes", "await_routes")
    graph.add_edge("await_routes", "settle_routes")
    graph.add_conditional_edges(
        "settle_routes", after_settle_routes, ["await_routes", "pick_feedback", "pause_session"]
    )
    graph.add_conditional_edges("place_needs", after_place_needs, ["propose_placement", "pause_session"])
    graph.add_conditional_edges(
        "propose_placement", after_propose_placement, ["await_decision", "pick_feedback"]
    )
    graph.add_edge("await_decision", "apply_decision")
    graph.add_conditional_edges(
        "apply_decision",
        after_apply_decision,
        ["propose_placement", "read_feedback", "pause_session", "place_needs"],
    )
    graph.add_conditional_edges(
        "pause_session",
        after_pause_session,
        ["await_decision", "read_feedback", "pick_feedback", "await_needs", "await_routes"],
    )
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)  # drawn by the console; the session compiles it with its saver
