"""The `prioritize` graph (T5.2, ARCHITECTURE §4.3 « Arbitrer »): candidates → scored, ranked, explained.

  START ─ collect_candidates ─ select_evidence ─ llm_assess ─ score ─ propose_moscow ─ moscow ─ explain ─ END
                                                           └─ END         └─ END   (the provider stopped)

Code and model alternate, and every number is code's (hard rule 1, `domain/scoring.py`):
- `collect_candidates` (store): feature requests with their evidence; until T4.4, one stand-in per theme.
- `select_evidence` (code): what the model may read per candidate (`shown_evidence`: scorable, never flagged
  `suspicious_instruction`, one per account in turn, bounded). A bug cluster gets no call (severity triage,
  signal #9, listed by `scoring.prioritize`); a request with no scorable evidence gets none either.
- `llm_assess` (model, per item): an Impact level from the strategy's rubric, with justification and cited
  evidence, and a T-shirt effort (`prioritize_assess`).
- `score` (code): Reach, Confidence, Effort, RICE per item (`scoring.score_feature`).
- `propose_moscow` (model, per item): a MoSCoW ceiling from the strategy and the facts, no customer text
  (`prioritize_moscow`).
- `moscow` (code): `scoring.prioritize`, i.e. rank, value/effort quadrant, and the capacity rule applied to
  the ceilings (D9, ADR-031).
- `explain` (model, per item): a 3 to 5 sentence rationale from the computed facts, every figure checked
  (`prioritize_explain`).

A model step that loses the provider stops the run where it is (`stopped`); ranking a part of the backlog
would mislead. An item whose answer fails twice is reported: without an assessment it is not scored; without a
proposal it has no ceiling (ADR-031); without a rationale it keeps its rank.

Nothing is persisted yet (scores and `/prioritize` are T5.3): the run writes only its log, the `run` row
(`graph = "prioritize"`, steps of TC.3) and its model calls (TC.4), so it shows in the developer console.
Dependencies come in the run's context (`PrioritizeContext`), as in analyze: the tests run the same graph on
fakes, offline. `python -m app.graphs.prioritize --dry-run` runs it on the theme stand-ins.
"""

import argparse
import asyncio
import logging
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, TypedDict, cast

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from app.core.clock import now
from app.core.llm import LLMRouter
from app.core.settings import Settings, get_settings
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.scoring import Candidate, FeatureScore, Prioritization, prioritize, score_feature
from app.domain.vocabulary import Segment
from app.graphs.calls import CallLog, CallSink, SqlCallSink
from app.graphs.prioritize_assess import Assessment, assess, to_domain
from app.graphs.prioritize_explain import Explanation, explain
from app.graphs.prioritize_llm import CallReport, Shown, shown_evidence
from app.graphs.prioritize_moscow import MoscowProposal, propose
from app.graphs.prioritize_store import CandidateSource, PrioritizeStore, SqlThemeStandIns
from app.graphs.recorder import StepRecorder
from app.seed.world import World, load_world

# ── State, context, report ──────────────────────────────────────────────────────────────────────────


class PrioritizeState(TypedDict, total=False):
    sources: list[CandidateSource]  # collect_candidates
    shown: dict[str, list[Shown]]  # select_evidence: candidate id → what the model reads
    unscored: dict[str, str]  # candidate id → why it is not ranked (no_evidence, assess_failed)
    assessments: dict[str, Assessment]  # llm_assess
    candidates: list[Candidate]  # score: the domain candidates (bugs included, for triage listing)
    scores: dict[str, FeatureScore]  # score
    proposals: dict[str, MoscowProposal]  # propose_moscow
    plan: Prioritization  # moscow
    explanations: dict[str, Explanation]  # explain
    failed: dict[str, dict[str, str]]  # step → candidate id → error, after the retry
    stopped: str | None  # the provider became unreachable


@dataclass(frozen=True)
class PrioritizeContext:
    """Everything a run talks to, injected: the real clients in the API, fakes in the tests."""

    router: LLMRouter
    store: PrioritizeStore
    world: World  # the canon: OKRs, Impact rubric, scoring rules, lenses, capacity, modules, references
    clock: Callable[[], datetime]  # the demo clock (`DEMO_NOW`)
    calls: CallSink | None = None  # the LLM call log (TC.4); None: calls are not kept (tests)
    run_id: int = 0  # set by `run_prioritize` before the graph starts
    lens: str | None = None  # a strategy lens id: weights Reach by segment; None = plain account count
    capacity: float | None = None  # story points; None = the canon's sprint capacity
    log_call: Callable[[str], None] = field(default=lambda line: None)

    def segment_weights(self) -> Mapping[Segment, float] | None:
        if self.lens is None:
            return None
        for lens in self.world.strategy.lenses:
            if lens.id == self.lens:
                return lens.segment_weights
        raise ValueError(f"unknown lens {self.lens!r}: {[x.id for x in self.world.strategy.lenses]}")

    def sprint_capacity(self) -> float:
        if self.capacity is not None:
            return self.capacity
        return float(self.world.strategy.delivery.sprint_capacity_points)


