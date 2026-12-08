"""The plan the PO reads (TV.1 V3, `app/prioritization/ranking.py`), offline: a v2 run on a scripted model and
the in-memory stores, then the plan rebuilt by code, its what-if, and what a run keeps for the next plans and
for the activity digest.

Three features, each XL (13 points) so a short horizon binds: SMS (3 accounts, Should), EXPORT (2 accounts)
and LABELS (one account once its flagged need is set aside), both weak signals the cap holds at Could; an S1
bug; a request whose only need is flagged (no need to show the model).
"""

from dataclasses import replace

import pytest

from app.domain.activity import ranking_results
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.graphs.runner import run_prioritization
from app.prioritization.overrides.model import Override
from app.prioritization.rules import plan as planning
from app.prioritization.views import ChangeInput, PreviewRequest
from tests.prioritization_fakes import MemoryJudgmentStore, MemoryOverrideStore, MemoryRunStore
from tests.prioritization_judging_fakes import INJECTION, ScriptedModel, context, need, report, request

pytestmark = pytest.mark.anyio

SMS = request(
    1,
    "Rappels par SMS",
    [need(1, 10, "A", "smb"), need(2, 11, "B", "mid", "inapp"), need(3, 12, "C", "enterprise", "comment")],
)
EXPORT = request(2, "Export comptable", [need(4, 13, "A", "smb"), need(5, 14, "D", "mid")])
LABELS = request(
    3, "Étiquettes de chantier", [need(6, 15, "E", suspicious=True, statement=INJECTION), need(7, 16, "F")]
)
FLAGGED = request(4, "Thème personnalisé", [need(8, 17, "G", suspicious=True, statement=INJECTION)])
CRASH = request(5, "Plantage à l'export", [], kind="bug")
REQUESTS = (SMS, EXPORT, LABELS, FLAGGED, CRASH)
REPORTS = {5: [report(20, "A", urgency=3), report(21, "C", "enterprise", urgency=3)]}
IMPACTS = {
    "Rappels par SMS": ("high", "XL", None),
    "Export comptable": ("medium", "XL", None),
    "Étiquettes de chantier": ("low", "XL", None),
}


def setup(*requests: object, overrides: MemoryOverrideStore | None = None) -> PrioritizationContext:
    chosen = requests or REQUESTS
    return context(
        chosen,  # type: ignore[arg-type]
        ScriptedModel(impacts=IMPACTS),  # type: ignore[arg-type]
        reports=REPORTS,
        judgments=MemoryJudgmentStore(),
        overrides=overrides or MemoryOverrideStore(),
        runs=MemoryRunStore(),
    )


def order(view: object) -> list[int]:
    return [f.request_id for f in view.features]  # type: ignore[attr-defined]


# ── Before and after a run ──────────────────────────────────────────────────────────────────────────


async def test_before_any_run_the_plan_lists_the_bugs_and_says_what_waits_for_judging() -> None:
    view = await ranking.plan_view(setup())
    assert view.run is None and view.features == [] and view.value_effort is None
    assert [(b.request_id, b.severity, b.now) for b in view.bugs] == [(5, "S1", True)]
    assert {(u.request_id, u.reason) for u in view.unscored} == {
        (1, "not_judged"),
        (2, "not_judged"),
        (3, "not_judged"),
        (4, "no_scorable_evidence"),
    }
    assert view.not_judged == 3 and view.stale_judgments == 0
    assert (view.horizon.sprints, view.horizon.feature_points, view.horizon.reserve_points) == (3, 96, 24)


async def test_the_plan_read_is_the_plan_the_run_saved() -> None:
    """One rule, one place: the run's steps and the read side build the plan with the same functions."""
    ctx = setup()
    summary = await run_prioritization(ctx)
    view = await ranking.plan_view(ctx)
    stats = ctx.runs.stats[1]  # type: ignore[attr-defined]

    assert stats["positions"] == {str(f.request_id): f.position for f in view.features}
    assert summary.top == order(view)[:3] == [1, 2, 3]
    assert [f.moscow.category for f in view.features] == ["should", "could", "could"]
    assert [f.moscow.capped for f in view.features] == [False, True, True]  # weak signals: capped by code
    assert summary.capacity == 96 and summary.committed == 39 == view.capacity.committed
    assert view.capacity.free == 57 and view.cut_line == 2  # 26 of the next sprint's 32 points
    assert view.run is not None and view.run.run_id == 1


async def test_a_feature_carries_its_judgment_its_factors_and_why_it_sits_there() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    sms = (await ranking.plan_view(ctx)).features[0]

    assert (sms.key, sms.title, sms.position, sms.rice_rank) == ("REQ-1", "Rappels par SMS", 1, 1)
    assert (sms.reach.accounts, sms.reach.weighted, sms.impact.level) == (3, False, "high")
    assert sms.impact.cited_need_ids and sms.impact.justification
    assert (sms.effort.points, sms.effort.source, sms.effort.tshirt) == (13, "rene", "XL")
    assert sms.why.carries and sms.why.holds_back
    assert sms.rationale is not None and not sms.rationale.stale
    assert sms.judged_on_current_needs and sms.next_sprint and sms.movement is None  # one run: no move
    assert sms.generated_by is not None and sms.generated_by.run_id == 1
    labels = (await ranking.plan_view(ctx)).features[2]
    assert labels.suspicious_excluded == ["15"]  # signal #7: listed, never scored


