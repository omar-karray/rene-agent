"""The `draft_stories` graph (S3; review §4, D8): the top N of the plan, each drafted through the `story`
graph. Wiring only.

  START ─ select_requests ─┬─ draft_each ─┬─ report ─ END
                           │      ▲        │
                           │      └────────┘ (one request a pass, until all are drafted or the model is lost)
                           └─ report (nothing to draft)

- `select_requests` (code): `batch.select.select_batch` on the current plan, under the lens asked: the plan's
  features inside the horizon, each read once for its kind, shown title and backlog match; the request's
  stories (`kept_stories`), the stories the PO set aside and the drafts in flight say which to skip.
- `draft_each` (code): `runner.start_story` for the next selected request, **its own thread and its own
  interrupt** (rule 4 per story: the batch approves nothing, it fills the review queue). One request per pass,
  so the live trace counts them (`select_requests` → `selected`, each `draft_each` → `items`: « 2/5 »). A
  request whose draft the page or René started meanwhile is joined, not drafted twice (`inflight.py`): its
  line says `in_flight` (still running when reached) or `has_story` (waiting by then), with that story. One
  story failing (model answer, embedding, a request gone) is recorded on its line and the loop goes on; a
  model that cannot be reached stops it (`stopped`): the next requests would only wait for the same timeout,
  and a re-run drafts them.
- `report` (code): the `BatchReport`, kept in the run's stats.

A run of its own (graph `draft_stories`, its model the console's choice for `stories`, ADR-062), in the
background with its trace, refused while another run that uses the model is open (`runner.run_batch`). Its
stories (`story.batch_run_id`), their runs and threads join the demo bake with the rest of the database
(rule 13). No checkpointer of its own: a crashed batch is not resumed but run again, and the selection skips
what the first run drafted.
"""

from datetime import datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.core.llm import LLMUnavailable, limit_of
from app.stories.batch.report import Status, build_report, item, lines
from app.stories.batch.select import BatchCandidate, kept_stories, select_batch
from app.stories.context import StoriesContext
from app.stories.graphs.runner import BATCH_GRAPH, list_stories, start_story
from app.stories.graphs.story import failure_reason
from app.stories.inflight import IN_FLIGHT
from app.stories.store import RequestNotFound
from app.stories.views import BatchItem, SkipReason

RUN_GRAPH = BATCH_GRAPH  # the `run` row's graph, named by the runner that opens it


class BatchState(TypedDict, total=False):
    n: int
    lens: str | None
    include_set_aside: bool
    started_at: str  # the run row's start (ISO 8601), for the report
    candidates: list[
        dict[str, Any]
    ]  # select_requests: the horizon's `BatchCandidate`s, as JSON, in plan order
    selected: list[int]  # select_requests
    skipped: list[dict[str, Any]]  # select_requests: the skips' `BatchItem`s, as JSON
    items: list[
        dict[str, Any]
    ]  # draft_each: the selected requests' `BatchItem`s, as JSON, in the order drafted
    stopped: bool  # draft_each: the model could not be reached
    stopped_limit: dict[str, Any] | None  # draft_each: the provider's limit when that is why (rev 3)
    report: dict[str, Any]  # report: `BatchReport`, as JSON


Context = Runtime[StoriesContext]


def candidates_of(state: BatchState) -> dict[int, BatchCandidate]:
    return {c["request_id"]: BatchCandidate.model_validate(c) for c in state.get("candidates", [])}


def lines_of(state: BatchState) -> list[BatchItem]:
    """The report's lines so far: the skips met by the selection, then what each pass did."""
    return lines(state.get("skipped", []), state.get("items", []))


