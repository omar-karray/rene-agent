"""Running the story graphs (S2; `run_batch` S3): the public API of the package, which the routes and René's
draft-story tool import.

Each invocation of the `story` graph (a draft, a decision, a retried push) is a `run` with its steps and model
calls, on the console's model for the graph (ADR-062), with the API's shared checkpointer. `start_story` keeps
v1's signature (René's tool calls it; `tests/stories/test_packages_contract.py` pins it) and goes through the
in-flight registry (`inflight.py`, D7): a request with a draft running joins it, one with a draft waiting for
the PO gets that draft back. A request may hold several stories (rev 2, ADR-114): `another=True` drafts a
new one beside the waiting ones (« une autre story pour REQ-m »), still joining a draft in flight.

« Laisser de côté » (ADR-127): a set-aside story's thread stays at the review, so the PO can still edit it
(`edit`) or take it back (`take_back`, « Reprendre »); `ACTIONS` says which decision each status takes, and
`resume_story` refuses the others (`NotWaiting`). A thread that ended at the old `reject` node (a story
rejected before 0038, set aside since) is reopened at the review first (`reopen`), without a run. René's last
text for a story the PO edited is read from the same thread's history (`rene_story`, rule 5's marked edit).

A soft delete (rev 2, ADR-114): `delete_story` marks a draft or a set-aside story deleted, never one approved
or sent (`NotDeletable`, with the reason), nor one whose draft is still being written (`DraftInProgress`);
its thread stays parked, and `resume_story` refuses it
(`StoryDeleted`). `restore_story` is its undo, refused once the story's request is gone (`NotRestorable`,
« sans demande »). Both take the story's lock, so a delete never races the PO's approval.

A push that fails at Plane (D6) is not an error of the invocation: the story is `approved` with its
`push_error`, the outcome says so, and the run is recorded as failed. `retry_push` runs the same thread again
from `push_to_plane`, the node it stopped at: only a thread past `approve` is pending there, so the PO's
decision stays the only way to Plane (hard rule 4). One decision or retry at a time per story, per process.

`generated_by` (the « IA » chip, `app/screens/provenance.py`) names the run that drafted the current text
(`story.drafted_run_id`) and the prompts behind what the PO reads.

`run_batch` (S3) runs the `draft_stories` graph (`batch.py`): one run of its own (graph `draft_stories`,
recorded with the console's model for `stories`, which each story it drafts runs on), traced live, its
`BatchReport` kept in the run's stats. It is refused (`ModelBusy`) while another run that uses the model is
open, whichever process runs it: the local server answers one request at a time, and an analysis or a
prioritization changes the requests a batch drafts. While it runs, `batch_report` answers its report so far
(`running`), from this process.
"""

import asyncio
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, Literal, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.connectors.plane import PlaneError
from app.runtime.call_numbers import CallNumbers
from app.runtime.calls import CallLog
from app.runtime.recorder import StepRecorder
from app.runtime.trace import TraceHandler, TraceHub
from app.runtime.work import work_of
from app.screens.provenance import GeneratedBy, generated_by
from app.stories.basis.model import StoryInput
from app.stories.batch.report import build_report, lines, report_of_run, run_stats
from app.stories.context import StoriesContext
from app.stories.delivery.plane import feedback_links, plane_payload, preview
from app.stories.estimation.scale import Estimate, split_suggested
from app.stories.graphs.story import (
    StoryState,
    build_graph,
    cited_statements,
    estimate_of,
    failure_reason,
    verdict_of,
)
from app.stories.inflight import IN_FLIGHT
from app.stories.model import UserStory
from app.stories.review.invest import InvestVerdict
from app.stories.store import GRAPH_NAME, Status, StepFailure, StoryRecord
from app.stories.views import (
    BatchReport,
    BatchRequest,
    PlanePreview,
    ReviewDecision,
    StoryListItem,
    StoryOutcome,
)

PUSH_NODE = "push_to_plane"


class StoryNotFound(LookupError):
    pass


