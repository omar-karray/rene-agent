"""Running the bug sheet graph (plan LB.2, LB.3): the public API of the package, which the routes and René's
tool call.

Each invocation (a draft, a decision, a retried send) is a `run` of graph `bug_sheet`, on the console's model
for `stories` (ADR-062), with the API's shared checkpointer. A request holds one live sheet at a time: a draft
asked while one waits gets that one back (`start_sheet`), and one asked while one is being written waits for
it (a lock per request). A sheet already in Plane is not drafted again (`AlreadySent`): the team holds it.

A send that fails at Plane is not an error of the invocation: the sheet stays `approved` with its
`push_error`, the outcome says so, and `retry_send` runs the same thread again from `send_to_plane`, the node
it stopped at; only a thread past `approve` waits there, so the PO's decision stays the only way to Plane
(hard rule 4). One decision or retry at a time per sheet, per process.

« Laisser de côté » (ADR-127, the stories' rule): a set-aside sheet's thread stays at the review, so the PO
can still edit it (`edit`) or take it back (`take_back`, « Reprendre »); `ACTIONS` says which decision each
status takes, and `resume_sheet` refuses the others (`NotWaiting`). A set-aside sheet leaves its bug free for
a new draft; it is taken back only while no other live sheet holds the bug (`AnotherSheetHolds`): one sheet
per bug, never two items in Plane. A thread that ended at the old `reject` node (a sheet rejected before
0038, set aside since) is reopened at the review first (`reopen`), without a run.

A soft delete (`delete_sheet`) marks a draft or a set-aside sheet, never one approved or sent
(`NotDeletable`); its thread stays parked and `resume_sheet` refuses it. `restore_sheet` is its undo.
"""

import asyncio
import time
from collections.abc import Sequence
from dataclasses import replace
from typing import Any, cast
from uuid import uuid4

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.bugs.context import BugsContext
from app.bugs.delivery import bug_payload
from app.bugs.drafting.draft import PROMPT
from app.bugs.facts import PRIORITY_OF, BugFacts
from app.bugs.graph import SheetState, build_graph, failure_reason
from app.bugs.model import BugSheet, with_edit
from app.bugs.store import GRAPH_NAME, MODEL_GRAPH, SheetRecord
from app.bugs.views import SendPreview, SheetDecision, SheetListItem, SheetOutcome
from app.connectors.plane import PlaneError
from app.runtime.calls import CallLog
from app.runtime.recorder import StepRecorder
from app.screens.provenance import GeneratedBy, generated_by
from app.stories.store import Status

SEND_NODE = "send_to_plane"


class SheetNotFound(LookupError):
    pass


class NotWaiting(RuntimeError):
    """The sheet does not take this decision now: not paused at the PO's review (decided already, deleted, or
    its thread is gone), or set aside and the decision is not one a set-aside sheet takes (`ACTIONS`)."""


class AnotherSheetHolds(RuntimeError):
    """« Reprendre » refused: another live sheet holds the bug (waiting, approved or sent)."""


class NotRetryable(RuntimeError):
    """The sheet has no failed send to retry."""


class NotDeletable(RuntimeError):
    """The sheet was approved or sent to Plane: it stays."""


class NotRestorable(RuntimeError):
    """The deleted sheet's request was deleted after it: it stays deleted."""


class AlreadySent(RuntimeError):
    """The bug's sheet is in Plane already: the team holds it there."""

    def __init__(self, message: str, sheet_id: int, plane_issue_id: str) -> None:
        super().__init__(message)
        self.sheet_id = sheet_id
        self.plane_issue_id = plane_issue_id


# Which decision each status takes at the review (ADR-127, as a story's): a set-aside sheet is kept and
# editable, and taken back before it is approved, regenerated or set aside again. Approved or sent: none.
ACTIONS: dict[Status, frozenset[str]] = {
    "draft": frozenset({"approve", "set_aside", "regenerate", "edit"}),
    "set_aside": frozenset({"take_back", "edit"}),
}

_sheet_locks: dict[int, asyncio.Lock] = {}  # one decision or retry at a time per sheet, in this process
_request_locks: dict[int, asyncio.Lock] = {}  # one draft at a time per bug request, in this process


