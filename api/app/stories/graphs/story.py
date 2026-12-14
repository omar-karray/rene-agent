"""The `story` graph v2 (S2): one request → a story critiqued, revised and estimated → the PO's review →
Plane. Wiring only; v1's shape and step names kept (ADR-038, ADR-044, ADR-053).

  START ─ load_request ─ draft ─ invest_critic ─┬─ estimate ─ review ⏸ ─┬─ approve ─ push_to_plane ─ export
                           ▲          ▲         │                       │
                           │          └ revise ─┘ (≤ 2, then estimate)   │
                           └─────────────────────────────────────────────┘ regenerate
                                                   review ⏸ ─ edit ─ apply_edit ─ review ⏸   (rev 2)
                                                   review ⏸ ─ set_aside ─ review ⏸          (ADR-127)
                                                   review ⏸ ─ take_back ─ review ⏸

- `load_request`: the draft's input (`basis.select.story_input`): `NotAStory` for a bug request (D4).
- `draft`, `revise` (S1's drafter), `invest_critic` (reads the needs behind the story, D9), `estimate`: as v1;
  a failed critique, revision or estimate never stops the graph (`StepFailure` on the row). Each tells the
  run's work log as it begins on the story and as it ends (ADR-126); a new draft is told under its request's
  key until its row exists.
- `review`: `interrupt()` and nothing else (hard rule 4): LangGraph re-runs an interrupted node from its
  start.
- `apply_edit` (rev 2, ADR-114): the PO's words saved while the story waits (`edit`), the evidence kept as
  code set it, the verdict and the estimate marked `stale` when the text changed; back to `review`, nothing
  sent. The edit lives in the thread's state, so the approval that follows sends it.
- `approve`: the PO's words, the evidence (ids and needs) kept as code set them, status `approved`.
- `push_to_plane` (D5, D6, D11): the payload by code, idempotent. **A failed push** records `push_error` and
  raises, leaving the thread pending at this node; `runner.retry_push` re-invokes the same thread
  (`ainvoke(None, config)`), which LangGraph resumes from the failed node. Only a thread that passed `approve`
  can reach it, so rule 4 holds. This semantics is proved by an offline test before any UI builds on it.
- `export`: best effort.
- `set_aside` (ADR-127, « Laisser de côté », was `reject`): status `set_aside`, `story.set_aside` staged, and
  back to `review`: the story is kept and stays editable (`edit`), and `take_back` (« Reprendre ») puts it
  back to `draft`, waiting for the PO, with `story.taken_back` staged. Which action a story may take in which
  status is the runner's rule (`runner.ACTIONS`): set aside, it is never approved or regenerated before it is
  taken back. A thread that ended at the old `reject` node is reopened at `review` by the runner
  (`runner.reopen`).
- The PO's points (ADR-127): `edit` and `approve` may carry them; they are saved on the row (`points`) and
  in the state, beside René's estimate, and the work item says them (`delivery.render.points_line`).

The PO's review sees what code will send: the same function (`delivery.plane.plane_payload`) builds the
preview (`runner.plane_preview`) and the push, from the thread's input (the cited needs' statements, the
backlog match the draft read) and the request's plan category at that moment.
"""

from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from app.connectors.plane import PlaneError
from app.core.embeddings import EmbeddingError
from app.core.llm import LLMOutputError, LLMUnavailable
from app.runtime.work import WorkLog
from app.stories.basis import select as basis_select
from app.stories.basis.model import StoryInput
from app.stories.context import StoriesContext
from app.stories.delivery.export import export_story
from app.stories.delivery.plane import feedback_links, plane_payload, push
from app.stories.estimation.scale import Estimate
from app.stories.model import StoryBasis, UserStory
from app.stories.review import invest
from app.stories.review.invest import InvestVerdict
from app.stories.store import GRAPH_NAME, Status, StepFailure
from app.stories.views import ReviewDecision