class NotWaiting(RuntimeError):
    """The story does not take this decision now: not paused at the PO's review (decided already, or its
    thread is gone), or set aside and the decision is not one a set-aside story takes (`ACTIONS`)."""


class NotRetryable(RuntimeError):
    """The story has no failed push to retry (not approved, or pushed already)."""


class StoryDeleted(RuntimeError):
    """The PO deleted the story: its parked thread is not resumed (restore it first)."""


class NotDeletable(RuntimeError):
    """The story was approved or sent to Plane: it stays (ADR-114)."""


class DraftInProgress(RuntimeError):
    """The story's draft is still being written (critique, revision, estimate): it is not deleted until it
    reaches the PO's review."""


class NotRestorable(RuntimeError):
    """The deleted story's request was deleted after it: it stays deleted, « sans demande »."""


# Which decision each status takes at the review (ADR-127): a set-aside story is kept and editable, and taken
# back before it is approved, regenerated or set aside again. Approved or sent: none (the review is behind).
ACTIONS: dict[Status, frozenset[str]] = {
    "draft": frozenset({"approve", "set_aside", "regenerate", "edit"}),
    "set_aside": frozenset({"take_back", "edit"}),
}
REVIEW_NODE = "review"
# The nodes René's text passes through before the review: a checkpoint about to run one of them holds his
# words (after `draft`, `revise` or the critique; the estimate changes no word).
RENE_NEXT = frozenset({"invest_critic", "revise", "estimate"})


def check_edits(decision: ReviewDecision, persona_ids: frozenset[str]) -> None:
    """What the API refuses before resuming (422): a persona outside the canon."""
    if decision.story is not None and decision.story.persona_id not in persona_ids:
        raise ValueError(f"unknown persona {decision.story.persona_id!r}: one of {sorted(persona_ids)}")


_locks: dict[int, asyncio.Lock] = {}  # one decision or retry at a time per story, in this process


def _lock(story_id: int) -> asyncio.Lock:
    return _locks.setdefault(story_id, asyncio.Lock())


def _graph(context: StoriesContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=context.checkpointer, name=GRAPH_NAME)


def _config(thread_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id}}


# ── Provenance ──────────────────────────────────────────────────────────────────────────────────────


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


async def story_provenance(context: StoriesContext, record: StoryRecord) -> GeneratedBy | None:
    """The run that drafted the current text (`story.drafted_run_id`) and the prompts behind the story."""
    if record.drafted_run_id is None:
        return None
    run = await context.store.run_row(record.drafted_run_id)
    return generated_by(run, story_prompts(record.invest, record.estimate))


# ── Outcomes ────────────────────────────────────────────────────────────────────────────────────────


def _outcome(
    run_id: int, thread_id: str, state: StoryState, waiting: bool, push_error: str | None
) -> StoryOutcome:
    return StoryOutcome(
        run_id=run_id,
        story_id=state["story_id"],
        thread_id=thread_id,
        status=state["status"],
        waiting=waiting,
        story=UserStory.model_validate(state["story"]),
        invest=verdict_of(state),
        invest_failure=state.get("invest_failure"),
        estimate=estimate_of(state),
        estimate_failure=state.get("estimate_failure"),
        plane_issue_id=state.get("plane_issue_id"),
        plane_ref=state.get("plane_ref"),
        export_key=state.get("export_key"),
        push_error=push_error,
    )


def outcome_of(record: StoryRecord, waiting: bool, run_id: int) -> StoryOutcome:
    """A story as its row stands, for a caller that ran nothing (a waiting draft handed back)."""
    invest, estimate = record.invest, record.estimate
    return StoryOutcome(
        run_id=run_id,
        story_id=record.id,
        thread_id=record.thread_id,
        status=record.status,
        waiting=waiting,
        story=record.story,
        invest=None if isinstance(invest, StepFailure) else invest,
        invest_failure=invest.failure if isinstance(invest, StepFailure) else None,
        estimate=None if isinstance(estimate, StepFailure) else estimate,
        estimate_failure=estimate.failure if isinstance(estimate, StepFailure) else None,
        plane_issue_id=record.plane_issue_id,
        push_error=record.push_error,
    )


