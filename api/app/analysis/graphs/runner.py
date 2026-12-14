"""One analysis run, recorded and followed (TC.3, TC.4, TC.9, TT.8): the plumbing v1's `run_analyze` had.

The `run` row (graph `analyze`, the provider and model that read), the step stats (`StepRecorder`), the call
log (`CallLog`), the live trace (`TraceHandler`, `POST /analysis/run` then `GET /runs/{id}/trace`), the work
log (`runtime/work.py`, ADR-126: what each step did to each object), the end-of-run outcome
(`runtime/outcome.py`). A run that crashes is still closed with its error, and its trace
ends: nothing waits on a dead run. The same for the whole pipeline and for one stage run alone.

The report keeps the keys the web reads from an analysis (`pending`, `extracted`, `themes`, `joined`,
`clusters`, `stopped`): the Analyse page and the console's run list work unchanged; `themes` and `joined` are
the themes stage's (ADR-069).
"""

import argparse
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, cast

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from app.analysis.context import RUN_GRAPH, AnalysisContext, live_context
from app.analysis.reading.select import Selection
from app.console.assignments import live_router
from app.core.settings import get_settings
from app.db.session import dispose_engine
from app.prioritization.graphs.runner import start_after_analysis
from app.runtime.call_numbers import CallNumbers
from app.runtime.calls import CallLog
from app.runtime.graph_runs import get_prioritize_runner
from app.runtime.outcome import analysis_outcome, s1_alarms, severities_before
from app.runtime.recorder import StepRecorder
from app.runtime.trace import TraceHandler, TraceHub
from app.runtime.work import work_of

# The reading loop takes five graph steps per chunk; LangGraph's default limit (25) would stop a run after
# five chunks. This one allows ~5 000 items in one run.
RECURSION_LIMIT = 1_000


class AnalysisReport(BaseModel):
    run_id: int
    provider: str
    model: str
    stages: list[str]  # the compiled graph that ran: `analyze` (the pipeline) or one stage alone
    pending: int = 0  # feedback the reading set out to read
    extracted: int = 0  # read and saved
    extract_failed: int = 0
    needs: int = 0
    mixed: int = 0
    dropped_quotes: int = 0
    embedded: int = 0
    kinds: dict[str, int] = {}
    titles_error: str | None = None
    ungrounded: int = 0  # needs the grounding set out to judge (ADR-059)
    grounded: int = 0  # grounded and saved, by the model or by code
    ground_skipped: int = 0  # of which decided by code below the floor
    ground_failed: int = 0  # left ungrounded: an answer invalid twice
    resolutions: dict[str, int] = {}
    unthemed_requests: int = 0  # requests in no theme when the themes stage started (ADR-069)
    themes: list[int] = []  # themes created
    joined: dict[int, int] = {}  # saved theme id → requests that joined it
    unsupported: int = 0  # requests in a group too small to be a theme: unthemed until the next run
    name_failed: int = 0  # groups named invalid twice: not saved, retried next run
    clusters: int = 0  # groups of needs formed (lane Q)
    requests: list[int] = []  # requests created (lane Q)
    attached: int = 0  # open needs that joined a saved request (lane Q)
    partitioned: int = 0  # groups the model partitioned (lane Q)
    recovered: list[int] = []  # requests code completed or wrote after the model's retry failed (lane Q)
    matched: int = 0  # requests matched to a work item (lane Q)
    backlog_error: str | None = None  # the backlog could not be read: requests saved unchecked (lane Q)
    stopped: str | None = None
    # the provider's rate limit or quota when it stopped the run (`limits.limit_view`, rev 3): Analyse says so
    stopped_limit: dict[str, Any] | None = None
    seconds: float


def report_of(
    run_id: int, provider: str, model: str, graph: str, state: dict[str, Any], seconds: float
) -> AnalysisReport:
    return AnalysisReport(
        run_id=run_id,
        provider=provider,
        model=model,
        stages=[graph],
        pending=state.get("unread", 0),
        extracted=state.get("extracted", 0),
        extract_failed=state.get("extract_failed", 0),
        needs=state.get("needs", 0),
        mixed=state.get("mixed", 0),
        dropped_quotes=state.get("dropped_quotes", 0),
        embedded=state.get("embedded", 0),
        kinds=state.get("kinds", {}),
        titles_error=state.get("titles_error"),
        ungrounded=state.get("ungrounded", 0),
        grounded=state.get("grounded", 0),
        ground_skipped=state.get("ground_skipped", 0),
        ground_failed=state.get("ground_failed", 0),
        resolutions=state.get("resolutions", {}),
        clusters=state.get("clusters", 0),
        requests=state.get("requests", []),
        attached=state.get("attached", 0),
        partitioned=state.get("partitioned", 0),
        recovered=state.get("recovered", []),
        matched=state.get("matched", 0),
        backlog_error=state.get("backlog_error"),
        unthemed_requests=state.get("unthemed_requests", 0),
        themes=state.get("themes", []),
        joined=state.get("joined", {}),
        unsupported=state.get("unsupported", 0),
        name_failed=state.get("name_failed", 0),
        stopped=state.get("stopped"),
        stopped_limit=state.get("stopped_limit"),
        seconds=round(seconds, 2),
    )