async def test_a_new_need_makes_the_judgment_and_its_rationale_stale() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    grown = SMS.model_copy(update={"needs": (*SMS.needs, need(9, 18, "H", "mid"))})
    ctx.evidence.requests[0] = grown  # type: ignore[attr-defined]
    sms = (await ranking.plan_view(ctx)).features[0]

    assert not sms.judged_on_current_needs
    assert sms.rationale is not None and sms.rationale.stale
    assert {"need_ids", "account_ids", "reach"} <= set(sms.rationale.changed)
    assert (await ranking.plan_view(ctx)).stale_judgments == 1


# ── Overrides, proposals, movement ──────────────────────────────────────────────────────────────────


async def test_the_pos_override_moves_the_plan_and_shows_with_rene_s_waiting_proposal() -> None:
    overrides = MemoryOverrideStore(states={3: Override(impact_level="massive", effort_points=2)})
    overrides.waiting_ids[2] = 7
    ctx = setup(overrides=overrides)
    await run_prioritization(ctx)
    view = await ranking.plan_view(ctx)
    labels = next(f for f in view.features if f.request_id == 3)

    assert labels.override == Override(impact_level="massive", effort_points=2)
    assert (labels.effort.points, labels.effort.source, labels.impact.level) == (2, "po", "massive")
    assert labels.rice_rank == 1
    assert next(f for f in view.features if f.request_id == 2).waiting_proposal_id == 7


async def test_movement_is_since_the_previous_run_and_only_on_the_plain_plan() -> None:
    overrides = MemoryOverrideStore()
    ctx = setup(overrides=overrides)
    await run_prioritization(ctx)
    overrides.states[3] = Override(impact_level="massive", effort_points=2)
    await run_prioritization(ctx)  # judges nothing again, ranks the PO's override
    view = await ranking.plan_view(ctx)

    moved = {f.request_id: f.movement for f in view.features}
    assert all(m is not None and m.previous_run_id == 1 for m in moved.values())
    assert moved[3] is not None and moved[3].delta is not None and moved[3].delta > 0  # up since RUN-1
    assert ctx.runs.stats[2]["judged"] == 0  # type: ignore[attr-defined]
    lensed = await ranking.plan_view(ctx, lens="croissance_enterprise")
    assert all(f.movement is None for f in lensed.features)  # a lens's reordering is not a move
    assert all(f.reach.weighted for f in lensed.features)


async def test_a_lens_or_a_horizon_out_of_range_is_refused() -> None:
    ctx = setup()
    with pytest.raises(ValueError, match="unknown lens"):
        await ranking.plan_view(ctx, lens="nope")
    with pytest.raises(ValueError, match="1 to 12"):
        await ranking.plan_view(ctx, horizon_sprints=13)


async def test_a_trial_horizon_is_read_not_saved() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    short = await ranking.plan_view(ctx, horizon_sprints=1)
    assert (short.horizon.sprints, short.horizon.default_sprints, short.horizon.feature_points) == (1, 3, 32)
    assert [f.moscow.category for f in short.features] == ["should", "could", "wont"]  # 32 points
    assert (await ranking.plan_view(ctx)).horizon.sprints == 3


# ── What-if ─────────────────────────────────────────────────────────────────────────────────────────


async def test_a_preview_answers_the_moves_and_writes_nothing() -> None:
    overrides = MemoryOverrideStore()
    ctx = setup(overrides=overrides)
    await run_prioritization(ctx)
    rows = list(ctx.judgments.rows)  # type: ignore[attr-defined]
    change = ChangeInput(request_id=3, impact_level="massive", effort_points=2)
    seen = await ranking.preview(ctx, PreviewRequest(changes=[change]))

    assert seen.moves and seen.moves[0].request_id == 3 and seen.moves[0].key == "REQ-3"
    assert (seen.moves[0].before_position, seen.moves[0].after_position) == (3, 2)  # first of the Coulds
    assert seen.moves[0].crossed == "into_next_sprint" and seen.cut_line_after == 3  # 13 + 2 + 13 points
    assert ctx.judgments.rows == rows and overrides.states == {}  # type: ignore[attr-defined]
    assert (await ranking.preview(ctx, PreviewRequest())).moves == []


async def test_a_preview_carries_the_what_if_it_answers() -> None:
    """René's simulation opens on the screen with the very request he ran (TU.12, « Voir sur le plan »)."""
    ctx = setup()
    await run_prioritization(ctx)
    asked = PreviewRequest(lens=None, horizon_sprints=2, changes=[ChangeInput(request_id=3, moscow="must")])
    seen = await ranking.preview(ctx, asked)
    assert seen.request == asked
    assert seen.model_dump(mode="json")["request"]["changes"][0] == {
        "request_id": 3,
        "impact_level": None,
        "effort_points": None,
        "moscow": "must",
        "sprint": None,
    }