def _stats(
    outcome: StoryOutcome, state: StoryState, seconds: float, steps: list[dict[str, object]]
) -> dict[str, Any]:
    return {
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
        "seconds": round(seconds, 2),
        "steps": steps,
    }


async def _invoke(
    context: StoriesContext,
    graph_input: Any,
    thread_id: str,
    watchers: Sequence[BaseCallbackHandler] = (),
) -> StoryOutcome:
    llm = await context.router.for_graph(GRAPH_NAME)  # the console's choice, pinned for this run (ADR-062)
    run_id = await context.store.start_run(llm.provider, llm.model_name)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder, *watchers]
    numbers = CallNumbers()  # one `seq` per call, in the call log and the work log alike
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls, numbers=numbers))
    config: RunnableConfig = {**_config(thread_id), "callbacks": callbacks}
    ctx = replace(context, router=llm, run_id=run_id)
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    graph = _graph(ctx)
    push_error: str | None = None
    try:
        async with work_of(run_id, GRAPH_NAME, context.works, numbers) as (work, handlers):
            callbacks.extend(handlers)  # the call that served the story, numbered as in the call log
            ran = replace(ctx, work=work)
            state = cast(StoryState, await graph.ainvoke(graph_input, config, context=ran))
    except PlaneError as e:  # the push failed after `approve`: the thread waits at `push_to_plane` (D6)
        push_error = failure_reason(e)
        state = cast(StoryState, (await graph.aget_state(config)).values)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.store.finish_run(run_id, {"error": error, "steps": steps()})
        raise
    snapshot = await graph.aget_state(config)
    waiting = bool(snapshot.interrupts) and state.get("status") == "draft"  # set aside: kept, not waiting
    outcome = _outcome(run_id, thread_id, state, waiting, push_error)
    stats = _stats(outcome, state, time.perf_counter() - started, steps())
    if push_error is not None:
        stats |= {"error": push_error, "push_error": push_error}
    await context.store.finish_run(run_id, stats)
    record = await context.store.get_story(outcome.story_id)
    made = None if record is None else await story_provenance(context, record)
    return outcome.model_copy(update={"generated_by": made})


# ── The public API ──────────────────────────────────────────────────────────────────────────────────


async def _waiting_draft(context: StoriesContext, request_id: int) -> StoryOutcome | None:
    """The request's newest draft paused at the PO's review, as it stands; None: none."""
    for item in await list_stories(context, "draft", request_id):  # newest first
        if item.waiting:
            record = await context.store.get_story(item.story_id)
            if record is not None:
                outcome = outcome_of(record, True, record.drafted_run_id or 0)
                return outcome.model_copy(update={"generated_by": await story_provenance(context, record)})
    return None


async def start_story(
    context: StoriesContext,
    request_id: int,
    *,
    another: bool = False,
    watchers: Sequence[BaseCallbackHandler] = (),
) -> StoryOutcome:
    """Draft a story for the request; the graph pauses at the review (`waiting`). Joins the request's draft in
    flight, or returns its newest waiting one (D7), unless `another` asks for a new story beside it.
    `watchers` are extra callback handlers on the run (René follows the draft's steps with one). Raises
    `RequestNotFound`, `NotAStory`, `LLMUnavailable`, `LLMOutputError`."""

    async def start() -> StoryOutcome:
        if not another and (waiting := await _waiting_draft(context, request_id)) is not None:
            return waiting
        thread_id = f"story-{uuid4().hex}"
        graph_input: StoryState = {
            "request_id": request_id,
            "thread_id": thread_id,
            "batch_run_id": context.batch_run_id,
        }
        return await _invoke(context, graph_input, thread_id, watchers)

    return await IN_FLIGHT.draft_once(request_id, start)