async def select_requests(state: BatchState, runtime: Context) -> BatchState:
    ctx = runtime.context
    if ctx.plan is None:
        raise RuntimeError("no plan reader in the stories context: a batch cannot select")
    plan = await ctx.plan(state.get("lens"))
    kept = kept_stories(await list_stories(ctx))
    set_aside = await ctx.store.set_aside_request_ids()
    candidates: list[BatchCandidate] = []
    for feature in plan.features:
        if feature.moscow.category == "wont":  # « Pas cet horizon »
            continue
        try:
            request = await ctx.basis.request_for_draft(feature.request_id)
        except RequestNotFound:  # gone since the plan was read: nothing to draft, nothing to tell
            continue
        candidates.append(
            BatchCandidate(
                request_id=feature.request_id,
                kind=request.kind,
                title=request.title,
                position=feature.position,
                category=feature.moscow.category,
                story_id=kept.get(feature.request_id),
                backlog_ref=None if request.backlog is None else request.backlog.ref,
                set_aside=feature.request_id in set_aside,
                in_flight=IN_FLIGHT.running(feature.request_id),
            )
        )
    selected, skips = select_batch(
        candidates, state["n"], include_set_aside=state.get("include_set_aside", False)
    )
    by_id = {c.request_id: c for c in candidates}
    return {
        "candidates": [c.model_dump(mode="json") for c in candidates],
        "selected": list(selected),
        "skipped": [
            item(by_id[s.request_id], "skipped", skip_reason=s.reason).model_dump(mode="json") for s in skips
        ],
        "items": [],
    }


def after_select(state: BatchState) -> str:
    return "draft_each" if state.get("selected") else "report"


async def draft_each(state: BatchState, runtime: Context) -> BatchState:
    """The next selected request, through the story graph (see the module doc)."""
    ctx = runtime.context
    items = list(state.get("items", []))
    candidate = candidates_of(state)[state["selected"][len(items)]]
    request_id = candidate.request_id
    joined = IN_FLIGHT.running(request_id)  # a page or René draft started after the selection
    stopped = False
    limit: dict[str, Any] | None = None
    try:
        outcome = await start_story(ctx, request_id)
    except LLMUnavailable as e:
        line = item(candidate, "failed", error=failure_reason(e))
        stopped, limit = True, limit_of(e)
    except Exception as e:  # one story's failure is its line's, never the batch's (review §4)
        line = item(candidate, "failed", error=failure_reason(e))
    else:
        record = await ctx.store.get_story(outcome.story_id)
        if record is not None and record.batch_run_id is not None and record.batch_run_id == ctx.batch_run_id:
            line = item(candidate, "drafted", story_id=outcome.story_id)
        else:  # another caller's draft, joined or found waiting: never a second one
            reason: SkipReason = "in_flight" if joined else "has_story"
            line = item(candidate, "skipped", skip_reason=reason, story_id=outcome.story_id)
    return {"items": [*items, line.model_dump(mode="json")], "stopped": stopped, "stopped_limit": limit}


def after_draft(state: BatchState) -> str:
    done = len(state.get("items", [])) >= len(state.get("selected", []))
    return "report" if done or state.get("stopped") else "draft_each"


async def report(state: BatchState, runtime: Context) -> BatchState:
    status: Status = "stopped" if state.get("stopped") else "done"
    built = build_report(
        runtime.context.run_id,
        datetime.fromisoformat(state["started_at"]),
        status,
        state["n"],
        state.get("lens"),
        lines_of(state),
        stopped_limit=state.get("stopped_limit"),
    )
    return {"report": built.model_dump(mode="json")}


def build_graph() -> StateGraph[BatchState, StoriesContext, BatchState, BatchState]:
    graph = StateGraph(BatchState, context_schema=StoriesContext)
    graph.add_node("select_requests", select_requests)
    graph.add_node("draft_each", draft_each)
    graph.add_node("report", report)
    graph.add_edge(START, "select_requests")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("select_requests", after_select, ["draft_each", "report"])
    graph.add_conditional_edges("draft_each", after_draft, ["draft_each", "report"])
    graph.add_edge("report", END)
    return graph


GRAPH = build_graph().compile(name=RUN_GRAPH)
