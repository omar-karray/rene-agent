"""The plan (owner decision 2; review D1, D2, D4, D6, D10): two lanes in one order over the horizon, the cut
line, the fingerprint, the facts and their staleness, the what-if moves, movement and the theme roll-up.
Pure code (hard rule 1)."""

from datetime import UTC, datetime

import pytest

from app.prioritization.rules.capacity import Horizon
from app.prioritization.rules.factors import RequestScore
from app.prioritization.rules.plan import (
    FINGERPRINT_CHARS,
    Facts,
    Move,
    Plan,
    SprintPin,
    facts_of,
    fingerprint,
    movement,
    moves,
    sprint_line,
    stale_facts,
    theme_rollups,
)
from app.prioritization.rules.scoring import MoSCoW
from app.prioritization.rules.triage import Report, Triage, TriageRules, triage
from tests.prioritization.support.samples import HORIZON, plan_of, scored

NOW = datetime(2026, 12, 10, 18, 0, tzinfo=UTC)
ONE_SPRINT = Horizon(sprints=1, sprint_points=40, bug_reserve=0.2)  # 32 feature points, as v1 planned


def four() -> list[RequestScore]:
    """RICE order 1, 2, 3, 4; proposed ceilings Could, Should, Must, Must (`CEILINGS`)."""
    return [
        scored(1, accounts=6, level="high", tshirt="M"),  # RICE 6 x 2 x 1 / 5 = 2.4
        scored(2, accounts=3, level="medium", tshirt="S"),  # 3 / 2 = 1.5
        scored(3, accounts=4, level="medium", tshirt="M"),  # 4 / 5 = 0.8
        scored(4, accounts=3, level="low", points=21),  # 1.5 / 21 ≈ 0.07, the PO's 21 points
    ]


CEILINGS: dict[str, MoSCoW] = {"1": "could", "2": "should", "3": "must", "4": "must"}


def order(plan: Plan) -> list[tuple[int, int, MoSCoW, bool]]:
    return [(f.request_id, f.rice_rank, f.moscow.category, f.next_sprint) for f in plan.features]


# ── The two lanes as one plan ───────────────────────────────────────────────────────────────────────


def test_features_follow_their_category_then_rice_with_the_rice_rank_kept() -> None:
    plan = plan_of(four(), CEILINGS)

    assert order(plan) == [
        (3, 3, "must", True),
        (4, 4, "must", True),
        (2, 2, "should", True),
        (1, 1, "could", False),  # 5 + 21 + 2 = 28, then 33 > 32: below the cut line
    ]
    assert [f.position for f in plan.features] == [1, 2, 3, 4]
    assert plan.cut_line == 3


def test_three_sprints_keep_the_top_rice_request_that_one_sprint_set_aside() -> None:
    """Review §3: v1's one-sprint timebox made the best RICE Won't; the horizon fixes it, not the rule."""
    one = plan_of(four(), CEILINGS, horizon=ONE_SPRINT)
    three = plan_of(four(), CEILINGS)

    assert {f.request_id: f.moscow.category for f in one.features}[1] == "wont"
    assert {f.request_id: f.moscow.category for f in three.features}[1] == "could"
    assert order(one)[-1] == (1, 1, "wont", False)  # Won't sits last, never above the line


def test_no_ceiling_is_must_and_the_cap_is_reported() -> None:
    plan = plan_of(four(), {"1": "could"}, capped={"1": True})

    capped = {f.request_id: (f.moscow.proposed, f.ceiling_capped) for f in plan.features}
    assert capped == {1: ("could", True), 2: ("must", False), 3: ("must", False), 4: ("must", False)}


def test_budgets_and_medians_read_the_feature_capacity() -> None:
    plan = plan_of(four(), CEILINGS)

    assert [(b.category, b.points, round(b.limit, 6)) for b in plan.budgets] == [
        ("must", 26, 57.6),  # 60 % of 96 feature points
        ("should", 2, 76.8),
        ("could", 5, 96),
    ]
    assert plan.medians is not None and plan.medians.effort == 5
    assert plan.horizon == HORIZON


