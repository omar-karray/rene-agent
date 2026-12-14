"""The `bug_sheet` graph (plan LB.2, LB.3, ADR-123): one bug request → a sheet → the PO's review → Plane, on
the story graph's pattern (`stories/graphs/story.py`). Wiring only.

  START ─ load_bug ─ draft ─ review ⏸ ─┬─ approve ─ send_to_plane ─ END
                       ▲               │
                       └───────────────┤ regenerate
                       review ⏸ ─ edit ─ apply_edit ─ review ⏸
                       review ⏸ ─ set_aside ─ review ⏸          (ADR-127)
                       review ⏸ ─ take_back ─ review ⏸

- `load_bug`: the draft's input (`basis.bug_input`): `NotABug` for a feature, `NoNeedToShow` with no need.
- `draft`: one model call, checked by code (`drafting/`); the row is created, or rewritten on a regenerate.
- `review`: `interrupt()` and nothing else (hard rule 4): LangGraph re-runs an interrupted node from its
  start.
- `apply_edit`: the PO's words saved while the sheet waits or stays set aside (`model.with_edit`: the facts
  stay code's, a quote stays the customer's); back to `review`, the status as it was, nothing sent.
- `approve`: the PO's words when they sent them with the approval, status `approved`.
- `send_to_plane`: the payload by code (`delivery.bug_payload`) with the priority from the severity that
  counts **now** (the PO may have overridden it after the draft); idempotent. **A failed send** records
  `push_error` and raises, leaving the thread pending at this node; `runner.retry_send` resumes it there.
  Only a thread that passed `approve` reaches it: the PO's click is the only way to Plane.
- `set_aside` (ADR-127, « Laisser de côté », was `reject`): status `set_aside`, `story.set_aside` told with
  the sheet's kind, and back to `review`: the sheet is kept and stays editable (`edit`); `take_back`
  (« Reprendre ») puts it back to `draft`, waiting for the PO, with `story.taken_back`. The stories' rule, one
  way of working: which action a sheet takes in which status is the runner's (`runner.ACTIONS`), and a
  thread that ended at the old `reject` node is reopened at `review` by the runner (`runner.reopen`).
"""

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from app.bugs.basis import BugInput, NotABug, bug_input
from app.bugs.context import BugsContext
from app.bugs.delivery import bug_payload
from app.bugs.facts import PRIORITY_OF
from app.bugs.model import BugSheet, with_edit
from app.bugs.store import GRAPH_NAME
from app.bugs.views import SheetDecision
from app.connectors.plane import PlaneError, Priority
from app.domain.vocabulary import Severity
from app.stories.delivery.plane import push
from app.stories.store import Status


class SheetState(TypedDict, total=False):
    request_id: int
    thread_id: str
    input: dict[str, Any]  # BugInput, as JSON
    sheet_id: int
    sheet: dict[str, Any]  # BugSheet, as JSON
    decision: dict[str, Any]  # SheetDecision, as JSON
    status: Status
    plane_issue_id: str
    plane_ref: str
    priority: Priority
    push_error: str | None


Context = Runtime[BugsContext]


def failure_reason(e: Exception) -> str:
    return f"{type(e).__name__}: {e}"[:300]


async def load_bug(state: SheetState, runtime: Context) -> SheetState:
    ctx = runtime.context
    request = await ctx.basis.request_for_draft(state["request_id"])
    facts = await ctx.facts.facts(state["request_id"])
    if facts is None:
        raise NotABug(f"request {state['request_id']} is a feature: it gets a story, not a bug sheet")
    return {"input": bug_input(request, facts).model_dump(mode="json")}


async def draft(state: SheetState, runtime: Context) -> SheetState:
    ctx = runtime.context
    bug = BugInput.model_validate(state["input"])
    drafted = await ctx.drafter.draft(ctx.router, bug)
    sheet = drafted.sheet.model_dump(mode="json")
    if "sheet_id" in state:  # regenerate: the same sheet, a new text
        sheet_id = state["sheet_id"]
        await ctx.store.update_sheet(sheet_id, sheet=sheet, drafted_run_id=ctx.run_id, status="draft")
    else:
        sheet_id = await ctx.store.create_sheet(
            state["request_id"], state["thread_id"], sheet, drafted_run_id=ctx.run_id
        )
    return {"sheet_id": sheet_id, "sheet": sheet, "status": "draft"}


async def review(state: SheetState) -> SheetState:
    """Waits for the PO. Nothing before `interrupt()`: the node runs again from its start on resume."""
    answer = interrupt({"sheet_id": state["sheet_id"], "sheet": state["sheet"]})
    return {"decision": SheetDecision.model_validate(answer).model_dump(mode="json")}