class StoryState(TypedDict, total=False):
    request_id: int
    thread_id: str
    batch_run_id: int | None
    input: dict[str, Any]  # StoryInput, as JSON: the checkpoint stores plain data
    story_id: int
    story: dict[str, Any]  # UserStory, as JSON
    basis: dict[str, Any]  # StoryBasis, as JSON
    critique: dict[str, Any] | None  # InvestVerdict, as JSON; None: see invest_failure
    invest_failure: str | None
    revisions: int
    revise_failure: str | None
    estimate: dict[str, Any] | None  # Estimate, as JSON; None: see estimate_failure
    estimate_failure: str | None
    points: int | None  # the PO's points (ADR-127); None: René's estimate stands
    decision: dict[str, Any]  # ReviewDecision, as JSON
    status: Status
    plane_issue_id: str
    plane_ref: str
    push_error: str | None
    export_key: str | None


Context = Runtime[StoriesContext]

# What a new draft starts from: no verdict, no estimate, no revision yet.
FRESH: StoryState = {
    "critique": None,
    "invest_failure": None,
    "revisions": 0,
    "revise_failure": None,
    "estimate": None,
    "estimate_failure": None,
    "points": None,
}
# What a critique, a revision or an estimate may fail with without stopping the graph: the row keeps why
# (`StepFailure`) and the story still reaches the PO, without that aid. The draft was saved before: failing
# here would leave a row with no thread waiting.
STEP_ERRORS = (LLMOutputError, LLMUnavailable, EmbeddingError)


def failure_reason(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:300]


def cited_statements(story: UserStory, story_input: StoryInput) -> list[str]:
    """René's statements of the needs the story cites, in the order cited: what the critic judges « valuable »
    against and what the Plane « Pourquoi » shows. A story with no need refs falls back on the shown needs
    of its feedback."""
    by_ref = {need.ref: need.statement for need in story_input.needs}
    if story.evidence_needs:
        return [by_ref[ref] for ref in story.evidence_needs if ref in by_ref]
    cited = set(story.evidence_ids)
    return [need.statement for need in story_input.needs if str(need.ref.feedback_id) in cited]


def verdict_of(state: StoryState) -> InvestVerdict | None:
    critique = state.get("critique")
    return None if critique is None else InvestVerdict.model_validate(critique)


def estimate_of(state: StoryState) -> Estimate | None:
    result = state.get("estimate")
    return None if result is None else Estimate.model_validate(result)


# ── The work log (ADR-126): each model step on the story, told with its request ─────────────────────


def draft_key(request_id: int) -> str:
    """A new story's key in its run's work log until its row exists (`draft` maps it to its id)."""
    return f"request-{request_id}"


@dataclass(frozen=True)
class Told:
    """One step's work on a saved story, begun when made: `done` with what it found, or `failed` (a failure
    that does not stop the graph, by its error's type)."""

    work: WorkLog
    step: str
    story_id: int
    request_id: int

    def done(self, outcome: dict[str, object]) -> None:
        self.work.end(self.step, "story", self.story_id, {**outcome, "request_id": self.request_id})

    def failed(self, error: Exception) -> None:
        told = {"reason": "step_failed", "error": type(error).__name__, "request_id": self.request_id}
        self.work.fail(self.step, "story", self.story_id, told)


def told_by(ctx: StoriesContext, state: StoryState, step: str) -> Told:
    told = Told(ctx.work, step, state["story_id"], state["request_id"])
    ctx.work.start(step, "story", told.story_id, {"request_id": told.request_id})
    return told


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def load_request(state: StoryState, runtime: Context) -> StoryState:
    request = await runtime.context.basis.request_for_draft(state["request_id"])
    return {"input": basis_select.story_input(request).model_dump(mode="json")}  # NotAStory for a bug