def _lock(locks: dict[int, asyncio.Lock], key: int) -> asyncio.Lock:
    return locks.setdefault(key, asyncio.Lock())


def _graph(context: BugsContext) -> CompiledStateGraph[Any, Any, Any, Any]:
    return build_graph().compile(checkpointer=context.checkpointer, name=GRAPH_NAME)


def _config(thread_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id}}


def sheet_of(record: SheetRecord) -> BugSheet:
    return BugSheet.model_validate(record.sheet)


def check_decision(context: BugsContext, decision: SheetDecision, record: SheetRecord) -> None:
    """What the API refuses before resuming (422): an edit that rewrites a customer's words or names a module
    the product does not have (`EditRefused`)."""
    if decision.sheet is not None:
        with_edit(sheet_of(record), decision.sheet, sorted(context.drafter.module_ids))


async def provenance(context: BugsContext, record: SheetRecord) -> GeneratedBy | None:
    """The run that drafted the current text and the prompt behind it (the « IA » chip)."""
    if record.drafted_run_id is None:
        return None
    return generated_by(await context.store.run_row(record.drafted_run_id), [PROMPT.ref])


def _outcome(run_id: int, state: SheetState, waiting: bool, push_error: str | None) -> SheetOutcome:
    return SheetOutcome(
        run_id=run_id,
        sheet_id=state["sheet_id"],
        request_id=state["request_id"],
        status=state["status"],
        waiting=waiting,
        sheet=BugSheet.model_validate(state["sheet"]),
        plane_issue_id=state.get("plane_issue_id"),
        plane_ref=state.get("plane_ref"),
        priority=state.get("priority"),
        push_error=push_error,
    )


async def _invoke(
    context: BugsContext, graph_input: Any, thread_id: str, watchers: Sequence[BaseCallbackHandler] = ()
) -> SheetOutcome:
    llm = await context.router.for_graph(MODEL_GRAPH)  # the console's model for what René drafts
    run_id = await context.store.start_run(llm.provider, llm.model_name)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder, *watchers]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    config: RunnableConfig = {**_config(thread_id), "callbacks": callbacks}
    ctx = replace(context, router=llm, run_id=run_id)
    started = time.perf_counter()
    graph = _graph(ctx)
    push_error: str | None = None
    try:
        state = cast(SheetState, await graph.ainvoke(graph_input, config, context=ctx))
    except PlaneError as e:  # the send failed after `approve`: the thread waits at `send_to_plane`
        push_error = failure_reason(e)
        state = cast(SheetState, (await graph.aget_state(config)).values)
    except Exception as e:
        steps = [step.model_dump() for step in recorder.steps()]
        await context.store.finish_run(run_id, {"error": f"{type(e).__name__}: {e}"[:500], "steps": steps})
        raise
    snapshot = await graph.aget_state(config)
    waiting = bool(snapshot.interrupts) and state.get("status") == "draft"  # set aside: kept, not waiting
    outcome = _outcome(run_id, state, waiting, push_error)
    stats: dict[str, Any] = {
        "sheet_id": outcome.sheet_id,
        "status": outcome.status,
        "waiting": outcome.waiting,
        "action": None if outcome.waiting else state.get("decision", {}).get("action"),
        "plane_ref": outcome.plane_ref,
        "seconds": round(time.perf_counter() - started, 2),
        "steps": [step.model_dump() for step in recorder.steps()],
    }
    if push_error is not None:
        stats |= {"error": push_error, "push_error": push_error}
    await context.store.finish_run(run_id, stats)
    return outcome


async def _record(context: BugsContext, sheet_id: int) -> SheetRecord:
    record = await context.store.get_sheet(sheet_id)
    if record is None:
        raise SheetNotFound(f"bug sheet {sheet_id} does not exist")
    return record


async def waiting_sheet(context: BugsContext, sheet_id: int) -> tuple[SheetRecord, bool]:
    """The sheet and whether it waits for the PO's decision: a draft whose thread is paused at the review, not
    deleted (a set-aside one's waits for « Reprendre », not for a decision)."""
    record = await _record(context, sheet_id)
    if record.deleted_at is not None or record.status != "draft":
        return record, False
    return record, await _paused(context, record)


