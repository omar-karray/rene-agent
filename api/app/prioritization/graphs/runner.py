"""Starting, recording and following a prioritization run (V2; owner decision 6, review D5).

- `run_prioritization`: one run of the v2 graph, recorded in the `run` table as graph `prioritize` with its
  steps, calls and `RunSummary` (the console's button; « Tout réévaluer » sets `rejudge_all`). The model is
  the console's choice for the graph (ADR-062), pinned for the run. A run that crashes is still closed, with
  its error in `stats`, and its trace ends. Its stats also keep its whole plan's positions (`POSITIONS`, the
  movement column of the next plans: a reused judgment writes no row, so rows cannot tell) and, when the
  context has an outcome source, the end-of-run outcome the console compares (TC.9). The activity digest
  reads the summary's keys (`domain/activity.ranking_results`).
- `start_after_analysis`: the chained start. When an `analyze` run ends having created or changed requests,
  code starts a prioritization run (`trigger = analysis`) in the background, its own run row and its own
  model. Refused while another prioritization or a reset runs (as the console refuses one): the caller tells
  the two `None`s apart with `requests_changed`; the chained run keeps the analysis run's id
  (`stats.after_run`). Called when an analysis ends: `POST /analysis/run` (the console, Insights) and
  `make analysis`, which awaits it.
- `explain_on_demand`: « Expliquer » (D8) for a feature outside the horizon, one call recorded as a run of
  its own (its call in the call log), the rationale written on the request's latest judgment.
"""

import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, Literal, cast, get_args

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig, RunnableLambda

from app.console.assignments import live_router
from app.core.model_io import Answers, CallReport
from app.core.settings import get_settings
from app.domain.vocabulary import Severity
from app.prioritization import ranking
from app.prioritization.context import POSITIONS, RUN_GRAPH, PrioritizationContext, live_context
from app.prioritization.evidence.select import open_need_ids, select_needs
from app.prioritization.graphs.prioritize import GRAPH, PrioritizeState
from app.prioritization.judging import explain
from app.prioritization.judging.record import with_rationale
from app.prioritization.judging.schema import RationaleAnswer
from app.prioritization.judging.store import Judgment
from app.prioritization.rules import plan as planning
from app.prioritization.rules.plan import Plan
from app.prioritization.rules.scoring import MoSCoW
from app.prioritization.views import RunSummary
from app.runtime.call_numbers import CallNumbers
from app.runtime.calls import CallLog
from app.runtime.graph_runs import get_prioritize_runner, get_reset_runner, get_trace_hub
from app.runtime.outcome import prioritize_outcome
from app.runtime.recorder import StepRecorder
from app.runtime.trace import TraceHandler, TraceHub
from app.runtime.work import work_of

Trigger = Literal["console", "analysis"]
TOP = 3  # the run line's first features
# What an analysis run's stats say it changed in the requests (`analysis/graphs/runner.AnalysisReport`): new
# requests, needs that joined saved ones, groups the model partitioned, requests code completed or wrote.
CHANGES = ("requests", "attached", "partitioned", "recovered")


def summary_of(run_id: int, trigger: Trigger, state: PrioritizeState) -> RunSummary:
    """What a run did, counted by code (review §5.4): judged, reused, failed, the plan's split, the top."""
    plan = state.get("plan")
    assessed = state.get("assessments", {})
    failed = {rid for errors in state.get("failed", {}).values() for rid in errors}
    features = plan.features if plan else ()
    categories = Counter(f.moscow.category for f in features)
    severities = Counter(b.severity for b in (plan.bugs if plan else ()))
    return RunSummary(
        run_id=run_id,
        trigger=trigger,
        judged=len(assessed),
        reused=sum(1 for f in features if f.request_id not in assessed),
        failed=len(failed),
        stopped=state.get("stopped"),
        stopped_limit=state.get("stopped_limit"),
        categories={m: categories[m] for m in get_args(MoSCoW)},
        bugs={s: severities[s] for s in get_args(Severity)},
        top=[f.request_id for f in features[:TOP]],
        capacity=None if plan is None else plan.horizon.feature_points,
        committed=None if plan is None else ranking.committed_points(plan),
        unscored=len(state.get("unscored", {})),
    )


def positions(plan: Plan) -> dict[str, int]:
    """The plan's features and their positions, as a run's stats keep them (JSON keys are text)."""
    return {str(f.request_id): f.position for f in plan.features}


async def run_prioritization(
    context: PrioritizationContext,
    *,
    rejudge_all: bool = False,
    trigger: Trigger = "console",
    trace: TraceHub | None = None,
    on_started: Callable[[int], None] | None = None,
    after_run: int | None = None,
) -> RunSummary:
    """Run the graph once; `on_started` is told the run id as soon as the row exists (the 202 of the API).
    `after_run`: the analysis run a chained run follows (kept in its stats)."""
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
    config: RunnableConfig = {"callbacks": callbacks}

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    inputs: PrioritizeState = {"rejudge_all": rejudge_all, "trigger": trigger}
    started = time.perf_counter()
    try:
        async with work_of(run_id, RUN_GRAPH, context.works, numbers) as (work, handlers):
            callbacks.extend(handlers)  # the call that served each request, numbered as in the call log
            ran = replace(context, run_id=run_id, work=work)
            state = cast(PrioritizeState, await GRAPH.ainvoke(inputs, config, context=ran))
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.runs.finish_run(run_id, {"error": error, "trigger": trigger, "steps": steps()})
        if trace is not None:
            await trace.publish(run_id, {"type": "error", "detail": error}, last=True)
        raise
    summary = summary_of(run_id, trigger, state)
    stats: dict[str, Any] = summary.model_dump(mode="json", exclude={"run_id"})
    stats |= {"rejudge_all": rejudge_all, "saved": state.get("saved", 0), "steps": steps()}
    stats["unscored"] = {str(k): v for k, v in sorted(state.get("unscored", {}).items())}
    stats["failed_steps"] = {
        step: sorted(errors) for step, errors in state.get("failed", {}).items() if errors
    }
    if after_run is not None:
        stats["after_run"] = after_run
    plan = state.get("plan")
    if plan is not None:
        stats[POSITIONS] = positions(plan)
        if context.outcome is not None:
            outcome = await _outcome(context, run_id, state, plan, steps(), time.perf_counter() - started)
            if outcome is not None:
                stats["outcome"] = outcome
    await context.runs.finish_run(run_id, stats)
    if trace is not None:
        await trace.publish(run_id, {"type": "done", "report": stats}, last=True)
    return summary


