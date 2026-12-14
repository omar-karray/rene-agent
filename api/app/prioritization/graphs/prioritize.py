"""The `prioritize` graph v2 (V2; review D3, D4, D8): incremental, saved on stop. Wiring only: each node calls
one job of the package.

  START ─ load_requests ─ select_evidence ─ assess_impact ─ score_rice ─ propose_moscow ─ rank_requests
        ─ explain_ranks ─ save_judgments ─ END

- `load_requests` (store): every request with its needs, the stored judgments, the PO's overrides. Only the
  features whose judgment is missing, changed (fingerprint) or incomplete (no ceiling) are **to judge** (all
  with `rejudge_all`, « Tout réévaluer », `judging/record.needs_judging`); the others keep their judgment.
- `select_evidence` (code): the needs shown per feature (`evidence.select`); none: `no_scorable_evidence`.
- `assess_impact`, `propose_moscow` (model, one call per request to judge), each request told to the run's
  work log as it is judged (ADR-126), as `explain_ranks`'s.
- `score_rice`, `rank_requests` (code): every feature scored with the v2 factors, judged now or before, the
  PO's overrides applied; the plan under the horizon, ceilings capped by code (decision 3); the facts of each
  feature now (D6). Both call the read side's pure functions (`ranking.score_features`,
  `ranking.rank_features`), so the plan a run saves is the plan `GET /prioritize` rebuilds.
- `explain_ranks` (model): the features in the horizon whose rationale is missing or stale (D8).
- `save_judgments` (store): what was judged, and the rationales rewritten, with fingerprint and facts.

**Saved on stop.** A model step that loses the provider sets `stopped`: the later model steps ask nothing, the
code steps still score and rank, and `save_judgments` saves what was judged before the loss, so the cheapest
step stopping never throws the expensive ones away (v1 lost them). A judgment saved without its ceiling is
finished by the next run. Step names are verb + object (ADR-053), v1's kept; the saving step says what it
saves.
"""

from collections.abc import Callable
from itertools import pairwise
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.core.model_io import CallReport
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import ShownNeed, open_need_ids, select_needs
from app.prioritization.judging import assess, explain, propose
from app.prioritization.judging.record import (
    PROMPT_VERSIONS,
    fingerprint_of,
    needs_judging,
    new_judgment,
    with_proposal,
    with_rationale,
)
from app.prioritization.judging.schema import ImpactAnswer, MoscowAnswer, RationaleAnswer
from app.prioritization.judging.store import Judgment, StoredJudgment
from app.prioritization.overrides.model import Override
from app.prioritization.rules import capacity
from app.prioritization.rules import plan as planning
from app.prioritization.rules.factors import RequestScore
from app.prioritization.rules.plan import Facts, Plan
from app.prioritization.rules.scoring import FeatureScore
from app.prioritization.rules.triage import triage
from app.prioritization.views import NotRankedReason
from app.runtime.work import watching

LENS = None  # a run ranks on the plain account count; lenses are the reader's (`ranking.py`)


class PrioritizeState(TypedDict, total=False):
    rejudge_all: bool  # input: « Tout réévaluer »
    trigger: Literal["console", "analysis"]  # input (D5)
    sources: list[RequestSource]  # load_requests
    stored: dict[int, StoredJudgment]  # load_requests: the latest judgment per request
    overrides: dict[int, Override]  # load_requests: the PO's current overrides
    to_judge: list[int]  # load_requests: new, changed or incomplete (all with `rejudge_all`)
    shown: dict[int, list[ShownNeed]]  # select_evidence
    unscored: dict[int, NotRankedReason]  # request id → why it is not ranked
    assessments: dict[int, ImpactAnswer]  # assess_impact
    proposals: dict[int, MoscowAnswer]  # propose_moscow
    scores: dict[int, RequestScore]  # score_rice
    plan: Plan  # rank_requests
    capped: dict[int, bool]  # rank_requests: the weak-signal cap lowered the ceiling
    facts: dict[int, Facts]  # rank_requests: each planned feature's facts now
    rationales: dict[int, RationaleAnswer]  # explain_ranks
    failed: dict[str, dict[int, str]]  # model step → request id → error, after the retry
    calls: list[CallReport]
    stopped: str | None  # the provider became unreachable: later steps skip the model
    stopped_limit: dict[str, Any] | None  # the provider's limit when that is why (`limits.limit_view`, rev 3)
    saved: int  # save_judgments


Context = Runtime[PrioritizationContext]


def _logger(ctx: PrioritizationContext, step: str) -> Callable[[CallReport], None]:
    return lambda c: ctx.log_call(f"{step} {c.key} {'ok' if c.ok else 'FAILED'} {c.seconds:.1f}s")


def _sources(state: PrioritizeState) -> dict[int, RequestSource]:
    return {s.request_id: s for s in state.get("sources", [])}