AFTER_REVIEW = {
    "approve": "approve",
    "set_aside": "set_aside",
    "take_back": "take_back",
    "regenerate": "draft",
    "edit": "apply_edit",
}


def after_review(state: SheetState) -> str:
    return AFTER_REVIEW[state["decision"]["action"]]


def with_pos_words(state: SheetState, modules: frozenset[str]) -> BugSheet:
    """The sheet with the PO's words when the decision carries them (checked by the API before resuming)."""
    sheet = BugSheet.model_validate(state["sheet"])
    decision = SheetDecision.model_validate(state["decision"])
    return sheet if decision.sheet is None else with_edit(sheet, decision.sheet, sorted(modules))


async def apply_edit(state: SheetState, runtime: Context) -> SheetState:
    ctx = runtime.context
    sheet = with_pos_words(state, ctx.drafter.module_ids).model_dump(mode="json")
    await ctx.store.edit_sheet(state["sheet_id"], sheet)
    return {"sheet": sheet}


async def approve(state: SheetState, runtime: Context) -> SheetState:
    ctx = runtime.context
    sheet = with_pos_words(state, ctx.drafter.module_ids).model_dump(mode="json")
    await ctx.store.update_sheet(state["sheet_id"], sheet=sheet, status="approved")
    return {"sheet": sheet, "status": "approved"}


async def severity_now(state: SheetState, runtime: Context) -> Severity:
    """The severity that counts at the send: the PO's override, else code's triage now; the sheet's own when
    the request no longer reads as a bug."""
    facts = await runtime.context.facts.facts(state["request_id"])
    return facts.effective if facts is not None else BugSheet.model_validate(state["sheet"]).severity


async def send_to_plane(state: SheetState, runtime: Context) -> SheetState:
    """The payload by code, sent once. A `PlaneError` is saved as `push_error` and raised again: the thread
    stays pending here and `runner.retry_send` runs this node again on the same thread."""
    ctx = runtime.context
    sheet_id = state["sheet_id"]
    severity = await severity_now(state, runtime)
    priority = PRIORITY_OF[severity]
    item = bug_payload(sheet_id, BugSheet.model_validate(state["sheet"]), severity, priority, ctx.web_url)
    try:
        async with ctx.plane() as plane:
            created = await push(plane, ctx.project, sheet_id, item)
    except PlaneError as e:
        await ctx.store.update_sheet(sheet_id, push_error=failure_reason(e))
        raise
    ref = f"{ctx.project}-{created.sequence_id}"
    await ctx.store.update_sheet(
        sheet_id,
        status="pushed",
        plane_issue_id=created.id,
        plane_ref=ref,
        priority=priority,
        clear_push_error=True,
    )
    return {
        "status": "pushed",
        "plane_issue_id": created.id,
        "plane_ref": ref,
        "priority": priority,
        "push_error": None,
    }


async def set_aside(state: SheetState, runtime: Context) -> SheetState:
    """« Laisser de côté »: kept, editable, back at the review (the runner lets it `edit`, `take_back`)."""
    await runtime.context.store.update_sheet(state["sheet_id"], status="set_aside")
    return {"status": "set_aside"}


async def take_back(state: SheetState, runtime: Context) -> SheetState:
    """« Reprendre »: the set-aside sheet waits for the PO's decision again."""
    await runtime.context.store.take_back(state["sheet_id"])
    return {"status": "draft"}


def build_graph() -> StateGraph[SheetState, BugsContext, SheetState, SheetState]:
    graph = StateGraph(SheetState, context_schema=BugsContext)
    graph.add_node("load_bug", load_bug)
    graph.add_node("draft", draft)
    graph.add_node("review", review)
    graph.add_node("apply_edit", apply_edit)
    graph.add_node("approve", approve)
    graph.add_node("send_to_plane", send_to_plane)
    graph.add_node("set_aside", set_aside)
    graph.add_node("take_back", take_back)
    graph.add_edge(START, "load_bug")
    graph.add_edge("load_bug", "draft")
    graph.add_edge("draft", "review")
    graph.add_conditional_edges(
        "review", after_review, ["approve", "set_aside", "take_back", "draft", "apply_edit"]
    )
    graph.add_edge("apply_edit", "review")
    graph.add_edge("set_aside", "review")
    graph.add_edge("take_back", "review")
    graph.add_edge("approve", "send_to_plane")
    graph.add_edge("send_to_plane", END)
    return graph


GRAPH = build_graph().compile(name=GRAPH_NAME)  # drawn by the console; runs compile with the checkpointer