async def draft(state: StoryState, runtime: Context) -> StoryState:
    """S1's drafter. The row is created (or, on a regenerate, rewritten with its assessment cleared) with
    what the draft read (`basis`) and the run that wrote it (`drafted_run_id`)."""
    ctx = runtime.context
    request = {"request_id": state["request_id"]}
    target = state.get("story_id") or draft_key(state["request_id"])  # a new story has no id yet
    ctx.work.start("draft", "story", target, request)
    story_input = StoryInput.model_validate(state["input"])
    drafted = await ctx.drafter.draft(ctx.router, story_input)
    story = drafted.story
    basis = StoryBasis(
        needs=tuple(need.ref for need in story_input.needs),
        theme_id=story_input.theme_id,
        problem_index=drafted.problem_index,
        problem=story.problem,
        ranking_run_id=story_input.ranking_run_id,
        rank=story_input.rank,
    )
    if "story_id" in state:  # regenerate: the same story, a new text; the old verdict and estimate go
        story_id = state["story_id"]
        await ctx.store.update_story(
            story_id,
            story=story,
            basis=basis,
            drafted_run_id=ctx.run_id,
            status="draft",
            clear_assessment=True,
            redrafted=True,
        )
    else:
        story_id = await ctx.store.create_story(
            state["request_id"],
            state["thread_id"],
            story,
            basis,
            drafted_run_id=ctx.run_id,
            batch_run_id=state.get("batch_run_id"),
        )
    drafted_outcome = {**request, "title": story.title}  # René's own words: the list types the title in
    if isinstance(target, str):
        ctx.work.map_draft("draft", "story", target, story_id, drafted_outcome)
    else:
        ctx.work.end("draft", "story", story_id, drafted_outcome)
    return {
        "story_id": story_id,
        "story": story.model_dump(mode="json"),
        "basis": basis.model_dump(mode="json"),
        "status": "draft",
        **FRESH,
    }


async def sibling_titles(state: StoryState, runtime: Context) -> list[str]:
    """The titles of the request's other stories the PO has not set aside, newest first."""
    rows = await runtime.context.store.list_stories(request_id=state["request_id"])
    return [row.title for row in rows if row.id != state["story_id"] and row.status != "set_aside"]


async def invest_critic(state: StoryState, runtime: Context) -> StoryState:
    ctx = runtime.context
    story = UserStory.model_validate(state["story"])
    needs = cited_statements(story, StoryInput.model_validate(state["input"]))
    siblings = await sibling_titles(state, runtime)
    told = told_by(ctx, state, "invest_critic")
    try:
        critiqued = await ctx.critic.critique(ctx.router, story, needs, siblings)
    except STEP_ERRORS as e:
        reason = failure_reason(e)
        told.failed(e)
        await ctx.store.update_story(state["story_id"], invest=StepFailure(failure=reason))
        return {"critique": None, "invest_failure": reason}
    verdict = InvestVerdict(
        passed=invest.passed(critiqued.criteria),
        revisions=state.get("revisions", 0),
        prompt=critiqued.prompt,
        criteria=critiqued.criteria,
    )
    await ctx.store.update_story(state["story_id"], invest=verdict)
    told.done({"passed": verdict.passed})
    return {"critique": verdict.model_dump(mode="json"), "invest_failure": None}


def after_critic(state: StoryState) -> str:
    critique = state.get("critique")
    return invest.after_critic(None if critique is None else critique["passed"], state.get("revisions", 0))


async def revise(state: StoryState, runtime: Context) -> StoryState:
    ctx = runtime.context
    verdict = InvestVerdict.model_validate(state["critique"])  # `after_critic` sends only a verdict here
    story_input = StoryInput.model_validate(state["input"])
    told = told_by(ctx, state, "revise")
    try:
        revised = await ctx.drafter.revise(
            ctx.router, story_input, UserStory.model_validate(state["story"]), verdict.criteria
        )
    except STEP_ERRORS as e:  # the text stays as critiqued; the verdict says the revision failed
        reason = failure_reason(e)
        told.failed(e)
        kept = verdict.model_copy(update={"revise_failure": reason})
        await ctx.store.update_story(state["story_id"], invest=kept)
        return {"critique": kept.model_dump(mode="json"), "revise_failure": reason}
    await ctx.store.update_story(state["story_id"], story=revised.story)
    revisions = state.get("revisions", 0) + 1
    told.done({"revisions": revisions})
    return {"story": revised.story.model_dump(mode="json"), "revisions": revisions}