async def resume_story(context: StoriesContext, story_id: int, decision: ReviewDecision) -> StoryOutcome:
    """Continue the paused thread with the PO's decision, when its status takes it (`ACTIONS`, `NotWaiting`
    otherwise). A set-aside story whose thread ended before 0038 is reopened at the review first. An approval
    whose push fails answers the story `approved` with its `push_error` (D6)."""
    check_edits(decision, context.drafter.persona_ids)
    async with _lock(story_id):
        record = await _record(context, story_id)
        if record.deleted_at is not None:
            raise StoryDeleted(f"story {story_id} is deleted: restore it before deciding")
        if decision.action not in ACTIONS.get(record.status, frozenset()):
            raise NotWaiting(f"story {story_id} is {record.status}: it does not take `{decision.action}`")
        paused = await _paused(context, record)
        if not paused and record.status == "set_aside":
            paused = await reopen(context, record)
        if not paused:
            raise NotWaiting(f"story {story_id} is {record.status}, not waiting for a review")
        return await _invoke(context, Command(resume=decision.model_dump(mode="json")), record.thread_id)


async def _paused(context: StoriesContext, record: StoryRecord) -> bool:
    """Its thread is paused at the review (`interrupt()`)."""
    return bool((await _graph(context).aget_state(_config(record.thread_id))).interrupts)


async def reopen(context: StoriesContext, record: StoryRecord) -> bool:
    """A set-aside story whose thread ended at the `reject` node of before 0038: its state is written as if
    `set_aside` had just run (status `set_aside`), and the thread runs to the review, where it pauses. No
    model call and no run: `review` only calls `interrupt()`. False when the thread holds no story (it never
    reached a draft)."""
    graph = _graph(context)
    config = _config(record.thread_id)
    if "story_id" not in (await graph.aget_state(config)).values:
        return False
    await graph.aupdate_state(config, {"status": "set_aside"}, as_node="set_aside")
    await graph.ainvoke(None, config, context=context)
    return await _paused(context, record)


async def rene_story(context: StoriesContext, record: StoryRecord) -> UserStory | None:
    """René's last text for the story (ADR-127 rule 5), read from its thread's history: the newest checkpoint
    taken while his draft went through its critique and estimate, before any review. None when the story
    shows his text as it is (the PO changed nothing since), or when the thread keeps none."""
    async for snapshot in _graph(context).aget_state_history(_config(record.thread_id)):
        if RENE_NEXT.intersection(snapshot.next) and "story" in snapshot.values:
            words = UserStory.model_validate(snapshot.values["story"])
            return None if words == record.story else words
    return None


async def retry_push(context: StoriesContext, story_id: int) -> StoryOutcome:
    """`POST /stories/{id}/push`: the same thread re-invoked from its failed `push_to_plane` (D6). Only an
    approved story with a `push_error` (`NotRetryable` otherwise); one work item, never two."""
    async with _lock(story_id):
        record = await _record(context, story_id)
        snapshot = await _graph(context).aget_state(_config(record.thread_id))
        pending = tuple(snapshot.next) == (PUSH_NODE,)  # only a thread past `approve` waits there
        if record.status != "approved" or record.push_error is None or not pending:
            raise NotRetryable(f"story {story_id} is {record.status}, with no failed push to retry")
        return await _invoke(context, None, record.thread_id)


async def waiting_story(context: StoriesContext, story_id: int) -> tuple[StoryRecord, bool]:
    """The story row and whether it waits for the PO's decision: a draft whose thread is paused at the
    review, not deleted (a deleted one's thread stays parked, waiting for nothing; a set-aside one's waits
    for « Reprendre », not for a decision). `StoryNotFound`."""
    record = await _record(context, story_id)
    if record.deleted_at is not None or record.status != "draft":
        return record, False
    return record, await _paused(context, record)


async def delete_story(context: StoriesContext, story_id: int) -> StoryRecord:
    """Soft-deletes a draft or a set-aside story (`story.deleted`); a deleted one is answered as it is.
    `StoryNotFound`; `NotDeletable` for a story approved or sent, with its Plane item when it has one;
    `DraftInProgress` while its draft is being written (a regenerate holds the story's lock already)."""
    async with _lock(story_id):
        record = await _record(context, story_id)
        if record.deleted_at is not None:
            return record
        if record.status in ("approved", "pushed"):
            sent = f", sent to Plane as {record.plane_issue_id}" if record.plane_issue_id else ""
            raise NotDeletable(f"story {story_id} is {record.status}{sent}: it cannot be deleted")
        if await _being_drafted(context, record):
            raise DraftInProgress(
                f"story {story_id} is still being drafted: delete it once it waits for review"
            )
        await context.store.delete_story(story_id)
        return await _record(context, story_id)