Context = Runtime[PrioritizeContext]


class PrioritizeReport(BaseModel):
    run_id: int
    provider: str
    model: str
    lens: str | None
    capacity: float
    candidates: int
    stand_ins: list[str]  # what each candidate stands in for, until T4.4 ("theme 3")
    titles: dict[str, str]
    plan: Prioritization | None  # None when the run stopped before ranking
    unscored: dict[str, str]
    assessments: dict[str, Assessment]
    proposals: dict[str, MoscowProposal]
    explanations: dict[str, Explanation]
    failed: dict[str, dict[str, str]]
    stopped: str | None = None
    seconds: float

    def stats(self) -> dict[str, Any]:
        """What the `run` row keeps: ids, numbers and decisions; no text (the stats never hold customer words,
        and the rationales are T5.3's to persist)."""
        ranked = [
            {
                "id": i.score.candidate_id,
                "rank": i.rank,
                "rice": round(i.score.rice, 4),
                "moscow": i.moscow.category,
                "proposed": i.moscow.proposed,
            }
            for i in (self.plan.items if self.plan else ())
        ]
        return {
            "dry_run": True,
            "stand_ins": bool(self.stand_ins),
            "lens": self.lens,
            "capacity": self.capacity,
            "candidates": self.candidates,
            "ranked": ranked,
            "excluded": {e.candidate_id: e.reason for e in self.plan.excluded} if self.plan else {},
            "unscored": self.unscored,
            "failed": {step: sorted(errors) for step, errors in self.failed.items()},
            "explained": len(self.explanations),
            "stopped": self.stopped,
            "seconds": self.seconds,
        }