def after_revise(state: StoryState) -> str:
    """A revised story is critiqued again; one whose revision failed is estimated as it is."""
    return "estimate" if state.get("revise_failure") else "invest_critic"


async def estimate(state: StoryState, runtime: Context) -> StoryState:
    ctx = runtime.context
    told = told_by(ctx, state, "estimate")
    try:
        estimated = await ctx.estimator.estimate(ctx.router, UserStory.model_validate(state["story"]))
    except STEP_ERRORS as e:
        reason = failure_reason(e)
        told.failed(e)
        await ctx.store.update_story(state["story_id"], estimate=StepFailure(failure=reason))
        return {"estimate": None, "estimate_failure": reason}
    result = estimated.estimate
    await ctx.store.update_story(state["story_id"], estimate=result, points=result.points)
    told.done({"points": result.points})
    return {"estimate": result.model_dump(mode="json"), "estimate_failure": None}


async def review(state: StoryState) -> StoryState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt(
        {
            "story_id": state["story_id"],
            "story": state["story"],
            "invest": state.get("critique"),
            "estimate": state.get("estimate"),
        }
    )
    return {"decision": ReviewDecision.model_validate(answer).model_dump(mode="json")}


AFTER_REVIEW = {
    "approve": "approve",
    "set_aside": "set_aside",
    "take_back": "take_back",
    "regenerate": "draft",
    "edit": "apply_edit",
}


def after_review(state: StoryState) -> str:
    return AFTER_REVIEW[state["decision"]["action"]]


CODE_FIELDS = ("evidence_ids", "evidence_needs", "problem", "module")  # set by code, never by the PO's edits


class Edited(TypedDict, total=False):
    """What the PO's words change in the state and on the row: the story, the stale aids if any, and the
    PO's points when they set them."""

    story: UserStory
    verdict: InvestVerdict | None
    estimate: Estimate | None
    points: int | None


def with_pos_words(state: StoryState) -> tuple[StoryState, Edited]:
    """The PO's words, code's evidence: the citations, the problem and the module stay as code set them.
    When the text differs from the reviewed one, the verdict and the estimate are marked `stale` (they
    describe another text); the points stay unless the PO set theirs (ADR-127), René's estimate kept beside
    them. Returns the state's update and what the row saves."""
    reviewed = UserStory.model_validate(state["story"])
    decision = ReviewDecision.model_validate(state["decision"])
    story = reviewed
    if decision.story is not None:
        story = decision.story.model_copy(update={name: getattr(reviewed, name) for name in CODE_FIELDS})
    update: StoryState = {"story": story.model_dump(mode="json")}
    saved: Edited = {"story": story, "verdict": None, "estimate": None, "points": decision.points}
    if decision.points is not None:
        update["points"] = decision.points
    if story != reviewed:
        if (verdict := verdict_of(state)) is not None:
            stale_verdict = verdict.model_copy(update={"stale": True})
            saved["verdict"] = stale_verdict
            update["critique"] = stale_verdict.model_dump(mode="json")
        if (estimated := estimate_of(state)) is not None:
            stale_estimate = estimated.model_copy(update={"stale": True})
            saved["estimate"] = stale_estimate
            update["estimate"] = stale_estimate.model_dump(mode="json")
    return update, saved


async def apply_edit(state: StoryState, runtime: Context) -> StoryState:
    """The PO's edit at the review (`edit`): saved on the row and in the thread, then back to the review."""
    update, saved = with_pos_words(state)
    await runtime.context.store.edit_story(
        state["story_id"],
        saved["story"],
        invest=saved["verdict"],
        estimate=saved["estimate"],
        points=saved["points"],
    )
    return update