async def restore_story(context: StoriesContext, story_id: int) -> StoryRecord:
    """The delete's undo: the story is back where it stood (a waiting draft waits again, its thread was
    parked). A live one is answered as it is. `StoryNotFound`; `NotRestorable` when its request is gone."""
    async with _lock(story_id):
        record = await _record(context, story_id)
        if record.deleted_at is None:
            return record
        if record.request_id is None:
            raise NotRestorable(f"story {story_id} lost its request, deleted after it: it stays deleted")
        await context.store.restore_story(story_id)
        return await _record(context, story_id)


async def _being_drafted(context: StoriesContext, record: StoryRecord) -> bool:
    """A draft of its request is in flight (`IN_FLIGHT`) and this story's thread has not reached the review
    yet: it is the one being written (an older draft of the request already waits at its interrupt)."""
    if record.status != "draft" or record.request_id is None or not IN_FLIGHT.running(record.request_id):
        return False
    return not (await _graph(context).aget_state(_config(record.thread_id))).interrupts


async def _record(context: StoriesContext, story_id: int) -> StoryRecord:
    """The story's row, a deleted one included (`StoryNotFound`)."""
    record = await context.store.get_story(story_id)
    if record is None:
        raise StoryNotFound(f"story {story_id} does not exist")
    return record


async def list_stories(
    context: StoriesContext, status: Status | None = None, request_id: int | None = None
) -> list[StoryListItem]:
    """The stories, newest first, optionally of one status and/or of one request. Only a draft can wait for
    the PO: its thread is asked whether it does (a draft whose run failed does not)."""
    graph = _graph(context)

    async def waiting(thread_id: str, status: Status) -> bool:
        if status != "draft":
            return False
        return bool((await graph.aget_state(_config(thread_id))).interrupts)

    return [
        StoryListItem(
            story_id=row.id,
            request_id=row.request_id,
            title=row.title,
            status=row.status,
            waiting=await waiting(row.thread_id, row.status),
            points=row.points,
            invest_passed=row.invest_passed,
            push_error=row.push_error,
            batch_run_id=row.batch_run_id,
            drafted_at=row.drafted_at,
            request_title=row.request_title,
            title_by=row.title_by,
            plane_issue_id=row.plane_issue_id,
            split_suggested=row.points is not None and split_suggested(row.points),
        )
        for row in await context.store.list_stories(status, request_id)
    ]


async def thread_input(context: StoriesContext, record: StoryRecord) -> StoryInput | None:
    """What the story's draft read, as its thread keeps it; None when the thread holds none."""
    values = (await _graph(context).aget_state(_config(record.thread_id))).values
    return StoryInput.model_validate(values["input"]) if "input" in values else None


async def plane_preview(
    context: StoriesContext, record: StoryRecord, story_input: StoryInput
) -> PlanePreview:
    """Exactly what Plane would receive if the PO approved the story as it stands (`push_to_plane`'s own
    payload, with the request's plan category now)."""
    category = None  # a deleted story whose request is gone has no plan category
    if context.category is not None and record.request_id is not None:
        category = await context.category(record.request_id)
    estimate = record.estimate if isinstance(record.estimate, Estimate) else None
    item = plane_payload(
        record.id,
        record.story,
        estimate,
        category=category,
        parent=story_input.backlog,
        feedback_links=feedback_links(record.story, context.web_url),
        statements=cited_statements(record.story, story_input),
        points=record.points,
    )
    return preview(item, story_input.backlog)


# ── A batch (`draft_stories`) ───────────────────────────────────────────────────────────────────────