def test_the_plan_does_not_depend_on_the_input_order() -> None:
    assert plan_of(four(), CEILINGS) == plan_of(list(reversed(four())), CEILINGS)


def test_an_empty_plan_has_no_line_and_no_medians() -> None:
    plan = plan_of([])

    assert (plan.features, plan.bugs, plan.cut_line, plan.medians) == ((), (), 0, None)


def test_a_request_scored_twice_is_refused() -> None:
    with pytest.raises(ValueError, match="duplicate candidate id 1"):
        plan_of([scored(1), scored(1)])


# ── The PO's sprint pins (ADR-092) ──────────────────────────────────────────────────────────────────


def test_a_pinned_in_feature_goes_above_the_line_first_and_code_fills_the_room_left() -> None:
    """Request 1 (Could, 5 points) pinned in: 27 points left; 3 (5) and 4 (21) fit, then 2 (2) does not."""
    plan = plan_of(four(), CEILINGS, pins={"1": "in"})

    assert order(plan) == [
        (1, 1, "could", True),  # its category stays: pins act on the line only
        (3, 3, "must", True),
        (4, 4, "must", True),
        (2, 2, "should", False),  # 5 + 5 + 21 = 31, then 33 > 32
    ]
    assert [f.position for f in plan.features] == [1, 2, 3, 4]
    assert [f.sprint_pin for f in plan.features] == ["in", None, None, None]
    assert (plan.cut_line, plan.pinned_points, plan.pinned_over_capacity) == (3, 5, False)


def test_a_pinned_out_feature_is_skipped_by_the_fill_and_never_sits_above_the_line() -> None:
    """Request 4 (Must, 21 points) pinned out: the fill takes 3, skips 4, then 2 and 1 fit (12 points)."""
    plan = plan_of(four(), CEILINGS, pins={"4": "out"})

    assert order(plan) == [
        (3, 3, "must", True),
        (2, 2, "should", True),
        (1, 1, "could", True),
        (4, 4, "must", False),  # below the line, in plan order among the rest
    ]
    assert plan.cut_line == 3 and plan.pinned_points == 0


def test_the_line_is_a_prefix_pinned_in_then_the_fill_then_the_rest_in_plan_order() -> None:
    """Pinned in: 1 and 2 (plan order: 2 is a Should, 1 a Could); pinned out: 3, the first Must. The fill
    skips 3 and takes 4 (21 points of the 25 left); 3 follows, below the line."""
    plan = plan_of(four(), CEILINGS, pins={"1": "in", "2": "in", "3": "out"})

    assert [(f.request_id, f.next_sprint) for f in plan.features] == [
        (2, True),
        (1, True),
        (4, True),
        (3, False),
    ]
    assert plan.cut_line == 3 and plan.pinned_points == 7
    assert all(f.next_sprint for f in plan.features[: plan.cut_line])
    assert not any(f.next_sprint for f in plan.features[plan.cut_line :])


def test_pinned_in_points_over_the_sprint_are_all_kept_above_the_line_and_said() -> None:
    """21 + 30 = 51 pinned points for a 32-point sprint: both stay above the line, code fills nothing."""
    scores = [*four(), scored(5, accounts=3, level="low", points=30)]
    plan = plan_of(scores, {**CEILINGS, "5": "could"}, pins={"4": "in", "5": "in"})

    assert [(f.request_id, f.next_sprint) for f in plan.features][:2] == [(4, True), (5, True)]
    assert plan.cut_line == 2
    assert (plan.pinned_points, plan.pinned_over_capacity) == (51, True)