async def _paused(context: BugsContext, record: SheetRecord) -> bool:
    """Its thread is paused at the review (`interrupt()`)."""
    return bool((await _graph(context).aget_state(_config(record.thread_id))).interrupts)


async def reopen(context: BugsContext, record: SheetRecord) -> bool:
    """A set-aside sheet whose thread ended at the `reject` node of before 0038: its state is written as if
    `set_aside` had just run, and the thread runs to the review, where it pauses. No model call and no run:
    `review` only calls `interrupt()`. False when the thread holds no sheet (it never reached a draft)."""
    graph = _graph(context)
    config = _config(record.thread_id)
    if "sheet_id" not in (await graph.aget_state(config)).values:
        return False
    await graph.aupdate_state(config, {"status": "set_aside"}, as_node="set_aside")
    await graph.ainvoke(None, config, context=context)
    return await _paused(context, record)


async def list_sheets(context: BugsContext, request_id: int | None = None) -> list[SheetListItem]:
    """The live sheets, newest first (one request's, or all); only a draft can wait for the PO: its thread is
    asked whether it does (a draft whose run failed does not)."""
    graph = _graph(context)

    async def waiting(thread_id: str, status: str) -> bool:
        return status == "draft" and bool((await graph.aget_state(_config(thread_id))).interrupts)

    return [
        SheetListItem(
            sheet_id=row.id,
            request_id=row.request_id,
            title=row.title,
            status=row.status,
            waiting=await waiting(row.thread_id, row.status),
            push_error=row.push_error,
            drafted_at=row.drafted_at,
            request_title=row.request_title,
            severity=row.severity,
            severity_po=row.severity_po,
            accounts=row.accounts,
            plane_issue_id=row.plane_issue_id,
        )
        for row in await context.store.sheets_of(request_id)
    ]


def outcome_of(record: SheetRecord, waiting: bool) -> SheetOutcome:
    """A sheet as its row stands, for a caller that ran nothing (a waiting draft handed back)."""
    assert record.request_id is not None  # a live sheet always has its request (`live_has_request`)
    return SheetOutcome(
        run_id=record.drafted_run_id or 0,
        sheet_id=record.id,
        request_id=record.request_id,
        status=record.status,
        waiting=waiting,
        sheet=sheet_of(record),
        plane_issue_id=record.plane_issue_id,
        push_error=record.push_error,
    )


async def current_sheet(context: BugsContext, request_id: int) -> SheetOutcome | None:
    """The request's live sheet that holds it: one waiting for the PO, approved, or sent; None otherwise (no
    sheet, or only ones the PO set aside: kept, they leave the bug free for a new draft)."""
    for row in await context.store.sheets_of(request_id):  # newest first
        if row.status == "set_aside":
            continue
        record, waiting = await waiting_sheet(context, row.id)
        if row.status != "draft" or waiting:
            return outcome_of(record, waiting)
    return None


async def start_sheet(
    context: BugsContext, request_id: int, *, watchers: Sequence[BaseCallbackHandler] = ()
) -> SheetOutcome:
    """The bug's sheet: the one waiting for the PO, or a new draft that pauses at the review. `AlreadySent`
    once it is in Plane; `RequestNotFound`, `NotABug`, `NoNeedToShow`, `LLMUnavailable`, `LLMOutputError`."""
    async with _lock(_request_locks, request_id):
        if (held := await current_sheet(context, request_id)) is not None:
            if held.status == "pushed" and held.plane_issue_id is not None:
                raise AlreadySent(
                    f"request {request_id}'s sheet is in Plane", held.sheet_id, held.plane_issue_id
                )
            if held.waiting or held.status == "approved":
                return held
        thread_id = f"bug-{uuid4().hex}"
        graph_input: SheetState = {"request_id": request_id, "thread_id": thread_id}
        return await _invoke(context, graph_input, thread_id, watchers)