def judgments_now(state: PrioritizeState) -> dict[int, Judgment]:
    """Every request's judgment as this run holds it (`judgment_now`), those with one."""
    found = {s.request_id: judgment_now(state, s.request_id) for s in state.get("sources", [])}
    return {rid: j for rid, j in found.items() if j is not None}


def _failed(state: PrioritizeState, step: str, errors: dict[str, str]) -> dict[str, dict[int, str]]:
    return state.get("failed", {}) | {step: {int(k): v for k, v in errors.items()}}


def judgment_now(state: PrioritizeState, request_id: int) -> Judgment | None:
    """A request's judgment as this run holds it: the run's assessment (with its ceiling once proposed), else
    the stored judgment (kept when judging it again failed), else None."""
    if (answer := state.get("assessments", {}).get(request_id)) is not None:
        judgment = new_judgment(answer, state["shown"][request_id])
        proposal = state.get("proposals", {}).get(request_id)
        return judgment if proposal is None else with_proposal(judgment, proposal)
    stored = state.get("stored", {}).get(request_id)
    return None if stored is None else stored.judgment


# What each model step tells the run's work log (ADR-126), per request: codes code stores, never the text.


def assessed_outcome(answer: ImpactAnswer) -> dict[str, object]:
    return {"impact": answer.impact, "effort": answer.effort}


def proposed_outcome(answer: MoscowAnswer) -> dict[str, object]:
    return {"category": answer.category}


def explained_outcome(answer: RationaleAnswer) -> dict[str, object]:
    return {"cited": len(answer.citations)}


# ── Nodes ───────────────────────────────────────────────────────────────────────────────────────────