def test_a_pinned_in_wont_keeps_its_category_above_the_line() -> None:
    """One sprint: the capacity rule puts request 1 in Won't; pinned in, it sits above the line as a Won't."""
    plain = plan_of(four(), CEILINGS, horizon=ONE_SPRINT)
    pinned = plan_of(four(), CEILINGS, horizon=ONE_SPRINT, pins={"1": "in"})

    assert {f.request_id: f.moscow.category for f in pinned.features} == {
        f.request_id: f.moscow.category for f in plain.features
    }
    assert pinned.features[0].request_id == 1 and pinned.features[0].moscow.category == "wont"
    assert pinned.features[0].next_sprint
    assert pinned.budgets == plain.budgets  # MoSCoW over the horizon is the same


def test_pins_on_requests_not_ranked_change_nothing_and_no_pin_is_today_s_line() -> None:
    assert plan_of(four(), CEILINGS, pins={"9": "in", "8": "out"}) == plan_of(four(), CEILINGS)
    assert plan_of(four(), CEILINGS, pins={}).cut_line == 3  # `cut_line` on the plan order


def test_a_pinned_plan_does_not_depend_on_the_input_order() -> None:
    pins: dict[str, SprintPin] = {"1": "in", "3": "out"}
    assert plan_of(four(), CEILINGS, pins=pins) == plan_of(list(reversed(four())), CEILINGS, pins=pins)


def test_pinning_a_feature_in_moves_it_across_the_line_and_pushes_the_last_one_out() -> None:
    before = plan_of(four(), CEILINGS)
    after = plan_of(four(), CEILINGS, pins={"1": "in"})

    crossed = {m.request_id: m.crossed for m in moves(before, after) if m.crossed}
    assert crossed == {1: "into_next_sprint", 2: "out_of_next_sprint"}


def test_sprint_line_reads_rows_in_plan_order() -> None:
    line = sprint_line([(10, "must", None), (30, "must", "out"), (20, "should", None), (5, "wont", "in")], 32)

    assert (line.order, line.cut, line.pinned_points) == ((3, 0, 1, 2), 2, 5)  # 5 + 10, then 20 > 17


def report(feedback_id: int, account: str, *, segment: str = "smb", urgency: int = 3) -> Report:
    return Report(
        feedback_id=feedback_id,
        kind="bug",
        account_id=account,
        segment=segment,  # type: ignore[arg-type]
        urgency=urgency,
        received_at=NOW,
        suspicious=False,
    )


TRIAGE = TriageRules(blocking_accounts=2, large_accounts=5)


def bug(*reports: Report) -> Triage:
    return triage(reports, TRIAGE, NOW)


def test_bugs_go_by_severity_inside_the_reserve_and_s1_is_now() -> None:
    bugs = {
        20: bug(report(1, "ACC-01", urgency=1)),  # S3
        21: bug(report(2, "ACC-02"), report(3, "ACC-03", segment="enterprise")),  # S1: blocking and large
        22: bug(report(4, "ACC-04"), report(5, "ACC-05")),  # S2: blocking only
        23: bug(report(6, "ACC-06"), report(7, "ACC-07")),  # S2, a later request
    }

    plan = plan_of(four(), CEILINGS, bugs=bugs)

    assert [(b.request_id, b.position, b.severity, b.now) for b in plan.bugs] == [
        (21, 1, "S1", True),
        (22, 2, "S2", False),
        (23, 3, "S2", False),
        (20, 4, "S3", False),
    ]
    assert plan.cut_line == 3  # bugs never take feature capacity


def test_a_bug_is_never_in_rice() -> None:
    with pytest.raises(ValueError, match="request 2 is a bug"):
        plan_of(four(), bugs={2: bug(report(1, "ACC-01"))})


# ── Fingerprint (D4) ────────────────────────────────────────────────────────────────────────────────


