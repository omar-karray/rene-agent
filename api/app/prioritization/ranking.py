"""The plan the PO reads, rebuilt by code with no model call (V3; ADR-039's « judge once, re-rank in
milliseconds », review D10).

- `current_plan` reads the requests as they are now (their needs: Reach and Confidence are always counted from
  the evidence, rule 1), the latest judgment per request and the PO's overrides, and builds the plan
  (`rules.plan.build_plan`) under a lens and a horizon (the PO's trial span or `strategy.yaml`'s).
- `plan_view` turns it into the API's `PlanView`: the why lines, staleness against the stored facts, movement
  against the previous run, the theme roll-ups, provenance.
- `preview` is the what-if: the same plan with hypothetical overrides, diffed against the current one
  (`rules.plan.moves`). Nothing is written. The screen's « Simuler » and René's `simulate_ranking` read it.

**One rule, one place.** A run's `score_rice` and `rank_requests` steps and this read side build the plan
with the same two pure functions (`score_features`, `rank_features`), so the plan a run saves and the plan
the PO reads never disagree on what an override, a ceiling or the weak-signal cap does.

**What a preview compares.** `before` is the plan as it is (the PO's overrides, `strategy.yaml`'s horizon)
and `after` the plan as it would be (the trial horizon, if any, and the hypothetical changes), both under the
same lens: a lens is a way of reading, a trial horizon and an override are what-ifs. So « et sur 4 sprints ? »
with no change still answers the moves the longer span makes.

**Movement** compares the plain plan (no lens, the default horizon: what a run ranks) with the positions the
previous run kept (`RunStore.previous_positions`); under a lens or a trial horizon it is not shown, since a
lens's reordering is not a move.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field

from app.domain.bugs import bug_life
from app.domain.keys import format_key
from app.domain.vocabulary import Segment
from app.prioritization.context import BugState, PrioritizationContext, SheetRow
from app.prioritization.evidence.model import RequestSource
from app.prioritization.evidence.select import open_need_ids, scored_evidence, select_needs
from app.prioritization.judging import explain, propose
from app.prioritization.judging.record import fingerprint_of, impact_of
from app.prioritization.judging.store import Judgment, StoredJudgment
from app.prioritization.overrides.model import Override
from app.prioritization.rules import capacity, factors
from app.prioritization.rules import plan as planning
from app.prioritization.rules.capacity import Horizon
from app.prioritization.rules.factors import PriorityRules, RequestScore
from app.prioritization.rules.plan import Move, Plan, PlannedFeature, SprintPin
from app.prioritization.rules.scoring import MoSCoW
from app.prioritization.rules.triage import (
    NO_DECISIONS,
    BugDecisions,
    Report,
    Triage,
    bug_lane,
    sort_key,
    triage,
)
from app.prioritization.views import (
    BudgetView,
    BugItem,
    BugSheetState,
    CapacityView,
    ChangeInput,
    ConfidenceView,
    EffortView,
    FeatureItem,
    HorizonView,
    ImpactView,
    MoscowView,
    MovementView,
    MoveView,
    NotRanked,
    NotRankedReason,
    PlanView,
    PreviewRequest,
    PreviewView,
    RationaleView,
    ReachView,
    RunRef,
    ThemeRollupView,
    ValueEffortView,
)
from app.screens.provenance import GeneratedBy
from app.seed.world import World

COMMITTED: tuple[MoSCoW, ...] = ("must", "should", "could")  # the categories that take feature capacity

# ── The plan, pure: shared with the run's steps ─────────────────────────────────────────────────────


def score_features(
    sources: Iterable[RequestSource],
    judgments: Mapping[int, Judgment],
    overrides: Mapping[int, Override],
    rules: PriorityRules,
    *,
    failed: Collection[int] = (),
    weights: Mapping[Segment, float] | None = None,
) -> tuple[dict[int, RequestScore], dict[int, NotRankedReason]]:
    """Every feature with a need to show the model and a judgment, scored by code (the PO's Impact and Effort
    when she set them), and why each other feature is not ranked: no need to show
    (`no_scorable_evidence`), its judging failed twice in this run (`failed`), or not judged yet. Bugs are
    neither: they have their lane. Pure."""
    scores: dict[int, RequestScore] = {}
    unscored: dict[int, NotRankedReason] = {}
    for source in sources:
        rid = source.request_id
        if source.kind == "bug":
            continue
        if not select_needs(source):
            unscored[rid] = "no_scorable_evidence"
            continue
        judgment = judgments.get(rid)
        if judgment is None:
            unscored[rid] = "judging_failed" if rid in failed else "not_judged"
            continue
        override = overrides.get(rid)
        effort = factors.request_effort(
            po_points=override.effort_points if override else None,
            story_points=source.story_points,
            tshirt=judgment.effort_tshirt,
            rules=rules,
        )
        scores[rid] = factors.score_request(
            rid, scored_evidence(source), impact_of(judgment, override), effort, rules, weights
        )
    return scores, unscored


def rank_features(
    scores: Mapping[int, RequestScore],
    judgments: Mapping[int, Judgment],
    overrides: Mapping[int, Override],
    bugs: Mapping[int, Triage],
    horizon: Horizon,
    rules: PriorityRules,
) -> tuple[Plan, dict[int, bool]]:
    """The plan under `horizon`: each feature's ceiling (the PO's, else the model's after the weak-signal cap,
    Must when it has none), the capacity rule, the plan order and the cut line under the PO's sprint pins;
    the bugs by severity. Also whether the cap lowered each ceiling. Pure."""
    ceilings: dict[str, MoSCoW] = {}
    capped: dict[int, bool] = {}
    pins: dict[str, SprintPin] = {}
    for rid, score in scores.items():
        judgment, override = judgments.get(rid), overrides.get(rid)
        ceilings[score.candidate_id], capped[rid] = propose.ceiling_of(
            judgment.moscow_proposed if judgment else None,
            score.flags,
            rules.ceiling_cap,
            override.moscow if override else None,
        )
        if override is not None and override.sprint is not None:
            pins[score.candidate_id] = override.sprint
    plan = planning.build_plan(
        list(scores.values()),
        ceilings,
        {scores[rid].candidate_id: was for rid, was in capped.items()},
        bugs,
        horizon,
        rules,
        pins=pins,
    )
    return plan, capped


def lens_weights(world: World, lens: str | None) -> Mapping[Segment, float] | None:
    """A strategy lens's segment weights (`strategy.yaml` `lenses`); None: the plain account count.
    `ValueError` on an unknown lens."""
    if lens is None:
        return None
    for known in world.strategy.lenses:
        if known.id == lens:
            return known.segment_weights
    raise ValueError(f"unknown lens {lens!r}: one of {[x.id for x in world.strategy.lenses]}")


def horizon_of(world: World, sprints: int | None = None) -> Horizon:
    """`strategy.yaml`'s horizon, or the PO's trial span (`ValueError` outside 1..12 sprints)."""
    delivery = world.strategy.delivery
    return capacity.horizon(
        delivery.sprint_capacity_points, delivery.horizon_sprints, delivery.bug_reserve, sprints=sprints
    )


def merged(current: Override | None, change: ChangeInput) -> Override:
    """A hypothetical change laid over the request's override: its None fields keep the current value; a
    `sprint` of `none` takes the pin away."""
    base = current or Override()
    update: dict[str, object] = {
        name: value
        for name in ("impact_level", "effort_points", "moscow")
        if (value := getattr(change, name)) is not None
    }
    if change.sprint is not None:
        update["sprint"] = None if change.sprint == "none" else change.sprint
    return base.model_copy(update=update)


# ── What the plan is built from ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class PlanInputs:
    """The stored state a plan is rebuilt from, read once per request."""

    sources: dict[int, RequestSource]
    stored: dict[int, StoredJudgment]
    overrides: dict[int, Override]
    triages: dict[int, Triage]  # per bug request in the lane, at the PO's severity when they set one
    code: dict[int, Triage] = field(
        default_factory=dict
    )  # per bug request, code's triage alone (out ones too)
    decisions: BugDecisions = NO_DECISIONS  # the PO's severities, the bugs out of the lane
    reports: dict[int, list[Report]] = field(default_factory=dict)  # per bug request: when each arrived

    @property
    def judgments(self) -> dict[int, Judgment]:
        return {rid: s.judgment for rid, s in self.stored.items()}


@dataclass(frozen=True)
class Built:
    plan: Plan
    unscored: dict[int, NotRankedReason]
    capped: dict[int, bool]


async def read_inputs(context: PrioritizationContext) -> PlanInputs:
    sources = {s.request_id: s for s in await context.evidence.sources()}
    reports = await context.evidence.bug_reports()
    rules, now = context.world.strategy.triage, context.clock()
    code = {rid: triage(reports.get(rid, []), rules, now) for rid, s in sources.items() if s.kind == "bug"}
    decisions = await context.bugs.decisions() if context.bugs is not None else NO_DECISIONS
    return PlanInputs(
        sources=sources,
        stored=await context.judgments.latest(),
        overrides=await context.overrides.current(),
        triages=bug_lane(code, decisions),
        code=code,
        decisions=decisions,
        reports={rid: reports.get(rid, []) for rid in code},
    )


def build(
    inputs: PlanInputs,
    world: World,
    horizon: Horizon,
    weights: Mapping[Segment, float] | None,
    overrides: Mapping[int, Override],
) -> Built:
    """The plan from the inputs under `horizon` and `weights`, with `overrides` (the PO's, or the PO's with
    hypothetical ones laid over). Pure."""
    rules = world.strategy.scoring
    judgments = inputs.judgments
    scores, unscored = score_features(inputs.sources.values(), judgments, overrides, rules, weights=weights)
    plan, capped = rank_features(scores, judgments, overrides, inputs.triages, horizon, rules)
    return Built(plan, unscored, capped)


async def current_plan(
    context: PrioritizationContext,
    lens: str | None = None,
    horizon_sprints: int | None = None,
    hypothetical: Mapping[int, Override] | None = None,
) -> Plan:
    """The plan from the stored judgments and overrides; `hypothetical` overrides (request id → override)
    are laid over the PO's, never saved: each replaces that request's whole override. `ValueError` on an
    unknown lens or a horizon out of range."""
    world = context.world
    weights, horizon = lens_weights(world, lens), horizon_of(world, horizon_sprints)
    inputs = await read_inputs(context)
    return build(inputs, world, horizon, weights, {**inputs.overrides, **(hypothetical or {})}).plan


# ── The view (`GET /prioritize`) ────────────────────────────────────────────────────────────────────


def horizon_view(horizon: Horizon, default_sprints: int) -> HorizonView:
    return HorizonView(
        sprints=horizon.sprints,
        default_sprints=default_sprints,
        sprint_points=horizon.sprint_points,
        total_points=horizon.total_points,
        reserve_share=horizon.bug_reserve,
        reserve_points=horizon.reserve_points,
        feature_points=horizon.feature_points,
        next_sprint_points=horizon.next_sprint_points,
    )


def committed_points(plan: Plan) -> float:
    """The feature capacity the plan commits: Must + Should + Could."""
    return sum(f.moscow.effort for f in plan.features if f.moscow.category in COMMITTED)


def capacity_view(plan: Plan) -> CapacityView:
    committed = committed_points(plan)
    return CapacityView(
        budgets=[
            BudgetView(
                category=b.category,
                points=b.points,
                committed_cumulative=b.committed_cumulative,
                limit=b.limit,
            )
            for b in plan.budgets
        ],
        committed=committed,
        free=max(plan.horizon.feature_points - committed, 0.0),
        reserve_points=plan.horizon.reserve_points,
    )


def _generated(stored: StoredJudgment) -> GeneratedBy:
    return GeneratedBy(
        provider=stored.provider,
        model=stored.model,
        run_id=stored.run_id,
        at=stored.judged_at,
        prompts=sorted(stored.facts.prompt_versions.values()),
    )


def rationale_view(stored: StoredJudgment, now: planning.Facts) -> RationaleView | None:
    """The stored rationale, stale when a fact it was written against differs now. An on-demand one
    (« Expliquer ») was written by a call of its own: its provider, model and time are that call's
    (`rationale_by`, read from its run), never the batch's on the row."""
    judgment = stored.judgment
    if judgment.rationale is None:
        return None
    changed = list(planning.stale_facts(stored.facts, now))
    on_demand = judgment.rationale_run_id is not None and judgment.rationale_run_id != stored.run_id
    if on_demand:  # its own call, when its run was read back; never the batch's
        by = stored.rationale_by
        provider, model, at = (by.provider, by.model, by.at) if by else (None, None, None)
    else:
        provider, model, at = stored.provider, stored.model, stored.judged_at
    return RationaleView(
        text=judgment.rationale,
        cited_need_ids=list(judgment.rationale_cited_need_ids),
        cited_feedback_ids=list(judgment.rationale_cited_feedback_ids),
        stale=bool(changed),
        changed=changed,
        generated_by=GeneratedBy(
            provider=provider,
            model=model,
            run_id=judgment.rationale_run_id or stored.run_id,
            at=at,
            prompts=[stored.facts.prompt_versions.get(explain.PROMPT.name, explain.PROMPT.name)],
        ),
    )


