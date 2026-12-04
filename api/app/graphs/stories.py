"""The `stories` graph (T6.2, T6.3, T6.4; ARCHITECTURE §4.4 « Formaliser »): a feature request → a story
critiqued, revised and estimated by the agent → approved by the PO → a Plane work item. The agent never writes
to the backlog without the PO (hard rule 4).

  START ─ load_request ─ draft ─ invest_critic ─┬─ estimate ─ review ⏸ ─┬─ approve ─ push_to_plane ─ export
                           ▲          ▲         │                       ├─ reject ─ END
                           │          └ revise ─┘ (≤ 2, then estimate)   │
                           └─────────────────────────────────────────────┘ regenerate

- `load_request` (store): the feature request and its evidence (T4.4). A request that is mostly bugs is
  refused (`NotAStory`): a bug goes to severity triage (signal #9), never into a story.
- `draft` (model, T6.1 `StoryDrafter`): writes the story and saves it as a `draft` row under this thread. A
  regenerate drafts again in the same row and clears the previous verdict, estimate and points, on the row
  and in the state: they were about another text.
- `invest_critic` (model, T6.2 `StoryCritic`): an INVEST verdict, saved on the row. `after_critic` (code,
  `domain/invest.py`) sends a story with a `ko` to `revise`, at most `MAX_REVISIONS` (2) times; then, passed
  or not, to `estimate`. Model calls per draft: 3 when the first critique passes, 7 at worst.
- `revise` (model, `StoryDrafter.revise`): the story rewritten on the critic's fixes, same evidence, same
  checks; back to `invest_critic`. A revision that fails keeps the previous text and goes on to `estimate`.
- `estimate` (model, T6.3 `StoryEstimator`): Fibonacci points relative to the canon's reference stories,
  saved on the row (`estimate`, `points`).
- A critique, a revision or an estimate that fails (invalid answer after the retry, provider or embedding
  model lost) never stops the graph: the row keeps why (`StepFailure`) and the story still reaches the PO,
  without that aid. The draft was saved before: failing here would leave a row with no thread waiting.
- `review`: `interrupt()` and nothing else. LangGraph re-runs an interrupted node from its start when it is
  resumed, so this node does no work before the interrupt; the PO's answer comes back as its return value.
  While it waits, the thread is checkpointed in Postgres (`app/db/checkpointer.py`): it survives a restart.
- `approve` (code): the PO's edited text if any, with the evidence ids kept as code set them (the PO edits
  words, not the proof) and the persona checked against the canon; status `approved`. When the approved text
  differs from the reviewed one, the verdict and the estimate are marked `stale` (they describe the agent's
  text); the points stay, and the PO adjusts Effort in prioritize (ADR-039).
- `push_to_plane` (code), idempotent: the work item carries `external_source = po-copilot` and
  `external_id = story-<id>`. It is looked up first, and Plane answers 409 with the existing id to a create
  that races with another; either way one story is one work item, even when the node runs again after a
  crash. The description carries the estimate's line. Status `pushed` and the work item id are saved once
  Plane has answered.
- `export` (code): the story as Markdown in storage, `exports/stories/story-<id>.md`, best effort (a storage
  failure never undoes a push).
- `reject` (code): status `rejected`; nothing leaves René. `regenerate` drafts again in the same row.

The state keys added in T6.2/T6.3 (`critique`, `estimate`, `revisions`, …) are read with `.get()` from
`review` on: a thread paused before them resumes to the end. `start_story` and `resume_story` run the graph
with the checkpointer, each invocation recorded as a `run` with its steps and model calls (TC.3, TC.4).

`generated_by` (the « IA » chip, `app/provenance.py`) names the run that drafted the current text (an approve
or a reject wrote none) and the prompts behind what the PO reads: `draft_story`, `revise_story` when a
revision rewrote it, and the refs the verdict and the estimate stored with themselves.
"""