def test_the_same_request_with_the_same_needs_has_the_same_fingerprint() -> None:
    first = fingerprint("Export Gantt en PDF", "Exporter le planning.", [12, 3, 7])

    assert first == fingerprint("Export Gantt en PDF", "Exporter le planning.", [7, 12, 3, 3])
    assert len(first) == FINGERPRINT_CHARS and int(first, 16) >= 0


@pytest.mark.parametrize(
    ("title", "description", "need_ids"),
    [
        ("Export Gantt en PDF ", "Exporter le planning.", [3, 7, 12]),
        ("Export Gantt en PDF", "Exporter le planning en A3.", [3, 7, 12]),
        ("Export Gantt en PDF", "Exporter le planning.", [3, 7, 12, 15]),
        ("Export Gantt en PDF", "Exporter le planning.", [3, 7]),
    ],
)
def test_a_new_title_description_or_need_changes_the_fingerprint(
    title: str, description: str, need_ids: list[int]
) -> None:
    assert fingerprint(title, description, need_ids) != fingerprint(
        "Export Gantt en PDF", "Exporter le planning.", [3, 7, 12]
    )


def test_fields_cannot_bleed_into_each_other() -> None:
    assert fingerprint("a", "bc", []) != fingerprint("ab", "c", [])


# ── Facts and staleness (D6) ────────────────────────────────────────────────────────────────────────


def facts_now(
    plan: Plan, request_id: int, *, lens: str | None = None, need_ids: tuple[int, ...] = (1, 2)
) -> Facts:
    item = next(f for f in plan.features if f.request_id == request_id)
    return facts_of(item, need_ids, lens, plan.horizon, {"explain_ranks": "v3"})


def test_a_judgment_keeps_the_facts_it_was_written_against() -> None:
    plan = plan_of(four(), CEILINGS)

    facts = facts_now(plan, 2, need_ids=(9, 2, 2))

    assert facts.need_ids == (2, 9)
    assert facts.account_ids == ("ACC-200", "ACC-201", "ACC-202")
    assert (facts.reach, facts.confidence, facts.rice) == (3, 1.0, 1.5)
    assert (facts.rice_rank, facts.position, facts.category, facts.lens) == (2, 3, "should", None)
    assert (facts.horizon_points, facts.prompt_versions) == (96, {"explain_ranks": "v3"})


def test_the_same_plan_leaves_a_rationale_fresh() -> None:
    plan = plan_of(four(), CEILINGS)

    assert stale_facts(facts_now(plan, 1), facts_now(plan, 1)) == ()


def test_a_rationale_goes_stale_when_reach_confidence_or_rice_move_even_at_the_same_rank() -> None:
    """Review finding 5: v1 kept a « 18 comptes, RICE 7,2 » text fresh while the evidence grew."""
    before = plan_of(four(), CEILINGS)
    grown = [scored(1, accounts=7, level="high", tshirt="M"), *four()[1:]]

    changed = stale_facts(facts_now(before, 1), facts_now(plan_of(grown, CEILINGS), 1))

    assert changed == ("account_ids", "reach", "rice")


def test_the_lens_the_horizon_and_the_needs_make_it_stale_in_fact_order() -> None:
    plan = plan_of(four(), CEILINGS)
    wider = plan_of(four(), CEILINGS, horizon=Horizon(sprints=6, sprint_points=40, bug_reserve=0.2))

    changed = stale_facts(facts_now(plan, 1), facts_now(wider, 1, lens="growth", need_ids=(1, 2, 3)))

    assert changed == ("need_ids", "lens", "horizon_points")


def test_float_noise_and_a_new_prompt_never_make_a_text_stale() -> None:
    written = facts_now(plan_of(four(), CEILINGS), 1)
    now = written.model_copy(
        update={"rice": written.rice + 1e-12, "prompt_versions": {"explain_ranks": "v4"}}
    )

    assert stale_facts(written, now) == ()


def test_a_new_rank_or_category_makes_it_stale() -> None:
    written = facts_now(plan_of(four(), CEILINGS), 1)
    now = written.model_copy(update={"rice_rank": 2, "position": 1, "category": "must"})

    assert stale_facts(written, now) == ("rice_rank", "position", "category")