async def load_requests(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    sources = await ctx.evidence.sources()
    stored = await ctx.judgments.latest()
    rejudge_all = state.get("rejudge_all", False)
    to_judge = [
        s.request_id for s in sources if needs_judging(s, stored.get(s.request_id), rejudge_all=rejudge_all)
    ]
    return {
        "sources": sources,
        "stored": stored,
        "overrides": await ctx.overrides.current(),
        "to_judge": to_judge,
        "failed": {},
        "calls": [],
    }


async def select_evidence(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """The needs each feature shows the model; a bug is shown nothing (triage, not RICE)."""
    shown: dict[int, list[ShownNeed]] = {}
    unscored: dict[int, NotRankedReason] = {}
    for source in state["sources"]:
        if source.kind == "bug":
            continue
        if picked := select_needs(source):
            shown[source.request_id] = list(picked)
        else:
            unscored[source.request_id] = "no_scorable_evidence"
    return {"shown": shown, "unscored": unscored}


async def assess_impact(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    sources, shown = _sources(state), state["shown"]
    items = [(sources[i], shown[i]) for i in state["to_judge"] if i in shown]
    told = watching(ctx.work, "assess_impact", "request", assessed_outcome, target=int)
    answers = await assess.assess(ctx.router, items, ctx.world, _logger(ctx, "assess_impact"), told)
    return {
        "assessments": {int(k): a for k, a in answers.values.items()},
        "failed": _failed(state, "assess_impact", answers.failed),
        "calls": [*state.get("calls", []), *answers.calls],
        "stopped": answers.stopped,
        "stopped_limit": answers.stopped_limit,
    }


async def score_rice(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """Every feature with needs to show and a judgment (this run's or a stored one), scored by code."""
    scores, unscored = ranking.score_features(
        state["sources"],
        judgments_now(state),
        state.get("overrides", {}),
        runtime.context.world.strategy.scoring,
        failed=state.get("failed", {}).get("assess_impact", {}).keys(),
    )
    return {"scores": scores, "unscored": state.get("unscored", {}) | unscored}


async def propose_moscow(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    ctx = runtime.context
    if state.get("stopped"):
        return {}
    sources, scores = _sources(state), state.get("scores", {})
    items = [(sources[i], scores[i], a) for i, a in state.get("assessments", {}).items() if i in scores]
    told = watching(ctx.work, "propose_moscow", "request", proposed_outcome, target=int)
    answers = await propose.propose(
        ctx.router, items, ctx.world, _logger(ctx, "propose_moscow"), told, now=ctx.clock()
    )
    return {
        "proposals": {int(k): p for k, p in answers.values.items()},
        "failed": _failed(state, "propose_moscow", answers.failed),
        "calls": [*state.get("calls", []), *answers.calls],
        "stopped": answers.stopped,
        "stopped_limit": answers.stopped_limit,
    }


async def rank_requests(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """The plan under the horizon, ceilings capped by code (or the PO's), and each feature's facts now."""
    ctx = runtime.context
    world = ctx.world
    delivery = world.strategy.delivery
    reports = await ctx.evidence.bug_reports()
    bugs = {
        s.request_id: triage(reports.get(s.request_id, []), world.strategy.triage, ctx.clock())
        for s in state["sources"]
        if s.kind == "bug"
    }
    horizon = capacity.horizon(
        delivery.sprint_capacity_points, delivery.horizon_sprints, delivery.bug_reserve
    )
    plan, capped = ranking.rank_features(
        state.get("scores", {}),
        judgments_now(state),
        state.get("overrides", {}),
        bugs,
        horizon,
        world.strategy.scoring,
    )
    sources, stored, assessed = _sources(state), state.get("stored", {}), state.get("assessments", {})

    def versions(rid: int) -> dict[str, str]:
        return PROMPT_VERSIONS if rid in assessed or rid not in stored else stored[rid].facts.prompt_versions

    facts = {
        f.request_id: planning.facts_of(
            f, open_need_ids(sources[f.request_id]), LENS, horizon, versions(f.request_id)
        )
        for f in plan.features
    }
    return {"plan": plan, "capped": capped, "facts": facts}


def rationale_wanted(state: PrioritizeState, request_id: int) -> bool:
    """A rationale to write: the request was judged now, or never explained, or its facts moved (stale)."""
    if request_id in state.get("assessments", {}):
        return True
    stored = state.get("stored", {}).get(request_id)
    if stored is None or stored.judgment.rationale is None:
        return True
    return bool(planning.stale_facts(stored.facts, state["facts"][request_id]))


async def explain_ranks(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """The features in the horizon (Must, Should, Could) whose rationale is missing or stale."""
    ctx = runtime.context
    if state.get("stopped"):
        return {}
    plan, sources, shown = state["plan"], _sources(state), state["shown"]
    wanted = [
        (sources[f.request_id], f)
        for f in plan.features
        if f.moscow.category != "wont" and rationale_wanted(state, f.request_id)
    ]
    items = [(s, f, explain.why_lines(f, s, plan, ctx.world), shown[s.request_id]) for s, f in wanted]
    told = watching(ctx.work, "explain_ranks", "request", explained_outcome, target=int)
    answers = await explain.explain(ctx.router, items, ctx.world, _logger(ctx, "explain_ranks"), told)
    return {
        "rationales": {int(k): a for k, a in answers.values.items()},
        "failed": _failed(state, "explain_ranks", answers.failed),
        "calls": [*state.get("calls", []), *answers.calls],
        "stopped": answers.stopped,
        "stopped_limit": answers.stopped_limit,
    }


async def save_judgments(state: PrioritizeState, runtime: Context) -> PrioritizeState:
    """This run's judgments, and the stored ones whose rationale it rewrote, with fingerprint and facts."""
    ctx = runtime.context
    plan = state.get("plan")
    if plan is None:
        return {"saved": 0}
    sources, stored = _sources(state), state.get("stored", {})
    assessed, rationales = state.get("assessments", {}), state.get("rationales", {})
    capped, facts, shown = state.get("capped", {}), state.get("facts", {}), state.get("shown", {})
    explained = {explain.PROMPT.name: explain.PROMPT.ref}
    rows: dict[int, tuple[Judgment, str, Facts, FeatureScore]] = {}
    for item in plan.features:
        rid = item.request_id
        judgment = judgment_now(state, rid)
        if judgment is None or (rid not in assessed and rid not in rationales):
            continue  # reused as it is
        judgment = judgment.model_copy(update={"ceiling_capped": capped.get(rid, False)})
        row_facts = facts[rid]
        if rid in rationales:
            judgment = with_rationale(judgment, rationales[rid], shown[rid], ctx.run_id)
            row_facts = row_facts.model_copy(
                update={"prompt_versions": row_facts.prompt_versions | explained}
            )
        fingerprint = fingerprint_of(sources[rid]) if rid in assessed else stored[rid].fingerprint
        rows[rid] = (judgment, fingerprint, row_facts, item.score)
    if rows:
        await ctx.judgments.save(ctx.run_id, rows, ctx.router.provider, ctx.router.model_name)
    return {"saved": len(rows)}


# ── Graph ───────────────────────────────────────────────────────────────────────────────────────────


def build_graph() -> StateGraph[PrioritizeState, PrioritizationContext, PrioritizeState, PrioritizeState]:
    """The wiring above, in a line: a model step that stopped leaves the later model steps nothing to ask, and
    the code steps still rank and save what was judged."""
    graph = StateGraph(PrioritizeState, context_schema=PrioritizationContext)
    # Each node is added by its function: its name is the function's, so the two never drift apart (TC.11).
    steps = (
        load_requests,
        select_evidence,
        assess_impact,
        score_rice,
        propose_moscow,
        rank_requests,
        explain_ranks,
        save_judgments,
    )
    for node in steps:
        graph.add_node(node)
    graph.add_edge(START, steps[0].__name__)
    for before, after in pairwise(steps):
        graph.add_edge(before.__name__, after.__name__)
    graph.add_edge(steps[-1].__name__, END)
    return graph


GRAPH = build_graph().compile(name="prioritize")