def _logger(ctx: PrioritizeContext, step: str) -> Callable[[CallReport], None]:
    return lambda c: ctx.log_call(f"{step} {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s")


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def collect_candidates(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    sources = await runtime.context.store.candidates()
    if len({s.id for s in sources}) != len(sources):
        raise ValueError("duplicate candidate ids")
    return {"sources": sources, "failed": {}}


async def select_evidence(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """What the model reads for each feature; a bug cluster is shown nothing (triage, not RICE)."""
    shown: dict[str, list[Shown]] = {}
    unscored: dict[str, str] = {}
    for source in state["sources"]:
        if source.kind == "bug":
            continue
        picked = list(shown_evidence(source))
        if picked:
            shown[source.id] = picked
        else:
            unscored[source.id] = "no_evidence"
    return {"shown": shown, "unscored": unscored}


async def llm_assess(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    items = [(s, state["shown"][s.id]) for s in state["sources"] if s.id in state["shown"]]
    answers = await assess(ctx.router, items, ctx.world, _logger(ctx, "assess"))
    unscored = state.get("unscored", {}) | dict.fromkeys(answers.failed, "assess_failed")
    return {
        "assessments": answers.values,
        "unscored": unscored,
        "failed": state.get("failed", {}) | {"assess": answers.failed},
        "stopped": answers.stopped,
    }


def after_model_step(next_node: str) -> Callable[[PrioritizeState], str]:
    """Go on unless the provider stopped: a ranking of a part of the backlog would mislead."""

    def route(state: PrioritizeState) -> str:
        return END if state.get("stopped") else next_node

    return route


async def score(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """Domain candidates (assessed features, and bugs for the triage list), and each feature's factors."""
    ctx = runtime.context
    assessments = state.get("assessments", {})
    candidates: list[Candidate] = []
    scores: dict[str, FeatureScore] = {}
    for source in state["sources"]:
        if source.kind == "bug":
            candidates.append(Candidate(id=source.id, kind="bug", evidence=source.evidence))
            continue
        if source.id not in assessments:
            continue  # unscored: no evidence, or the assessment failed
        impact, effort = to_domain(assessments[source.id], state["shown"][source.id], source.points)
        candidate = Candidate(id=source.id, evidence=source.evidence, impact=impact, effort=effort)
        candidates.append(candidate)
        scores[source.id] = score_feature(candidate, ctx.world.strategy.scoring, ctx.segment_weights())
    return {"candidates": candidates, "scores": scores}


async def propose_moscow(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    items = [(s, state["scores"][s.id]) for s in state["sources"] if s.id in state["scores"]]
    answers = await propose(ctx.router, items, state["assessments"], ctx.world, _logger(ctx, "moscow"))
    return {
        "proposals": answers.values,
        "failed": state.get("failed", {}) | {"moscow": answers.failed},
        "stopped": answers.stopped,
    }


async def moscow(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """Rank, quadrant, and the capacity rule applied to the proposals as ceilings (code only)."""
    ctx = runtime.context
    plan = prioritize(
        state["candidates"],
        ctx.world.strategy.scoring,
        ctx.sprint_capacity(),
        ctx.segment_weights(),
        {cid: p.category for cid, p in state.get("proposals", {}).items()},
    )
    return {"plan": plan}


async def explain_ranking(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    plan = state["plan"]
    ranked_ids = {i.score.candidate_id for i in plan.items}
    explanations, answers = await explain(
        ctx.router,
        plan,
        {s.id: s for s in state["sources"] if s.id in ranked_ids},
        state["shown"],
        state["assessments"],
        {cid: state["scores"][cid].impact.cited_feedback_ids for cid in ranked_ids},
        ctx.world,
        _logger(ctx, "explain"),
    )
    return {
        "explanations": explanations,
        "failed": state.get("failed", {}) | {"explain": answers.failed},
        "stopped": answers.stopped,
    }


# ── Graph and run ───────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[PrioritizeState, PrioritizeContext, PrioritizeState, PrioritizeState]:
    graph = StateGraph(PrioritizeState, context_schema=PrioritizeContext)
    graph.add_node("collect_candidates", collect_candidates)
    graph.add_node("select_evidence", select_evidence)
    graph.add_node("llm_assess", llm_assess)
    graph.add_node("score", score)
    graph.add_node("propose_moscow", propose_moscow)
    graph.add_node("moscow", moscow)
    graph.add_node("explain", explain_ranking)
    graph.add_edge(START, "collect_candidates")
    graph.add_edge("collect_candidates", "select_evidence")
    graph.add_edge("select_evidence", "llm_assess")
    # The possible targets, listed: LangGraph draws the graph (console, docs) from them, not from the code.
    graph.add_conditional_edges("llm_assess", after_model_step("score"), ["score", END])
    graph.add_edge("score", "propose_moscow")
    graph.add_conditional_edges("propose_moscow", after_model_step("moscow"), ["moscow", END])
    graph.add_edge("moscow", "explain")
    graph.add_edge("explain", END)
    return graph


GRAPH = build_graph().compile(name="prioritize")


def report_of(
    ctx: PrioritizeContext, provider: str, model: str, state: PrioritizeState, seconds: float
) -> PrioritizeReport:
    sources = state.get("sources", [])
    return PrioritizeReport(
        run_id=ctx.run_id,
        provider=provider,
        model=model,
        lens=ctx.lens,
        capacity=ctx.sprint_capacity(),
        candidates=len(sources),
        stand_ins=[s.stand_in for s in sources if s.stand_in],
        titles={s.id: s.title for s in sources},
        plan=state.get("plan"),
        unscored=state.get("unscored", {}),
        assessments=state.get("assessments", {}),
        proposals=state.get("proposals", {}),
        explanations=state.get("explanations", {}),
        failed={step: errors for step, errors in state.get("failed", {}).items() if errors},
        stopped=state.get("stopped"),
        seconds=round(seconds, 2),
    )


async def run_prioritize(context: PrioritizeContext) -> PrioritizeReport:
    """One prioritize run, recorded in the `run` table (a run log, not product data) with its steps and calls.

    A run that crashes is still closed, with its error in `stats`.
    """
    context.segment_weights()  # an unknown lens fails before any row or call
    router = context.router
    provider = router.active
    model = router.configs[provider].model if provider != "replay" else "replay"
    run_id = await context.store.start_run(context.clock(), provider, model)
    recorder = StepRecorder()
    callbacks: list[BaseCallbackHandler] = [recorder]
    if context.calls is not None:
        callbacks.append(CallLog(run_id, context.calls))
    config: RunnableConfig = {"callbacks": callbacks}
    ctx = replace(context, run_id=run_id)
    started = time.perf_counter()

    def steps() -> list[dict[str, object]]:
        return [step.model_dump() for step in recorder.steps()]

    try:
        state = cast(PrioritizeState, await GRAPH.ainvoke({}, config, context=ctx))
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:500]
        await context.store.finish_run(run_id, context.clock(), {"error": error, "steps": steps()})
        raise
    report = report_of(ctx, provider, model, state, time.perf_counter() - started)
    await context.store.finish_run(run_id, context.clock(), report.stats() | {"steps": steps()})
    return report


def prioritize_context(
    settings: Settings, router: LLMRouter, log_call: Callable[[str], None], *, lens: str | None = None
) -> PrioritizeContext:
    """The live dependencies: the active provider, the theme stand-ins in Postgres, the canon."""
    return PrioritizeContext(
        router=router,
        store=SqlThemeStandIns(get_sessionmaker()),
        world=load_world(settings.repo_dir / "seed" / "world"),
        clock=lambda: now(settings),
        calls=SqlCallSink(get_sessionmaker()),
        lens=lens,
        log_call=log_call,
    )


# ── `python -m app.graphs.prioritize --dry-run` ─────────────────────────────────────────────────────

STAND_IN_NOTE = (
    "Stand-ins: each candidate is an analyze theme (label + summary as the request, its members as the "
    "evidence). Feature requests come with T4.4; nothing is persisted before T5.3."
)


def render_candidates(sources: list[CandidateSource]) -> str:
    lines = [STAND_IN_NOTE, ""]
    for s in sources:
        shown = shown_evidence(s) if s.kind == "feature" else ()
        flagged = sum(1 for e in s.evidence if e.suspicious_instruction)
        lines.append(
            f"{s.id:<10} {s.kind:<7} {len(s.evidence):>3} evidence, {len(shown)} shown, {flagged} flagged  "
            f"{s.title}"
        )
    return "\n".join(lines)


def render_report(report: PrioritizeReport) -> str:
    lens = report.lens or "none (plain account count)"
    lines = [
        STAND_IN_NOTE if report.stand_ins else "",
        f"run {report.run_id} · {report.provider} ({report.model}) · lens {lens} · "
        f"capacity {report.capacity:g} pts · {report.seconds:.0f} s",
        "",
    ]
    plan = report.plan
    for item in plan.items if plan else ():
        s, m = item.score, item.moscow
        cid = s.candidate_id
        tshirt = f" {s.effort.tshirt}" if s.effort.tshirt else ""
        lines += [
            f"#{item.rank} {cid} {report.titles[cid]}",
            f"   RICE {s.rice:.2f} = R {s.reach.value:g} x I {s.impact.value:g} ({s.impact.level}) x "
            f"C {s.confidence.value:g} / E {s.effort.points:g}{tshirt} · {item.quadrant} · "
            f"{m.category} (proposed {m.proposed}, {m.reason}, committed {m.committed_after:g})"
            + (f" · {', '.join(s.flags)}" if s.flags else ""),
            f"   impact: {report.assessments[cid].justification} "
            f"[cites {', '.join(s.impact.cited_feedback_ids)}]",
        ]
        if cid in report.proposals:
            lines.append(f"   moscow: {report.proposals[cid].justification}")
        if cid in report.explanations:
            why = report.explanations[cid]
            lines.append(f"   why: {why.text} [cites {', '.join(why.cited_feedback_ids)}]")
        lines.append("")
    for e in plan.excluded if plan else ():
        lines.append(f"excluded {e.candidate_id} {report.titles[e.candidate_id]}: {e.reason} (no model call)")
    for cid, reason in report.unscored.items():
        lines.append(f"unscored {cid} {report.titles[cid]}: {reason}")
    for step, errors in report.failed.items():
        lines += [f"failed {step} {cid}: {error}" for cid, error in errors.items()]
    if report.stopped:
        lines.append(f"STOPPED: {report.stopped}")
    return "\n".join(lines)


async def _main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.graphs.prioritize", description=__doc__.split("\n")[0]
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--dry-run", action="store_true", help="rank the theme stand-ins; writes only the run log"
    )
    mode.add_argument(
        "--list", action="store_true", help="list the stand-in candidates: no model call, no write"
    )
    parser.add_argument("--lens", help="strategy lens id (strategy.yaml lenses), e.g. croissance_enterprise")
    args = parser.parse_args(argv)
    settings = get_settings()
    try:
        if args.list:
            print(render_candidates(await SqlThemeStandIns(get_sessionmaker()).candidates()))
            return 0
        context = prioritize_context(
            settings, LLMRouter(), lambda line: print(line, flush=True), lens=args.lens
        )
        report = await run_prioritize(context)
    finally:
        await dispose_engine()
    print(render_report(report))
    return 1 if report.stopped else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
    sys.exit(asyncio.run(_main(sys.argv[1:])))
