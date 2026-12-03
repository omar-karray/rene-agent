"""The `stories` graph (T6.4, ARCHITECTURE §4.4 « Formaliser »): a feature request → a story the PO approves
→ a Plane work item. The agent never writes to the backlog without the PO (hard rule 4).

  START ─ load_request ─ draft ─ review ⏸ ─┬─ approve ─ push_to_plane ─ export ─ END
                            ▲              ├─ reject ─ END
                            └──────────────┘ regenerate

- `load_request` (store): the feature request and its evidence (T4.4). A request that is mostly bugs is
  refused (`NotAStory`): a bug goes to severity triage (signal #9), never into a story.
- `draft` (model, T6.1 `StoryDrafter`): writes the story and saves it as a `draft` row under this thread.
- `review`: `interrupt()` and nothing else. LangGraph re-runs an interrupted node from its start when it is
  resumed, so this node does no work before the interrupt; the PO's answer comes back as its return value.
  While it waits, the thread is checkpointed in Postgres (`app/db/checkpointer.py`): it survives a restart.
- `approve` (code): the PO's edited text if any, with the evidence ids kept as code set them (the PO edits
  words, not the proof) and the persona checked against the canon; status `approved`.
- `push_to_plane` (code), idempotent: the work item carries `external_source = po-copilot` and
  `external_id = story-<id>`. It is looked up first, and Plane answers 409 with the existing id to a create
  that races with another; either way one story is one work item, even when the node runs again after a
  crash. Status `pushed` and the work item id are saved once Plane has answered.
- `export` (code): the story as Markdown in storage, `exports/stories/story-<id>.md`, best effort (a storage
  failure never undoes a push).
- `reject` (code): status `rejected`; nothing leaves PO Copilot. `regenerate` drafts again in the same row.

`start_story` and `resume_story` run the graph with the checkpointer, each invocation recorded as a `run` with
its steps and model calls (TC.3, TC.4).
"""

import asyncio
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from datetime import datetime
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
from app.core.llm import LLMRouter
from app.domain.story import UserStory, to_html, to_markdown
from app.graphs.calls import CallLog, CallSink
from app.graphs.recorder import StepRecorder
from app.graphs.stories_draft import StoryDrafter, StoryRequest
from app.graphs.stories_store import Status, StoriesStore, StoryRecord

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
    plane: Callable[[], AbstractAsyncContextManager[PlanePort]]  # opened for the push only
    exports: ExportSink
    checkpointer: BaseCheckpointSaver[Any]
    clock: Callable[[], datetime]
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


async def draft(state: StoriesState, runtime: Context) -> StoriesState:
    ctx = runtime.context
    drafted = await ctx.drafter.draft(ctx.router, StoryRequest.model_validate(state["request"]))
    story = drafted.story
    if "story_id" in state:  # regenerate: the same story, a new text
        await ctx.store.update_story(state["story_id"], story=story, status="draft")
        story_id = state["story_id"]
    else:
        story_id = await ctx.store.create_story(state["feature_request_id"], state["thread_id"], story)
    return {"story_id": story_id, "story": story.model_dump(mode="json"), "status": "draft"}


async def review(state: StoriesState) -> StoriesState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt({"story_id": state["story_id"], "story": state["story"]})
    return {"decision": ReviewDecision.model_validate(answer).model_dump(mode="json")}


def after_review(state: StoriesState) -> str:
    return {"approve": "approve", "reject": "reject", "regenerate": "draft"}[state["decision"]["action"]]


async def approve(state: StoriesState, runtime: Context) -> StoriesState:
    drafted = UserStory.model_validate(state["story"])
    decision = ReviewDecision.model_validate(state["decision"])
    story = drafted
    if decision.story is not None:  # the PO's words, the code's evidence
        story = decision.story.model_copy(update={"evidence_ids": drafted.evidence_ids})
    await runtime.context.store.update_story(state["story_id"], story=story, status="approved")
    return {"story": story.model_dump(mode="json"), "status": "approved"}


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
                description_html=to_html(story),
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
        key, (to_markdown(story) + footer).encode(), "text/markdown; charset=utf-8"
    )
    return {"export_key": key if ok else None}


async def reject(state: StoriesState, runtime: Context) -> StoriesState:
    await runtime.context.store.update_story(state["story_id"], status="rejected")
    return {"status": "rejected"}


def build_graph() -> StateGraph[StoriesState, StoriesContext, StoriesState, StoriesState]:
    graph = StateGraph(StoriesState, context_schema=StoriesContext)
    graph.add_node("load_request", load_request)
    graph.add_node("draft", draft)
    graph.add_node("review", review)
    graph.add_node("approve", approve)
    graph.add_node("push_to_plane", push_to_plane)
    graph.add_node("export", export)
    graph.add_node("reject", reject)
    graph.add_edge(START, "load_request")
    graph.add_edge("load_request", "draft")
    graph.add_edge("draft", "review")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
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
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    export_key: str | None = None


_locks: dict[int, asyncio.Lock] = {}  # one decision at a time per story, in this process


def _graph(context: StoriesContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=context.checkpointer, name="stories")


async def _invoke(context: StoriesContext, graph_input: Any, thread_id: str) -> StoryOutcome:
    router = context.router
    provider = router.active
    model = router.configs[provider].model if provider != "replay" else "replay"
    run_id = await context.store.start_run(context.clock(), provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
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
        await context.store.finish_run(run_id, context.clock(), {"error": error, "steps": steps()})
        raise
    snapshot = await graph.aget_state(config)
    outcome = StoryOutcome(
        run_id=run_id,
        story_id=state["story_id"],
        thread_id=thread_id,
        status=state["status"],
        waiting=bool(snapshot.interrupts),
        story=UserStory.model_validate(state["story"]),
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
        "seconds": round(time.perf_counter() - started, 2),
        "steps": steps(),
    }
    await context.store.finish_run(run_id, context.clock(), stats)
    return outcome


async def start_story(context: StoriesContext, feature_request_id: int) -> StoryOutcome:
    """Draft a story for the feature request; the graph pauses at the review (`waiting`)."""
    thread_id = f"story-{uuid4().hex}"
    graph_input: StoriesState = {"feature_request_id": feature_request_id, "thread_id": thread_id}
    return await _invoke(context, graph_input, thread_id)


async def waiting_story(context: StoriesContext, story_id: int) -> tuple[StoryRecord, bool]:
    """The story row and whether its thread is paused at the review."""
    record = await context.store.get_story(story_id)
    if record is None:
        raise StoryNotFound(f"story {story_id} does not exist")
    snapshot = await _graph(context).aget_state({"configurable": {"thread_id": record.thread_id}})
    return record, bool(snapshot.interrupts)


async def resume_story(context: StoriesContext, story_id: int, decision: ReviewDecision) -> StoryOutcome:
    """Continue the paused thread with the PO's decision. Only a waiting story can be decided, once."""
    check_edits(decision, context.drafter.persona_ids)
    lock = _locks.setdefault(story_id, asyncio.Lock())
    async with lock:
        record, waiting = await waiting_story(context, story_id)
        if not waiting:
            raise NotWaiting(f"story {story_id} is {record.status}, not waiting for a review")
        return await _invoke(context, Command(resume=decision.model_dump(mode="json")), record.thread_id)