@dataclass(frozen=True)
class Reading:
    """How the PO reads the plan: the lens, the horizon, and what only the plain reading shows."""

    lens: str | None
    horizon: Horizon
    default_sprints: int
    previous: tuple[int, dict[int, int]] | None  # the previous run's positions (plain reading only)
    waiting: Mapping[int, int]  # request id → René's proposal waiting on it
    bug_states: Mapping[int, BugState] = field(default_factory=dict)  # the bugs view's status and sheet


def feature_item(
    item: PlannedFeature,
    plan: Plan,
    inputs: PlanInputs,
    world: World,
    reading: Reading,
    capped: bool,
    rollup: planning.ThemeRollup | None,
) -> FeatureItem:
    rid, score, decision = item.request_id, item.score, item.moscow
    source, stored = inputs.sources[rid], inputs.stored[rid]
    judgment, override = stored.judgment, inputs.overrides.get(rid)
    facts_now = planning.facts_of(item, open_need_ids(source), reading.lens, plan.horizon, {})
    movement = None
    if reading.previous is not None:
        run_id, positions = reading.previous
        delta = planning.movement(positions, plan)[rid]
        movement = MovementView(previous_run_id=run_id, delta=delta)
    relayed = sorted(
        {
            n.evidence.feedback_id
            for n in source.needs
            if n.evidence.internal_author and n.evidence.feedback_id in score.feedback_ids
        }
    )
    return FeatureItem(
        position=item.position,
        rice_rank=item.rice_rank,
        request_id=rid,
        key=format_key("request", rid),
        title=source.title,
        theme_id=source.theme_id,
        matched_ref=source.backlog_ref,
        reach=ReachView(
            value=score.reach.value,
            accounts=len(score.reach.accounts),
            by_segment=score.reach.by_segment,
            weighted=score.reach.weights is not None,
            theme=None
            if rollup is None
            else ThemeRollupView(
                theme_id=rollup.theme_id,
                label=source.theme_label or format_key("theme", rollup.theme_id),
                accounts=rollup.accounts,
                request_ids=list(rollup.request_ids),
            ),
        ),
        impact=ImpactView(
            level=score.impact.level,
            value=score.impact.value,
            justification=judgment.impact_justification,
            okr=judgment.okr,
            cited_need_ids=list(judgment.cited_need_ids),
            cited_feedback_ids=list(judgment.cited_feedback_ids),
        ),
        confidence=ConfidenceView(
            value=score.confidence.value,
            level=score.confidence.level,
            accounts=score.confidence.accounts,
            channels=list(score.confidence.channels),
            volume_ok=score.confidence.volume_ok,
            channels_ok=score.confidence.channels_ok,
            agreement_ok=score.confidence.agreement_ok,
            grounding_ok=score.confidence.grounding_ok,
            pressure_cap=score.confidence.pressure_cap,
        ),
        effort=EffortView(
            points=score.effort_basis.points,
            source=score.effort_basis.source,
            tshirt=score.effort_basis.tshirt,
            story_ids=list(score.effort_basis.story_ids),
        ),
        value=score.value,
        rice=score.rice,
        quadrant=item.quadrant,
        moscow=MoscowView(
            proposed=decision.proposed,
            model_proposed=judgment.moscow_proposed,
            capped=capped,
            category=decision.category,
            reason=decision.reason,
        ),
        next_sprint=item.next_sprint,
        movement=movement,
        flags=list(score.flags),
        relayed_by_staff=relayed,
        suspicious_excluded=[x.feedback_id for x in score.excluded if x.reason == "suspicious_instruction"],
        why=explain.why_lines(item, source, plan, world),
        rationale=rationale_view(stored, facts_now),
        judged_on_current_needs=stored.fingerprint == fingerprint_of(source),
        override=override,
        waiting_proposal_id=reading.waiting.get(rid),
        generated_by=_generated(stored),
    )