AnyGraph = CompiledStateGraph[Any, Any, Any, Any]


async def run_analysis(
    context: AnalysisContext,
    graph: AnyGraph,
    *,
    selection: Selection | None = None,
    trace: TraceHub | None = None,
    on_started: Callable[[int], None] | None = None,
) -> AnalysisReport:
    """Run `graph` (the pipeline, or one stage) once, recorded in the `run` table as graph `analyze`.

    `trace`: publish the run live; `on_started`: told the run id as soon as the row exists, before any work
    (the API answers `POST /analysis/run` with it)."""
    llm = await context.router.for_graph(RUN_GRAPH)  # the console's choice, pinned for this run (ADR-062)
    provider, model = llm.provider, llm.model_name
    context = replace(context, router=llm)
    run_id = await context.runs.start_run(provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    numbers = CallNumbers()  # one `seq` per call, in the call log and the live trace alike
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls, numbers=numbers))
    if trace is not None:
        trace.open(run_id)
        callbacks.append(TraceHandler(run_id, trace, numbers=numbers))
        await trace.publish(run_id, {"type": "run", "run_id": run_id, "graph": RUN_GRAPH, "model": model})
    if on_started is not None:
        on_started(run_id)
    before = await severities_before(context.outcome)  # the S1 alarm compares them after the run (LB.5)
    started = time.perf_counter()
    config: RunnableConfig = {"recursion_limit": RECURSION_LIMIT, "callbacks": callbacks}

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        async with work_of(run_id, RUN_GRAPH, context.works, numbers) as (work, handlers):
            callbacks.extend(handlers)  # the call that served each object, numbered as in the call log
            ran = replace(context, run_id=run_id, work=work)
            state = await graph.ainvoke({"selection": selection}, config, context=ran)
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.runs.finish_run(run_id, {"error": error, "steps": steps()})
        if trace is not None:
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        raise
    report = report_of(
        run_id, provider, model, str(graph.name), cast(dict[str, Any], state), time.perf_counter() - started
    )
    stats = report.model_dump(mode="json", exclude={"run_id", "provider", "model"}) | {"steps": steps()}
    if selection is not None:
        stats["selection"] = {"ids": list(selection.ids), "limit": selection.limit, "again": selection.again}
    if context.outcome is not None:
        outcome = await analysis_outcome(
            context.outcome, run_id, stats["steps"], failed=report.extract_failed, seconds=report.seconds
        )
        if outcome is not None:
            stats["outcome"] = outcome
    if alarms := await s1_alarms(context.outcome, before):
        stats["alarms"] = alarms  # told by the run's end event (`db/runs.end_event`)
    await context.runs.finish_run(run_id, stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


def parse_selection(argv: Sequence[str]) -> Selection | None:
    """`--limit N` (a stratified sample), `--ids 806,844` (only these), `--again` (read the ids again)."""
    parser = argparse.ArgumentParser(description="Run the analysis on the active model.")
    parser.add_argument(
        "--limit", type=int, help="at most N unread feedback, stratified by channel (fixed seed)"
    )
    parser.add_argument("--ids", default="", help="comma-separated feedback ids")
    parser.add_argument(
        "--again", action="store_true", help="read (or ground) the given ids again, even if already done"
    )
    args = parser.parse_args(list(argv))
    ids = tuple(int(i) for i in args.ids.split(",") if i.strip())
    if not ids and args.limit is None:
        return None
    return Selection(ids=ids, limit=args.limit, again=args.again)


async def main(graph: AnyGraph, argv: Sequence[str]) -> int:
    """`python -m app.analysis.graphs.<pipeline|read_feedback|ground_needs|plan_requests|group_themes>
    [--limit N] [--ids …] [--again]`."""
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    selection = parse_selection(argv)
    try:
        context = live_context(get_settings(), live_router(), lambda line: print(line, flush=True))
        report = await run_analysis(context, graph, selection=selection)
        # As after the console's run: changed requests start the prioritization, awaited here (a background
        # task would die with this process).
        chained = await start_after_analysis(report.run_id, report.model_dump(mode="json"))
        if chained is not None:
            print(f"requests changed: prioritization run {chained}", flush=True)
            task = get_prioritize_runner().task
            if task is not None:
                await task
    finally:
        await dispose_engine()
    print(report.model_dump_json(indent=2))
    return 1 if report.stopped else 0