import asyncio
import time
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from typing import Any, Literal, Protocol, TypedDict, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ConfigDict, model_validator

from app.connectors.plane import NewWorkItem, PlaneConflict, Project, WorkItem
from app.core.embeddings import EmbeddingError
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable
from app.domain import invest
from app.domain.estimation import Estimate
from app.domain.invest import InvestVerdict
from app.domain.story import UserStory, to_html, to_markdown
from app.graphs.calls import CallLog, CallSink
from app.graphs.recorder import StepRecorder
from app.graphs.stories_critic import StoryCritic
from app.graphs.stories_draft import StoryDrafter, StoryRequest
from app.graphs.stories_estimate import StoryEstimator
from app.graphs.stories_store import Status, StepFailure, StoriesStore, StoryRecord, StoryRow
from app.provenance import GeneratedBy, generated_by

EXTERNAL_SOURCE = "po-copilot"
EXPORT_PREFIX = "exports/stories"


class NotAStory(ValueError):
    """The feature request is a bug cluster: severity triage, not a story."""


class StoryNotFound(LookupError):
    pass


class NotWaiting(RuntimeError):
    """The story is not paused at the PO's review (decided already, or its thread is gone)."""


# ── Ports ───────────────────────────────────────────────────────────────────────────────────────────


class PlanePort(Protocol):
    """What the push needs from `PlaneClient` (faked in the tests)."""

    async def projects(self) -> list[Project]: ...

    async def find_work_item(
        self, project_id: str, external_source: str, external_id: str
    ) -> WorkItem | None: ...

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem: ...


class ExportSink(Protocol):
    async def put_best_effort(self, key: str, data: bytes, content_type: str = ...) -> bool: ...


# ── The PO's decision ───────────────────────────────────────────────────────────────────────────────


class ReviewDecision(BaseModel):
    """What the PO answers at the review: approve (with the edited story, or as drafted), reject, or ask for
    another draft."""

    model_config = ConfigDict(frozen=True)

    action: Literal["approve", "reject", "regenerate"]
    story: UserStory | None = None  # the PO's edits, with `approve` only

    @model_validator(mode="after")
    def _edits_only_on_approve(self) -> "ReviewDecision":
        if self.story is not None and self.action != "approve":
            raise ValueError("an edited story comes with `approve` only")
        return self


def check_edits(decision: ReviewDecision, persona_ids: frozenset[str]) -> None:
    """What the API refuses before resuming (422): a persona outside the canon."""
    if decision.story is not None and decision.story.persona_id not in persona_ids:
        raise ValueError(f"unknown persona {decision.story.persona_id!r}: one of {sorted(persona_ids)}")


# ── State and context ───────────────────────────────────────────────────────────────────────────────


class StoriesState(TypedDict, total=False):
    feature_request_id: int
    thread_id: str
    request: dict[str, Any]  # StoryRequest, as JSON: the checkpoint stores plain data
    story_id: int
    story: dict[str, Any]  # UserStory, as JSON
    critique: dict[str, Any] | None  # InvestVerdict, as JSON; None: no verdict (see invest_failure)
    invest_failure: str | None
    revisions: int  # revisions made since the draft
    revise_failure: str | None  # the last revision failed: the loop ends, the text stays
    estimate: dict[str, Any] | None  # Estimate, as JSON; None: no estimate (see estimate_failure)
    estimate_failure: str | None
    decision: dict[str, Any]  # ReviewDecision, as JSON
    status: Status
    plane_issue_id: str
    plane_ref: str  # e.g. CAD-31
    export_key: str | None