def sheet_state(row: SheetRow, t: Triage, reports: Iterable[Report]) -> BugSheetState:
    """Where a bug's sheet stands: once sent and found in the mirror, its life from the item and the dates of
    the reports triage counted (a counted report after the fix reopens it). Pure."""
    counted = set(t.counted)
    life = bug_life(row.item, [r.received_at for r in reports if r.feedback_id in counted])
    return BugSheetState(
        id=row.id,
        status=row.status,
        plane_ref=row.plane_ref,
        life=None if life is None else life.stage,
        new_reports=0 if life is None else life.new_reports,
    )


def bug_item(position: int, request_id: int, inputs: PlanInputs, state: BugState | None) -> BugItem:
    """One bug's row: code's triage, the PO's severity over it, their status and the sheet's state."""
    source, code = inputs.sources[request_id], inputs.code[request_id]
    t = inputs.triages.get(
        request_id, code
    )  # a bug out of the lane: code's triage, the PO's severity laid over
    severity = inputs.decisions.overrides.get(request_id, code.severity)
    sheet = state.sheet if state is not None else None
    return BugItem(
        position=position,
        request_id=request_id,
        key=format_key("request", request_id),
        title=source.title,
        theme_id=source.theme_id,
        severity=severity,
        code_severity=code.severity,
        severity_override=inputs.decisions.overrides.get(request_id),
        status=state.status if state is not None else "to_triage",
        sheet=None if sheet is None else sheet_state(sheet, code, inputs.reports.get(request_id, [])),
        now=severity == "S1",
        blocking=t.blocking,
        large=t.large,
        account_count=t.account_count,
        accounts=t.accounts,
        last=t.last,
    )