async def test_a_horizon_alone_previews_the_moves_of_the_longer_or_shorter_span() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    seen = await ranking.preview(ctx, PreviewRequest(horizon_sprints=1))
    assert seen.horizon.sprints == 1 and seen.cut_line_before == 2
    assert [(m.request_id, m.before_category, m.after_category) for m in seen.moves] == [(3, "could", "wont")]


async def test_a_change_keeps_the_fields_it_does_not_name() -> None:
    overrides = MemoryOverrideStore(states={2: Override(effort_points=3, note="vu avec l'équipe")})
    ctx = setup(overrides=overrides)
    await run_prioritization(ctx)
    merged = ranking.merged(overrides.states[2], ChangeInput(request_id=2, moscow="must"))
    assert merged == Override(effort_points=3, moscow="must", note="vu avec l'équipe")
    plan = await ranking.current_plan(ctx, hypothetical={2: merged})
    assert next(f for f in plan.features if f.request_id == 2).moscow.category == "must"


# ── The PO's sprint pins (ADR-092) ──────────────────────────────────────────────────────────────────


async def test_a_pin_moves_the_sprint_line_never_the_category() -> None:
    """Plan order SMS, EXPORT, LABELS (13 points each): the first two fill the 32-point sprint. LABELS pinned
    in goes first; code fills the 19 points left with SMS; EXPORT drops below the line."""
    ctx = setup(overrides=MemoryOverrideStore(states={3: Override(sprint="in")}))
    await run_prioritization(ctx)
    view = await ranking.plan_view(ctx)

    assert [(f.request_id, f.next_sprint, f.moscow.category) for f in view.features] == [
        (3, True, "could"),
        (1, True, "should"),
        (2, False, "could"),
    ]
    labels = view.features[0]
    assert labels.override == Override(sprint="in") and labels.position == 1
    assert "Mise dans le prochain sprint par la PO" in labels.why.placement
    assert (view.cut_line, view.pinned_points, view.pinned_over_capacity) == (2, 13, False)


async def test_a_pinned_out_feature_stays_below_the_line() -> None:
    ctx = setup(overrides=MemoryOverrideStore(states={1: Override(sprint="out")}))
    await run_prioritization(ctx)
    view = await ranking.plan_view(ctx)

    assert [(f.request_id, f.next_sprint) for f in view.features] == [(2, True), (3, True), (1, False)]
    assert "Pas ce sprint : choix de la PO" in view.features[2].why.placement


async def test_pins_over_the_sprint_s_points_all_hold_and_the_plan_says_so() -> None:
    pins = {rid: Override(sprint="in") for rid in (1, 2, 3)}
    ctx = setup(overrides=MemoryOverrideStore(states=pins))
    await run_prioritization(ctx)
    view = await ranking.plan_view(ctx)

    assert all(f.next_sprint for f in view.features) and view.cut_line == 3
    assert (view.pinned_points, view.horizon.next_sprint_points, view.pinned_over_capacity) == (39, 32, True)


async def test_a_pin_is_tried_without_saving_and_none_takes_it_away() -> None:
    overrides = MemoryOverrideStore()
    ctx = setup(overrides=overrides)
    await run_prioritization(ctx)
    seen = await ranking.preview(ctx, PreviewRequest(changes=[ChangeInput(request_id=3, sprint="in")]))

    assert {m.request_id: m.crossed for m in seen.moves if m.crossed} == {
        3: "into_next_sprint",
        2: "out_of_next_sprint",
    }
    assert (seen.pinned_points, seen.pinned_over_capacity) == (13, False)
    assert overrides.states == {}  # nothing written

    pinned = Override(effort_points=5, sprint="in")
    assert ranking.merged(pinned, ChangeInput(request_id=3, sprint="none")) == Override(effort_points=5)
    assert ranking.merged(pinned, ChangeInput(request_id=3, moscow="must")).sprint == "in"  # kept


# ── What a run keeps for the digest ─────────────────────────────────────────────────────────────────


async def test_the_activity_digest_reads_a_v2_runs_summary() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    lines = ranking_results(ctx.runs.stats[1], [])  # type: ignore[attr-defined]
    assert lines == [
        "3 demandes classées",
        "Must 0, Should 1, Could 2, Won't 0",
        "1 bug trié par gravité",
        "en tête REQ-1, REQ-2, REQ-3",
        "1 demande sans score",
        "39 points engagés sur 96 de capacité",
        "3 demandes évaluées, 0 évaluation reprise",
    ]


async def test_a_stopped_run_keeps_its_plan_positions_for_the_next_movement() -> None:
    ctx = setup()
    await run_prioritization(ctx)
    stopped = replace(ctx, router=context(REQUESTS, ScriptedModel(unreachable_after={})).router)
    await run_prioritization(stopped, rejudge_all=True)
    assert set(ctx.runs.stats[2]["positions"]) == {"1", "2", "3"}  # type: ignore[attr-defined]
    previous = await ctx.runs.previous_positions()
    assert previous == (1, {1: 1, 2: 2, 3: 3})
    assert planning.movement(previous[1], await ranking.current_plan(ctx)) is not None