@dataclass(frozen=True)
class StoriesContext:
    """Everything a run talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    store: StoriesStore
    drafter: StoryDrafter
    critic: StoryCritic
    estimator: StoryEstimator
    plane: Callable[[], AbstractAsyncContextManager[PlanePort]]  # opened for the push only
    exports: ExportSink
    checkpointer: BaseCheckpointSaver[Any]
    project: str = "CAD"  # the Plane project's identifier
    calls: CallSink | None = None
    run_id: int = 0


Context = Runtime[StoriesContext]


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def load_request(state: StoriesState, runtime: Context) -> StoriesState:
    feature = await runtime.context.store.request(state["feature_request_id"])
    if feature.bugs:
        raise NotAStory(f"feature request {feature.feature_request_id} is a bug cluster: triage, not a story")
    return {"request": feature.request.model_dump(mode="json")}


# What a new draft starts from: no verdict, no estimate, no revision yet.
FRESH: StoriesState = {
    "critique": None,
    "invest_failure": None,
    "revisions": 0,
    "revise_failure": None,
    "estimate": None,
    "estimate_failure": None,
}
# What a critique, a revision or an estimate may fail with without stopping the graph (see the module doc).
STEP_ERRORS = (LLMOutputError, LLMUnavailable, EmbeddingError)


def failure_reason(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:300]


async def draft(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    drafted = await ctx.drafter.draft(ctx.router, StoryRequest.model_validate(state["request"]))
    story = drafted.story
    if "story_id" in state:  # regenerate: the same story, a new text; the old verdict and estimate go
        await ctx.store.update_story(state["story_id"], story=story, status="draft", clear_assessment=True)
        story_id = state["story_id"]
    else:
        story_id = await ctx.store.create_story(state["feature_request_id"], state["thread_id"], story)
    return {"story_id": story_id, "story": story.model_dump(mode="json"), "status": "draft", **FRESH}


async def invest_critic(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    try:
        critiqued = await ctx.critic.critique(ctx.router, UserStory.model_validate(state["story"]))
    except STEP_ERRORS as e:
        reason = failure_reason(e)
        await ctx.store.update_story(state["story_id"], invest=StepFailure(failure=reason))
        return {"critique": None, "invest_failure": reason}
    verdict = InvestVerdict(
        passed=invest.passed(critiqued.criteria),
        revisions=state.get("revisions", 0),
        prompt=critiqued.prompt,
        criteria=critiqued.criteria,
    )
    await ctx.store.update_story(state["story_id"], invest=verdict)
    return {"critique": verdict.model_dump(mode="json"), "invest_failure": None}


def after_critic(state: StoriesState) -> str:
    critique = state.get("critique")
    return invest.after_critic(None if critique is None else critique["passed"], state.get("revisions", 0))


async def revise(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    verdict = InvestVerdict.model_validate(state["critique"])  # `after_critic` sends only a verdict here
    request = StoryRequest.model_validate(state["request"])
    try:
        revised = await ctx.drafter.revise(
            ctx.router, request, UserStory.model_validate(state["story"]), verdict.criteria
        )
    except STEP_ERRORS as e:  # the text stays as critiqued; the verdict says the revision failed
        reason = failure_reason(e)
        kept = verdict.model_copy(update={"revise_failure": reason})
        await ctx.store.update_story(state["story_id"], invest=kept)
        return {"critique": kept.model_dump(mode="json"), "revise_failure": reason}
    await ctx.store.update_story(state["story_id"], story=revised.story)
    return {"story": revised.story.model_dump(mode="json"), "revisions": state.get("revisions", 0) + 1}


def after_revise(state: StoriesState) -> str:
    """A revised story is critiqued again; one whose revision failed is estimated as it is."""
    return "estimate" if state.get("revise_failure") else "invest_critic"


async def estimate(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    try:
        estimated = await ctx.estimator.estimate(ctx.router, UserStory.model_validate(state["story"]))
    except STEP_ERRORS as e:
        reason = failure_reason(e)
        await ctx.store.update_story(state["story_id"], estimate=StepFailure(failure=reason))
        return {"estimate": None, "estimate_failure": reason}
    result = estimated.estimate
    await ctx.store.update_story(state["story_id"], estimate=result, points=result.points)
    return {"estimate": result.model_dump(mode="json"), "estimate_failure": None}


async def review(state: StoriesState) -> StoriesState:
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


def after_review(state: StoriesState) -> str:
    return {"approve": "approve", "reject": "reject", "regenerate": "draft"}[state["decision"]["action"]]


async def approve(state: StoriesState, runtime: Context) -> StoriesState:
    reviewed = UserStory.model_validate(state["story"])
    decision = ReviewDecision.model_validate(state["decision"])
    story = reviewed
    if decision.story is not None:  # the PO's words, the code's evidence
        story = decision.story.model_copy(update={"evidence_ids": reviewed.evidence_ids})
    update: StoriesState = {"story": story.model_dump(mode="json"), "status": "approved"}
    verdict = estimated = None
    if story != reviewed:  # the verdict and the estimate describe the agent's text, not the approved one
        if (critique := state.get("critique")) is not None:
            verdict = InvestVerdict.model_validate(critique).model_copy(update={"stale": True})
            update["critique"] = verdict.model_dump(mode="json")
        if (result := state.get("estimate")) is not None:
            estimated = Estimate.model_validate(result).model_copy(update={"stale": True})
            update["estimate"] = estimated.model_dump(mode="json")
    await runtime.context.store.update_story(
        state["story_id"], story=story, status="approved", invest=verdict, estimate=estimated
    )
    return update


def _verdict(state: StoriesState) -> InvestVerdict | None:
    critique = state.get("critique")
    return None if critique is None else InvestVerdict.model_validate(critique)


def _estimate(state: StoriesState) -> Estimate | None:
    result = state.get("estimate")
    return None if result is None else Estimate.model_validate(result)


async def push_to_plane(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    story = UserStory.model_validate(state["story"])
    external_id = f"story-{state['story_id']}"
    async with ctx.plane() as plane:
        project = next((p for p in await plane.projects() if p.identifier == ctx.project), None)
        if project is None:
            raise LookupError(f"Plane project {ctx.project} not found (make seed creates it)")
        item = await plane.find_work_item(project.id, EXTERNAL_SOURCE, external_id)
        if item is None:
            new = NewWorkItem(
                name=story.title,
                description_html=to_html(story, _estimate(state)),
                external_source=EXTERNAL_SOURCE,
                external_id=external_id,
            )
            try:
                item = await plane.create_work_item(project.id, new)
            except PlaneConflict as e:  # created meanwhile (a retried push): the existing item is ours
                item_id, ref = e.existing_id, None
            else:
                item_id, ref = item.id, f"{ctx.project}-{item.sequence_id}"
        else:
            item_id, ref = item.id, f"{ctx.project}-{item.sequence_id}"
    await ctx.store.update_story(state["story_id"], status="pushed", plane_issue_id=item_id)
    return {"status": "pushed", "plane_issue_id": item_id, "plane_ref": ref or item_id}


async def export(state: StoriesState, runtime: Context) -> StoriesState:
    story = UserStory.model_validate(state["story"])
    key = f"{EXPORT_PREFIX}/story-{state['story_id']}.md"
    footer = f"\nPlane : {state.get('plane_ref', state.get('plane_issue_id', ''))}\n"
    ok = await runtime.context.exports.put_best_effort(
        key, (to_markdown(story, _estimate(state)) + footer).encode(), "text/markdown; charset=utf-8"
    )
    return {"export_key": key if ok else None}


async def reject(state: StoriesState, runtime: Context) -> StoriesState:
    await runtime.context.store.update_story(state["story_id"], status="rejected")
    return {"status": "rejected"}


def build_graph() -> StateGraph[StoriesState, StoriesContext, StoriesState, StoriesState]:
    graph = StateGraph(StoriesState, context_schema=StoriesContext)
    graph.add_node("load_request", load_request)
    graph.add_node("draft", draft)
    graph.add_node("invest_critic", invest_critic)
    graph.add_node("revise", revise)
    graph.add_node("estimate", estimate)
    graph.add_node("review", review)
    graph.add_node("approve", approve)
    graph.add_node("push_to_plane", push_to_plane)
    graph.add_node("export", export)
    graph.add_node("reject", reject)
    graph.add_edge(START, "load_request")
    graph.add_edge("load_request", "draft")
    graph.add_edge("draft", "invest_critic")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("invest_critic", after_critic, ["revise", "estimate"])
    graph.add_conditional_edges("revise", after_revise, ["invest_critic", "estimate"])
    graph.add_edge("estimate", "review")
    graph.add_conditional_edges("review", after_review, ["approve", "reject", "draft"])
    graph.add_edge("approve", "push_to_plane")
    graph.add_edge("push_to_plane", "export")
    graph.add_edge("export", END)
    graph.add_edge("reject", END)
    return graph


GRAPH = build_graph().compile(name="stories")  # drawn by the console; runs compile with the checkpointer


# ── Running and resuming ────────────────────────────────────────────────────────────────────────────


class StoryOutcome(BaseModel):
    """Where a story stands after an invocation."""

    run_id: int
    story_id: int
    thread_id: str
    status: Status
    waiting: bool  # paused at the PO's review
    story: UserStory
    invest: InvestVerdict | None = None  # None: see invest_failure, or a story drafted before T6.2
    invest_failure: str | None = None
    estimate: Estimate | None = None  # None: see estimate_failure, or a story drafted before T6.3
    estimate_failure: str | None = None
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    export_key: str | None = None
    generated_by: GeneratedBy | None = None  # the run that drafted the text, and the prompts behind it


class StoryListItem(BaseModel):
    """A row of `GET /stories`: enough to list and open a story."""

    story_id: int
    feature_request_id: int
    title: str
    status: Status
    waiting: bool
    points: int | None
    invest_passed: bool | None  # None: no verdict (it failed, or the story predates T6.2)


_locks: dict[int, asyncio.Lock] = {}  # one decision at a time per story, in this process


def story_prompts(verdict: object, estimated: object) -> list[str]:
    """The prompts behind a story's text, verdict and estimate. The draft and the revision keep no ref, so
    they are named without a version; the verdict and the estimate carry theirs. A failed step wrote
    nothing."""
    prompts = ["draft_story"]
    if isinstance(verdict, InvestVerdict):
        if verdict.revisions > 0:  # counts the revisions that rewrote the text (a failed one keeps it)
            prompts.append("revise_story")
        prompts.append(verdict.prompt)
    if isinstance(estimated, Estimate):
        prompts.append(estimated.prompt)
    return prompts


async def story_provenance(
    context: StoriesContext, story_id: int, verdict: object, estimated: object
) -> GeneratedBy | None:
    """Who wrote the story as it stands; None when no drafting run is recorded."""
    run = await context.store.drafting_run(story_id)
    return generated_by(run, story_prompts(verdict, estimated))


def _graph(context: StoriesContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=context.checkpointer, name="stories")


async def _invoke(
    context: StoriesContext,
    graph_input: Any,
    thread_id: str,
    watchers: Sequence[BaseCallbackHandler] = (),
) -> StoryOutcome:
    router = context.router
    provider = router.active
    model = router.configs[provider].model if provider != "replay" else "replay"
    run_id = await context.store.start_run(provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder, *watchers]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    config: RunnableConfig = {"configurable": {"thread_id": thread_id}, "callbacks": callbacks}
    ctx = replace(context, run_id=run_id)
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    graph = _graph(ctx)
    try:
        state = cast(StoriesState, await graph.ainvoke(graph_input, config, context=ctx))
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.store.finish_run(run_id, {"error": error, "steps": steps()})
        raise
    snapshot = await graph.aget_state(config)
    outcome = StoryOutcome(
        run_id=run_id,
        story_id=state["story_id"],
        thread_id=thread_id,
        status=state["status"],
        waiting=bool(snapshot.interrupts),
        story=UserStory.model_validate(state["story"]),
        invest=_verdict(state),
        invest_failure=state.get("invest_failure"),
        estimate=_estimate(state),
        estimate_failure=state.get("estimate_failure"),
        plane_issue_id=state.get("plane_issue_id"),
        plane_ref=state.get("plane_ref"),
        export_key=state.get("export_key"),
    )
    stats = {
        "story_id": outcome.story_id,
        "status": outcome.status,
        "waiting": outcome.waiting,
        "action": state.get("decision", {}).get("action") if not outcome.waiting else None,
        "plane_ref": outcome.plane_ref,
        "revisions": state.get("revisions"),  # rounds of the INVEST loop (revise_story's measure)
        "invest_passed": None if outcome.invest is None else outcome.invest.passed,
        "points": None if outcome.estimate is None else outcome.estimate.points,
        "failures": {
            step: reason
            for step, reason in (
                ("invest_critic", outcome.invest_failure),
                ("revise", state.get("revise_failure")),
                ("estimate", outcome.estimate_failure),
            )
            if reason
        },
        "seconds": round(time.perf_counter() - started, 2),
        "steps": steps(),
    }
    await context.store.finish_run(run_id, stats)
    made = await story_provenance(context, outcome.story_id, outcome.invest, outcome.estimate)
    return outcome.model_copy(update={"generated_by": made})


async def start_story(
    context: StoriesContext, feature_request_id: int, *, watchers: Sequence[BaseCallbackHandler] = ()
) -> StoryOutcome:
    """Draft a story for the feature request; the graph pauses at the review (`waiting`). `watchers` are
    extra callback handlers on the run (the chat assistant follows the draft's steps with one)."""
    thread_id = f"story-{uuid4().hex}"
    graph_input: StoriesState = {"feature_request_id": feature_request_id, "thread_id": thread_id}
    return await _invoke(context, graph_input, thread_id, watchers)


async def waiting_story(context: StoriesContext, story_id: int) -> tuple[StoryRecord, bool]:
    """The story row and whether its thread is paused at the review."""
    record = await context.store.get_story(story_id)
    if record is None:
        raise StoryNotFound(f"story {story_id} does not exist")
    snapshot = await _graph(context).aget_state({"configurable": {"thread_id": record.thread_id}})
    return record, bool(snapshot.interrupts)


async def list_stories(context: StoriesContext, status: Status | None = None) -> list[StoryListItem]:
    """The stories, newest first. Only a draft can wait for the PO: its thread is asked whether it does (a
    draft whose run failed does not)."""
    graph = _graph(context)

    async def waiting(row: StoryRow) -> bool:
        if row.status != "draft":
            return False
        snapshot = await graph.aget_state({"configurable": {"thread_id": row.thread_id}})
        return bool(snapshot.interrupts)

    return [
        StoryListItem(
            story_id=row.id,
            feature_request_id=row.feature_request_id,
            title=row.title,
            status=row.status,
            waiting=await waiting(row),
            points=row.points,
            invest_passed=row.invest_passed,
        )
        for row in await context.store.list_stories(status)
    ]


async def resume_story(context: StoriesContext, story_id: int, decision: ReviewDecision) -> StoryOutcome:
    """Continue the paused thread with the PO's decision. Only a waiting story can be decided, once."""
    check_edits(decision, context.drafter.persona_ids)
    lock = _locks.setdefault(story_id, asyncio.Lock())
    async with lock:
        record, waiting = await waiting_story(context, story_id)
        if not waiting:
            raise NotWaiting(f"story {story_id} is {record.status}, not waiting for a review")
        return await _invoke(context, Command(resume=decision.model_dump(mode="json")), record.thread_id)