def bugs_out(inputs: PlanInputs, states: Mapping[int, BugState]) -> list[BugItem]:
    """The bugs out of the lane (fixed in Plane and not reopened, or « ne sera pas corrigé »), in the lane's
    order (at the PO's severity, then the widest, then the oldest), numbered among themselves. Pure."""
    out = {rid: t for rid, t in inputs.code.items() if rid not in inputs.triages}
    kept = bug_lane(out, BugDecisions(overrides=inputs.decisions.overrides, out=()))
    ordered = sorted(kept.items(), key=lambda bug: sort_key(*bug))
    return [bug_item(n, rid, inputs, states.get(rid)) for n, (rid, _) in enumerate(ordered, start=1)]


def latest_run(stored: Mapping[int, StoredJudgment]) -> RunRef | None:
    """The latest run that judged anything: the newest run among the requests' latest judgments."""
    if not stored:
        return None
    newest = max(stored.values(), key=lambda s: (s.run_id, s.judged_at))
    return RunRef(
        run_id=newest.run_id, judged_at=newest.judged_at, provider=newest.provider, model=newest.model
    )


def view_of(inputs: PlanInputs, built: Built, world: World, reading: Reading) -> PlanView:
    """The `PlanView` of a built plan. Pure."""
    plan = built.plan
    rollups = planning.theme_rollups(
        {f.request_id: inputs.sources[f.request_id].theme_id for f in plan.features},
        {f.request_id: f.score.reach.accounts for f in plan.features},
    )
    features = [
        feature_item(
            f, plan, inputs, world, reading, built.capped.get(f.request_id, False), rollups.get(f.request_id)
        )
        for f in plan.features
    ]
    unscored = sorted(built.unscored.items())
    return PlanView(
        run=latest_run(inputs.stored),
        lens=reading.lens,
        horizon=horizon_view(plan.horizon, reading.default_sprints),
        capacity=capacity_view(plan),
        cut_line=plan.cut_line,
        features=features,
        bugs=[
            bug_item(b.position, b.request_id, inputs, reading.bug_states.get(b.request_id))
            for b in plan.bugs
        ],
        bugs_out=bugs_out(inputs, reading.bug_states),
        unscored=[
            NotRanked(
                request_id=rid,
                key=format_key("request", rid),
                title=inputs.sources[rid].title,
                reason=reason,
                theme_id=inputs.sources[rid].theme_id,
            )
            for rid, reason in unscored
        ],
        not_judged=sum(1 for _, reason in unscored if reason == "not_judged"),
        stale_judgments=sum(1 for f in features if not f.judged_on_current_needs),
        value_effort=None
        if plan.medians is None
        else ValueEffortView(value_median=plan.medians.value, effort_median=plan.medians.effort),
        pinned_points=plan.pinned_points,
        pinned_over_capacity=plan.pinned_over_capacity,
    )