async def approve(state: StoryState, runtime: Context) -> StoryState:
    """The PO's words, code's evidence (`with_pos_words`), status `approved`."""
    update, saved = with_pos_words(state)
    await runtime.context.store.update_story(
        state["story_id"],
        story=saved["story"],
        status="approved",
        invest=saved["verdict"],
        estimate=saved["estimate"],
        points=saved["points"],
    )
    return {**update, "status": "approved"}


async def push_to_plane(state: StoryState, runtime: Context) -> StoryState:
    """The payload by code, pushed once. A `PlaneError` is saved as `push_error` and raised again: the thread
    stays pending here, and `runner.retry_push` runs this node again on the same thread (D6)."""
    ctx = runtime.context
    story_id = state["story_id"]
    story = UserStory.model_validate(state["story"])
    story_input = StoryInput.model_validate(state["input"])
    category = await ctx.category(state["request_id"]) if ctx.category is not None else None
    item = plane_payload(
        story_id,
        story,
        estimate_of(state),
        category=category,
        parent=story_input.backlog,
        feedback_links=feedback_links(story, ctx.web_url),
        statements=cited_statements(story, story_input),
        points=state.get("points"),
    )
    try:
        async with ctx.plane() as plane:
            created = await push(plane, ctx.project, story_id, item)
    except PlaneError as e:
        await ctx.store.update_story(story_id, push_error=failure_reason(e))
        raise
    ref = f"{ctx.project}-{created.sequence_id}"
    await ctx.store.update_story(
        story_id, status="pushed", plane_issue_id=created.id, plane_ref=ref, clear_push_error=True
    )
    return {"status": "pushed", "plane_issue_id": created.id, "plane_ref": ref, "push_error": None}


async def export(state: StoryState, runtime: Context) -> StoryState:
    key = await export_story(
        runtime.context.exports,
        state["story_id"],
        UserStory.model_validate(state["story"]),
        estimate_of(state),
        state.get("plane_ref"),
    )
    return {"export_key": key}


async def set_aside(state: StoryState, runtime: Context) -> StoryState:
    """« Laisser de côté »: kept, editable, back at the review (the runner lets it `edit`, `take_back`)."""
    await runtime.context.store.update_story(state["story_id"], status="set_aside")
    return {"status": "set_aside"}


async def take_back(state: StoryState, runtime: Context) -> StoryState:
    """« Reprendre »: the set-aside story waits for the PO's decision again."""
    await runtime.context.store.take_back(state["story_id"])
    return {"status": "draft"}


def build_graph() -> StateGraph[StoryState, StoriesContext, StoryState, StoryState]:
    graph = StateGraph(StoryState, context_schema=StoriesContext)
    graph.add_node("load_request", load_request)
    graph.add_node("draft", draft)
    graph.add_node("invest_critic", invest_critic)
    graph.add_node("revise", revise)
    graph.add_node("estimate", estimate)
    graph.add_node("review", review)
    graph.add_node("apply_edit", apply_edit)
    graph.add_node("approve", approve)
    graph.add_node("push_to_plane", push_to_plane)
    graph.add_node("export", export)
    graph.add_node("set_aside", set_aside)
    graph.add_node("take_back", take_back)
    graph.add_edge(START, "load_request")
    graph.add_edge("load_request", "draft")
    graph.add_edge("draft", "invest_critic")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("invest_critic", after_critic, ["revise", "estimate"])
    graph.add_conditional_edges("revise", after_revise, ["invest_critic", "estimate"])
    graph.add_edge("estimate", "review")
    graph.add_conditional_edges(
        "review", after_review, ["approve", "set_aside", "take_back", "draft", "apply_edit"]
    )
    graph.add_edge("apply_edit", "review")
    graph.add_edge("set_aside", "review")
    graph.add_edge("take_back", "review")
    graph.add_edge("approve", "push_to_plane")
    graph.add_edge("push_to_plane", "export")
    graph.add_edge("export", END)
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)  # drawn by the console; runs compile with the checkpointer