async def _outcome(
    context: PrioritizationContext,
    run_id: int,
    state: PrioritizeState,
    plan: Plan,
    steps: list[dict[str, object]],
    seconds: float,
) -> dict[str, Any] | None:
    """The run's outcome (TC.9): its plan in plan order (position, title, RICE, category), what it set aside,
    what it cost."""
    assert context.outcome is not None
    titles = {s.request_id: s.title for s in state.get("sources", [])}
    return await prioritize_outcome(
        context.outcome,
        run_id,
        steps,
        lens=None,
        candidates=len(titles),
        ranked=[(f.position, titles[f.request_id], f.score.rice, f.moscow.category) for f in plan.features],
        unscored=len(state.get("unscored", {})),
        set_aside=len(plan.bugs),
        failed=len({rid for errors in state.get("failed", {}).values() for rid in errors}),
        seconds=seconds,
    )


# ── The start after an analysis ─────────────────────────────────────────────────────────────────────


def requests_changed(analysis_stats: dict[str, object]) -> bool:
    """Whether a finished analysis run created or changed requests (its stats: created, attached,
    partitioned, recovered), so the plan needs judging again. Pure."""

    def changed(value: object) -> bool:
        if isinstance(value, bool):
            return False
        if isinstance(value, int | float):
            return value > 0
        return isinstance(value, Sequence) and not isinstance(value, str) and len(value) > 0

    return any(changed(analysis_stats.get(key)) for key in CHANGES)


def _live_context() -> PrioritizationContext:
    """The live dependencies of a chained run (its own router: the console's choice for `prioritize`)."""
    return live_context(get_settings(), live_router(), log_call=lambda line: None)


async def start_after_analysis(analysis_run_id: int, analysis_stats: dict[str, object]) -> int | None:
    """The chained run's id, or None when the analysis changed no request or another run is open."""
    if not requests_changed(analysis_stats):
        return None
    runner, reset = get_prioritize_runner(), get_reset_runner()
    if runner.busy or reset.busy:
        return None
    context, hub = _live_context(), get_trace_hub()
    return await runner.launch(
        lambda on_started: run_prioritization(
            context, trigger="analysis", trace=hub, on_started=on_started, after_run=analysis_run_id
        )
    )


# ── « Expliquer » on demand ─────────────────────────────────────────────────────────────────────────


async def explain_on_demand(
    context: PrioritizationContext, plan: Plan, request_id: int, *, lens: str | None = None
) -> Judgment | None:
    """One rationale for a planned feature (« Expliquer », D8), written on its latest judgment with the
    facts of `plan` (the plan the PO is reading, under `lens`). None: the answer failed twice, or the
    provider was lost (the run's stats say which). `LookupError`: not a planned feature, or not judged;
    `ValueError`: no need to show the model."""
    item = next((f for f in plan.features if f.request_id == request_id), None)
    stored = (await context.judgments.latest()).get(request_id)
    if item is None or stored is None:
        raise LookupError(f"request {request_id}: not a judged feature of the plan")
    source = next((s for s in await context.evidence.sources() if s.request_id == request_id), None)
    shown = select_needs(source) if source is not None else ()
    if source is None or not shown:
        raise ValueError(f"request {request_id}: no need to show the model")
    llm = await context.router.for_graph(RUN_GRAPH)
    context = replace(context, router=llm)
    run_id = await context.runs.start_run(llm.provider, llm.model_name)
    callbacks: list[BaseCallbackHandler] = []
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls, numbers=CallNumbers()))
    why = explain.why_lines(item, source, plan, context.world)

    async def ask(_: object) -> Answers[RationaleAnswer]:
        return await explain.explain(llm, [(source, item, why, shown)], context.world)

    # The call is tagged with the graph's node, as a run's are, so the call log names its prompt (TC.8).
    config: RunnableConfig = {"callbacks": callbacks, "metadata": {"langgraph_node": "explain_ranks"}}
    answers = await RunnableLambda(ask).ainvoke(None, config)
    answer = answers.values.get(str(request_id))
    judgment = None
    if answer is not None:
        judgment = with_rationale(stored.judgment, answer, shown, run_id)
        versions = stored.facts.prompt_versions | {explain.PROMPT.name: explain.PROMPT.ref}
        facts = planning.facts_of(item, open_need_ids(source), lens, plan.horizon, versions)
        await context.judgments.save_rationale(request_id, judgment, facts)
    await context.runs.finish_run(
        run_id,
        {
            "trigger": "on_demand",
            "request_id": request_id,
            "explained": judgment is not None,
            "failed": bool(answers.failed),  # ids and flags only: the errors quote model text
            "stopped": answers.stopped,
            "calls": [_call(c) for c in answers.calls],
        },
    )
    return judgment


def _call(report: CallReport) -> dict[str, object]:
    return {"ok": report.ok, "attempts": report.attempts, "seconds": round(report.seconds, 2)}