async def plan_view(
    context: PrioritizationContext, lens: str | None = None, horizon_sprints: int | None = None
) -> PlanView:
    """`GET /prioritize`. `ValueError` on an unknown lens or a horizon out of range."""
    world = context.world
    weights, horizon = lens_weights(world, lens), horizon_of(world, horizon_sprints)
    default_sprints = world.strategy.delivery.horizon_sprints
    inputs = await read_inputs(context)
    built = build(inputs, world, horizon, weights, inputs.overrides)
    plain = lens is None and horizon.sprints == default_sprints
    reading = Reading(
        lens=lens,
        horizon=horizon,
        default_sprints=default_sprints,
        previous=await context.runs.previous_positions() if plain else None,
        waiting=await context.overrides.waiting(),
        bug_states=await context.bug_states.states(inputs.code) if context.bug_states is not None else {},
    )
    return view_of(inputs, built, world, reading)


# ── What-if (`POST /prioritize/preview`) ────────────────────────────────────────────────────────────


def move_views(moves: Iterable[Move], sources: Mapping[int, RequestSource]) -> list[MoveView]:
    return [
        MoveView(
            request_id=m.request_id,
            key=format_key("request", m.request_id),
            title=sources[m.request_id].title,
            before_position=m.before_position,
            after_position=m.after_position,
            before_category=m.before_category,
            after_category=m.after_category,
            crossed=m.crossed,
        )
        for m in moves
    ]