BATCH_GRAPH = "draft_stories"
# The runs that use the model (`console.models.MODEL_GRAPHS`, and another batch): one local job at a time.
MODEL_RUNS = ("analyze", "prioritize", GRAPH_NAME, BATCH_GRAPH, "assistant")

_live: dict[int, BatchReport] = {}  # the batches running in this process: their report so far


class ModelBusy(RuntimeError):
    """Another run that uses the model is open: a batch waits for it (409)."""


async def busy_runs(context: StoriesContext) -> list[str]:
    """The runs that use the model going on now, as « analyze #12 »; [] when a batch may start."""
    return await context.store.open_runs(MODEL_RUNS)


async def run_batch(
    context: StoriesContext,
    request: BatchRequest,
    *,
    trace: TraceHub | None = None,
    on_started: Callable[[int], None] | None = None,
) -> BatchReport:
    """One `draft_stories` run, recorded and traced; `on_started` is told the run id as soon as the row exists
    (the 202 of the API). `ModelBusy` before any row when another run that uses the model is open. A crash is
    recorded on the run (its `error`, with the lines reached) and raised."""
    # The batch graph drafts through this module's `start_story`: it imports this module, not the reverse.
    from app.stories.graphs.batch import GRAPH, BatchState

    if busy := await busy_runs(context):
        raise ModelBusy(f"a run that uses the model is going on ({', '.join(busy)}): draft once it is done")
    llm = await context.router.for_graph(GRAPH_NAME)  # the console's choice for the stories it drafts
    run_id = await context.store.start_run(llm.provider, llm.model_name, graph=BATCH_GRAPH)
    row = await context.store.run_row(run_id)
    if row is None:
        raise RuntimeError(f"run {run_id} has no row")
    started_at = row.started_at
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if trace is not None:
        trace.open(run_id)
        callbacks.append(TraceHandler(run_id, trace))
        opened = {"type": "run", "run_id": run_id, "graph": BATCH_GRAPH, "model": llm.model_name}
        await trace.publish(run_id, opened)

    def so_far(state: BatchState, status: Literal["running", "failed"]) -> BatchReport:
        reached = lines(state.get("skipped", []), state.get("items", []))
        return build_report(run_id, started_at, status, request.n, request.lens, reached)

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    # N passes of `draft_each` at most, besides the selection and the report: LangGraph's default limit (25)
    # would hold N = 20 only just.
    config: RunnableConfig = {"callbacks": callbacks, "recursion_limit": request.n + 10}
    ctx = replace(context, run_id=run_id, batch_run_id=run_id)
    inputs: BatchState = {
        "n": request.n,
        "lens": request.lens,
        "include_set_aside": request.include_set_aside,
        "started_at": started_at.isoformat(),
    }
    asked = {"trigger": request.trigger, "include_set_aside": request.include_set_aside}
    state = inputs
    started = time.perf_counter()
    _live[run_id] = so_far(state, "running")
    if on_started is not None:
        on_started(run_id)
    try:
        async for values in GRAPH.astream(inputs, config, context=ctx, stream_mode="values"):
            state = cast(BatchState, values)
            _live[run_id] = so_far(state, "running")
        report = BatchReport.model_validate(state["report"])
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        failed = run_stats(so_far(state, "failed")) | asked | {"error": error, "steps": steps()}
        await context.store.finish_run(run_id, failed)
        if trace is not None:
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        raise
    finally:
        _live.pop(run_id, None)
    seconds = round(time.perf_counter() - started, 2)
    stats = run_stats(report) | asked | {"seconds": seconds, "steps": steps()}
    await context.store.finish_run(run_id, stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": stats}, last=True)
    return report


async def batch_report(context: StoriesContext, run_id: int | None = None) -> BatchReport | None:
    """A batch's report (the latest when `run_id` is None): the live one while it runs in this process, else
    from its run's stats. None: no such batch."""
    store = context.store
    run = await (store.last_run(BATCH_GRAPH) if run_id is None else store.run_row(run_id))
    if run is None or run.graph != BATCH_GRAPH:
        return None
    return _live.get(run.id) or report_of_run(run)