# ── What-if (D10) and movement ──────────────────────────────────────────────────────────────────────


def test_the_same_plan_moves_nothing() -> None:
    assert moves(plan_of(four(), CEILINGS), plan_of(four(), CEILINGS)) == ()


def test_raising_a_ceiling_moves_the_features_it_passes_and_says_who_crossed_the_line() -> None:
    before = plan_of(four(), CEILINGS)
    after = plan_of(four(), {**CEILINGS, "1": "must"})  # the PO's what-if: request 1 as a Must

    assert moves(before, after) == (
        Move(
            request_id=1,
            before_position=4,
            after_position=1,
            before_category="could",
            after_category="must",
            crossed="into_next_sprint",
        ),
        Move(
            request_id=3, before_position=1, after_position=2, before_category="must", after_category="must"
        ),
        Move(
            request_id=4, before_position=2, after_position=3, before_category="must", after_category="must"
        ),
        Move(
            request_id=2,
            before_position=3,
            after_position=4,
            before_category="should",
            after_category="should",
            crossed="out_of_next_sprint",
        ),
    )


def test_a_wider_horizon_can_move_the_cut_line_without_moving_a_position() -> None:
    before = plan_of(four(), CEILINGS)
    after = plan_of(four(), CEILINGS, horizon=Horizon(sprints=3, sprint_points=50, bug_reserve=0.2))

    assert moves(before, after) == (
        Move(
            request_id=1,
            before_position=4,
            after_position=4,
            before_category="could",
            after_category="could",
            crossed="into_next_sprint",
        ),
    )


def test_features_that_enter_or_leave_the_plan_are_moves() -> None:
    before = plan_of(four()[:3], CEILINGS)  # request 4 not ranked yet
    after = plan_of([four()[0], *four()[2:]], CEILINGS)  # request 2 gone; request 1 stays third, 31 points in

    assert moves(before, after) == (
        Move(
            request_id=4,
            before_position=None,
            after_position=2,
            before_category=None,
            after_category="must",
            crossed="into_next_sprint",
        ),
        Move(
            request_id=2,
            before_position=2,
            after_position=None,
            before_category="should",
            after_category=None,
            crossed="out_of_next_sprint",
        ),
    )


def test_a_feature_below_the_line_that_leaves_crosses_nothing() -> None:
    before = plan_of(four(), CEILINGS)  # request 1 below the line
    after = plan_of(four()[1:], CEILINGS)

    assert moves(before, after)[-1] == Move(
        request_id=1, before_position=4, after_position=None, before_category="could", after_category=None
    )


def test_movement_counts_positions_up_since_the_previous_run() -> None:
    plan = plan_of(four(), CEILINGS)  # positions: 3 → 1, 4 → 2, 2 → 3, 1 → 4

    assert movement({3: 4, 4: 2, 1: 1}, plan) == {3: 3, 4: 0, 2: None, 1: -3}


# ── Theme roll-up (decision 8) ──────────────────────────────────────────────────────────────────────


def test_a_theme_rollup_counts_its_distinct_accounts_and_names_the_siblings() -> None:
    rollups = theme_rollups(
        {1: 10, 2: 10, 3: 10, 4: None, 5: 11},
        {1: ["ACC-01", "ACC-02"], 2: ["ACC-02", "ACC-03"], 4: ["ACC-09"], 5: ["ACC-05"]},
    )

    assert set(rollups) == {1, 2, 3, 5}  # no theme, no roll-up
    assert (rollups[1].theme_id, rollups[1].accounts, rollups[1].request_ids) == (10, 3, (2, 3))
    assert rollups[3].request_ids == (1, 2)  # a request with no scored account adds none
    assert (rollups[5].accounts, rollups[5].request_ids) == (1, ())