async def compare(
    context: PrioritizationContext,
    hypothetical: Mapping[int, Override],
    *,
    lens: str | None = None,
    horizon_sprints: int | None = None,
) -> tuple[Plan, Plan, list[MoveView]]:
    """The plan as it is (the PO's overrides, the default horizon) and as it would be (`hypothetical` laid
    over, the trial horizon), under the same lens, and the moves between them. Nothing is written."""
    world = context.world
    weights = lens_weights(world, lens)
    now, trial = horizon_of(world), horizon_of(world, horizon_sprints)
    inputs = await read_inputs(context)
    before = build(inputs, world, now, weights, inputs.overrides).plan
    after = build(inputs, world, trial, weights, {**inputs.overrides, **hypothetical}).plan
    return before, after, move_views(planning.moves(before, after), inputs.sources)


async def preview(context: PrioritizationContext, request: PreviewRequest) -> PreviewView:
    """`POST /prioritize/preview` and René's `simulate_ranking`: the moves of a what-if. Never writes. Each
    change's None fields keep the request's current value. `ValueError` on an unknown lens or a horizon out
    of range."""
    current = await context.overrides.current()
    hypothetical = {c.request_id: merged(current.get(c.request_id), c) for c in request.changes}
    world = context.world
    before, after, moves = await compare(
        context, hypothetical, lens=request.lens, horizon_sprints=request.horizon_sprints
    )
    return PreviewView(
        request=request,
        lens=request.lens,
        horizon=horizon_view(after.horizon, world.strategy.delivery.horizon_sprints),
        cut_line_before=before.cut_line,
        cut_line_after=after.cut_line,
        moves=moves,
        pinned_points=after.pinned_points,
        pinned_over_capacity=after.pinned_over_capacity,
    )