async def resume_sheet(context: BugsContext, sheet_id: int, decision: SheetDecision) -> SheetOutcome:
    """Continue the paused thread with the PO's decision, when its status takes it (`ACTIONS`, `NotWaiting`
    otherwise; a deleted sheet takes none). A set-aside sheet whose thread ended before 0038 is reopened at
    the review first; « Reprendre » is refused while another sheet holds the bug (`AnotherSheetHolds`). An
    approval whose send fails answers the sheet `approved` with its `push_error`. `EditRefused` (422)."""
    async with _lock(_sheet_locks, sheet_id):
        record = await _record(context, sheet_id)
        if record.deleted_at is not None:
            raise NotWaiting(f"bug sheet {sheet_id} is deleted: restore it before deciding")
        if decision.action not in ACTIONS.get(record.status, frozenset()):
            raise NotWaiting(f"bug sheet {sheet_id} is {record.status}: it does not take `{decision.action}`")
        check_decision(context, decision, record)
        paused = await _paused(context, record)
        if not paused and record.status == "set_aside":
            paused = await reopen(context, record)
        if not paused:
            raise NotWaiting(f"bug sheet {sheet_id} is {record.status}, not waiting for a review")
        resume: Command[Any] = Command(resume=decision.model_dump(mode="json"))
        if decision.action != "take_back":
            return await _invoke(context, resume, record.thread_id)
        assert record.request_id is not None  # a live sheet always has its request (`live_has_request`)
        async with _lock(_request_locks, record.request_id):  # no draft starts meanwhile (`start_sheet`)
            if (held := await current_sheet(context, record.request_id)) is not None:
                raise AnotherSheetHolds(
                    f"bug sheet {sheet_id} is not taken back: sheet {held.sheet_id} holds the bug "
                    f"({held.status})"
                )
            return await _invoke(context, resume, record.thread_id)


async def retry_send(context: BugsContext, sheet_id: int) -> SheetOutcome:
    """The same thread re-invoked from its failed `send_to_plane`; only an approved sheet with a
    `push_error` (`NotRetryable`). One work item, never two."""
    async with _lock(_sheet_locks, sheet_id):
        record = await _record(context, sheet_id)
        snapshot = await _graph(context).aget_state(_config(record.thread_id))
        pending = tuple(snapshot.next) == (SEND_NODE,)  # only a thread past `approve` waits there
        if record.status != "approved" or record.push_error is None or not pending:
            raise NotRetryable(f"bug sheet {sheet_id} is {record.status}, with no failed send to retry")
        return await _invoke(context, None, record.thread_id)


async def delete_sheet(context: BugsContext, sheet_id: int) -> SheetRecord:
    """Soft-deletes a draft or a set-aside sheet; a deleted one is answered as it is. `NotDeletable` once
    approved or sent."""
    async with _lock(_sheet_locks, sheet_id):
        record = await _record(context, sheet_id)
        if record.deleted_at is not None:
            return record
        if record.status in ("approved", "pushed"):
            raise NotDeletable(f"bug sheet {sheet_id} is {record.status}: it cannot be deleted")
        await context.store.delete_sheet(sheet_id)
        return await _record(context, sheet_id)


async def restore_sheet(context: BugsContext, sheet_id: int) -> SheetRecord:
    """The delete's undo; a live one is answered as it is. `NotRestorable` once its request is gone."""
    async with _lock(_sheet_locks, sheet_id):
        record = await _record(context, sheet_id)
        if record.deleted_at is None:
            return record
        if record.request_id is None:
            raise NotRestorable(f"bug sheet {sheet_id} lost its request: it stays deleted")
        await context.store.restore_sheet(sheet_id)
        return await _record(context, sheet_id)


def send_preview(context: BugsContext, record: SheetRecord, facts: BugFacts | None) -> SendPreview:
    """Exactly what `send_to_plane` would send if the PO approved the sheet now."""
    sheet = sheet_of(record)
    severity = facts.effective if facts is not None else sheet.severity
    item = bug_payload(record.id, sheet, severity, PRIORITY_OF[severity], context.web_url)
    return SendPreview(
        name=item.name,
        description_html=item.description_html,
        labels=list(item.labels),
        priority=item.priority,
        external_id=item.external_id or "",
    )
