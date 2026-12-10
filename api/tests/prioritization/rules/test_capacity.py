"""The capacity a plan fills (owner decisions 1 and 3): the horizon's arithmetic, the PO's trial span, the
weak-signal ceiling cap read from the rules, and the next-sprint cut line. Pure code (hard rule 1)."""

import pytest
from pydantic import ValidationError

from app.prioritization.rules.capacity import MAX_SPRINTS, CeilingCap, Horizon, cap_ceiling, cut_line, horizon
from app.prioritization.rules.scoring import Flag, MoSCoW
from app.seed.world import check_integrity, load_world
from tests.prioritization.support.samples import RULES

CAP = RULES.ceiling_cap

# ── Horizon ─────────────────────────────────────────────────────────────────────────────────────────


def test_three_sprints_of_forty_points_keep_a_fifth_for_bugs() -> None:
    h = horizon(40, 3, 0.2)

    assert (h.sprints, h.total_points, h.reserve_points, h.feature_points) == (3, 120, 24, 96)
    assert h.next_sprint_points == 32  # one sprint's feature share: the cut line's budget


def test_no_reserve_gives_every_point_to_features() -> None:
    h = Horizon(sprints=2, sprint_points=40, bug_reserve=0)

    assert (h.total_points, h.reserve_points, h.feature_points, h.next_sprint_points) == (80, 0, 80, 40)


@pytest.mark.parametrize("sprints", [1, 6, MAX_SPRINTS])
def test_the_po_may_try_another_span_and_keeps_the_sprint_and_the_reserve(sprints: int) -> None:
    h = horizon(40, 3, 0.2, sprints=sprints)

    assert (h.sprints, h.sprint_points, h.bug_reserve) == (sprints, 40, 0.2)
    assert h.feature_points == pytest.approx(sprints * 32)


@pytest.mark.parametrize("sprints", [0, -1, MAX_SPRINTS + 1])
def test_a_trial_span_outside_one_to_twelve_sprints_is_refused(sprints: int) -> None:
    with pytest.raises(ValueError, match="1 to 12 sprints"):
        horizon(40, 3, 0.2, sprints=sprints)


@pytest.mark.parametrize(
    "fields",
    [
        {"sprints": 0, "sprint_points": 40, "bug_reserve": 0.2},
        {"sprints": 3, "sprint_points": 0, "bug_reserve": 0.2},
        {"sprints": 3, "sprint_points": 40, "bug_reserve": 1},
        {"sprints": 3, "sprint_points": 40, "bug_reserve": -0.1},
    ],
)
def test_a_horizon_needs_a_sprint_points_and_a_reserve_below_the_whole(fields: dict[str, float]) -> None:
    with pytest.raises(ValidationError):
        Horizon.model_validate(fields)


def test_the_canon_horizon_is_three_sprints_with_a_fifth_reserved() -> None:
    delivery = load_world().strategy.delivery
    h = horizon(delivery.sprint_capacity_points, delivery.horizon_sprints, delivery.bug_reserve)

    assert (h.total_points, h.feature_points, h.next_sprint_points) == (120, 96, 32)


# ── Ceiling cap (decision 3) ────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("flag", ["single_account_pressure", "weak_signal"])
@pytest.mark.parametrize("proposed", ["must", "should"])
def test_one_account_or_little_evidence_caps_a_proposed_ceiling_at_could(
    flag: Flag, proposed: MoSCoW
) -> None:
    assert cap_ceiling(proposed, [flag], CAP) == ("could", True)


@pytest.mark.parametrize("proposed", ["could", "wont"])
def test_a_ceiling_at_or_below_the_cap_is_kept(proposed: MoSCoW) -> None:
    assert cap_ceiling(proposed, ["single_account_pressure", "weak_signal"], CAP) == (proposed, False)


def test_a_request_without_a_capping_flag_keeps_its_ceiling() -> None:
    assert cap_ceiling("must", [], CAP) == ("must", False)
    assert cap_ceiling("must", ["suspicious_evidence_excluded"], CAP) == ("must", False)


def test_the_cap_and_its_flags_are_the_rules() -> None:
    strict = CeilingCap(flags=("suspicious_evidence_excluded",), cap="should")

    assert cap_ceiling("must", ["suspicious_evidence_excluded"], strict) == ("should", True)
    assert cap_ceiling("must", ["weak_signal"], strict) == ("must", False)


def test_a_cap_names_at_least_one_known_flag() -> None:
    with pytest.raises(ValidationError):
        CeilingCap(flags=(), cap="could")
    with pytest.raises(ValidationError):
        CeilingCap.model_validate({"flags": ["loud_customer"], "cap": "could"})


def test_the_canon_caps_one_account_and_weak_signals_at_could() -> None:
    cap = load_world().strategy.scoring.ceiling_cap

    assert (set(cap.flags), cap.cap) == ({"single_account_pressure", "weak_signal"}, "could")


@pytest.mark.parametrize(
    ("cap", "flags", "error"),
    [
        ("must", ("weak_signal",), "ceiling_cap must must be one of ['could', 'should']"),
        ("wont", ("weak_signal",), "ceiling_cap wont must be one of ['could', 'should']"),
        ("could", ("weak_signal", "weak_signal"), "ceiling_cap lists a flag twice"),
    ],
)
def test_the_canon_check_refuses_a_cap_that_lowers_nothing_or_drops_a_request(
    cap: MoSCoW, flags: tuple[Flag, ...], error: str
) -> None:
    world = load_world()
    scoring = world.strategy.scoring.model_copy(update={"ceiling_cap": CeilingCap(flags=flags, cap=cap)})
    strategy = world.strategy.model_copy(update={"scoring": scoring})

    assert any(error in e for e in check_integrity(world.model_copy(update={"strategy": strategy})))


# ── Cut line ────────────────────────────────────────────────────────────────────────────────────────


def test_the_cut_line_takes_the_top_of_the_plan_while_it_fits_one_sprint() -> None:
    assert cut_line([(8, "must"), (13, "must"), (8, "should"), (5, "could")], 32) == 3  # 29, then 34 > 32


def test_the_first_feature_that_does_not_fit_ends_the_line_even_if_a_smaller_one_follows() -> None:
    assert cut_line([(21, "must"), (13, "must"), (1, "should")], 32) == 1


def test_a_feature_that_fills_the_budget_exactly_is_above_the_line() -> None:
    assert cut_line([(19.2, "must"), (12.8, "must")], 32) == 2  # float sums: 32 exactly, within EPS


def test_wont_never_sits_above_the_line() -> None:
    assert cut_line([(2, "could"), (1, "wont"), (1, "could")], 32) == 1


def test_everything_fits_or_nothing_does() -> None:
    assert cut_line([(5, "must"), (5, "should")], 32) == 2
    assert cut_line([(40, "must")], 32) == 0
    assert cut_line([], 32) == 0
