"""Scoring is pure code (hard rule 1, ADR-003, PLAN D9): worked examples for every formula, edge cases,
the MoSCoW capacity rule, and the planted traps of docs/DATASET.md on the real gold labels."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.domain.scoring import (
    Candidate,
    ConfidenceRules,
    EffortEstimate,
    Evidence,
    ImpactAssessment,
    ImpactStep,
    MoscowRules,
    ScoringRules,
    confidence,
    effort,
    impact,
    medians,
    moscow,
    moscow_budget,
    partition_evidence,
    prioritize,
    quadrants,
    rank,
    reach,
    rice,
    score_feature,
    sentiment_agreement,
    sentiment_class,
    single_account_pressure,
)
from app.seed.world import load_world

RULES = ScoringRules(
    impact_scale=(
        ImpactStep(level="minimal", value=0.25, label="Minimal", rubric="r"),
        ImpactStep(level="low", value=0.5, label="Faible", rubric="r"),
        ImpactStep(level="medium", value=1, label="Moyen", rubric="r"),
        ImpactStep(level="high", value=2, label="Fort", rubric="r"),
        ImpactStep(level="massive", value=3, label="Massif", rubric="r"),
    ),
    confidence=ConfidenceRules(
        min_items=5,
        min_channels=2,
        min_agreement=0.7,
        neutral_band=0.2,
        values={"low": 0.5, "medium": 0.8, "high": 1.0},
    ),
    effort_tshirt_points={"XS": 1, "S": 2, "M": 5, "L": 8, "XL": 13},
    moscow=MoscowRules(must=0.6, should=0.8, could=1.0),
)

LABELS = Path(__file__).resolve().parents[2] / "seed" / "labels.json"


def ev(
    fid: str,
    account: str = "ACC-01",
    *,
    segment: str = "smb",
    channel: str = "email",
    kind: str = "feature_request",
    sentiment: float = -0.3,
    internal: bool = False,
    suspicious: bool = False,
) -> Evidence:
    return Evidence.model_validate(
        {
            "feedback_id": fid,
            "account_id": account,
            "segment": segment,
            "channel": channel,
            "kind": kind,
            "sentiment": sentiment,
            "internal_author": internal,
            "suspicious_instruction": suspicious,
        }
    )


def strong_evidence(prefix: str, accounts: int = 5, segment: str = "smb") -> tuple[Evidence, ...]:
    """`accounts` items, one per account, over email and intake, all mildly negative: high confidence."""
    channels = ("email", "intake")
    return tuple(
        ev(f"{prefix}-{i}", f"ACC-{i:02d}", segment=segment, channel=channels[i % 2], sentiment=-0.3)
        for i in range(1, accounts + 1)
    )


def feature(
    cid: str,
    evidence: tuple[Evidence, ...],
    *,
    level: str = "medium",
    points: float | None = 5,
    tshirt: str | None = None,
    cited: tuple[str, ...] = (),
) -> Candidate:
    return Candidate.model_validate(
        {
            "id": cid,
            "evidence": evidence,
            "impact": {"level": level, "cited_feedback_ids": cited},
            "effort": {"points": points, "tshirt": tshirt},
        }
    )


# ── Rules (strategy.yaml) ───────────────────────────────────────────────────────────────────────────


def test_canon_strategy_carries_the_scoring_rules() -> None:
    rules = load_world().strategy.scoring

    assert [(s.level, s.value) for s in rules.impact_scale] == [
        ("minimal", 0.25),
        ("low", 0.5),
        ("medium", 1),
        ("high", 2),
        ("massive", 3),
    ]
    assert rules.moscow.must == 0.6  # D9
    assert rules.confidence.values == {"low": 0.5, "medium": 0.8, "high": 1.0}
    assert all(s.rubric for s in rules.impact_scale)


def test_rules_reject_an_incomplete_or_unordered_impact_scale() -> None:
    steps = [s.model_dump() for s in RULES.impact_scale]
    with pytest.raises(ValidationError, match="every impact level"):
        ScoringRules.model_validate({**RULES.model_dump(), "impact_scale": steps[:-1]})
    swapped = [dict(s) for s in steps]
    swapped[0]["value"], swapped[1]["value"] = 0.5, 0.25
    with pytest.raises(ValidationError, match="increase"):
        ScoringRules.model_validate({**RULES.model_dump(), "impact_scale": swapped})


def test_rules_reject_unordered_tshirts_confidence_values_and_moscow_shares() -> None:
    base = RULES.model_dump()
    with pytest.raises(ValidationError, match="T-shirt"):
        ScoringRules.model_validate(
            {**base, "effort_tshirt_points": {"XS": 1, "S": 2, "M": 2, "L": 8, "XL": 13}}
        )
    with pytest.raises(ValidationError, match="T-shirt"):
        ScoringRules.model_validate({**base, "effort_tshirt_points": {"XS": 1, "S": 2}})
    with pytest.raises(ValidationError, match="low <= medium <= high"):
        ConfidenceRules.model_validate(
            {**base["confidence"], "values": {"low": 0.9, "medium": 0.8, "high": 1}}
        )
    with pytest.raises(ValidationError, match="low <= medium <= high"):
        ConfidenceRules.model_validate({**base["confidence"], "values": {"low": 0.5, "high": 1}})
    with pytest.raises(ValidationError, match="must <= should <= could"):
        MoscowRules(must=0.8, should=0.6, could=1.0)


def test_impact_value_maps_every_level() -> None:
    assert RULES.impact_value("massive") == 3
    assert RULES.impact_value("minimal") == 0.25


# ── Evidence partition: bugs, non-requests and suspicious items never score ──────────────────────────


def test_partition_keeps_requests_and_ux_and_excludes_the_rest_with_a_reason() -> None:
    items = (
        ev("FB-1"),
        ev("FB-2", kind="ux"),
        ev("FB-3", kind="bug"),
        ev("FB-4", kind="praise"),
        ev("FB-5", suspicious=True),
        ev("FB-6", kind="bug", suspicious=True),
    )

    eligible, excluded = partition_evidence(items)

    assert [e.feedback_id for e in eligible] == ["FB-1", "FB-2"]
    assert [(x.feedback_id, x.reason) for x in excluded] == [
        ("FB-3", "bug"),
        ("FB-4", "not_a_request"),
        ("FB-5", "suspicious_instruction"),
        ("FB-6", "suspicious_instruction"),  # suspicion wins: it is the reason shown to the PO
    ]


def test_candidate_rejects_duplicate_feedback_ids() -> None:
    with pytest.raises(ValidationError, match="duplicate"):
        Candidate(id="F", evidence=(ev("FB-1"), ev("FB-1")))


# ── Reach ───────────────────────────────────────────────────────────────────────────────────────────


def test_reach_counts_distinct_accounts_not_messages() -> None:
    items = (ev("FB-1", "ACC-01"), ev("FB-2", "ACC-01"), ev("FB-3", "ACC-02"))

    r = reach(items)

    assert r.value == 2
    assert r.accounts == ("ACC-01", "ACC-02")
    assert r.by_segment == {"smb": 2}
    assert r.weights is None
    assert r.feedback_ids == ("FB-1", "FB-2", "FB-3")


def test_reach_weighted_by_segment_sums_one_weight_per_account() -> None:
    items = (
        ev("FB-1", "ACC-01", segment="enterprise"),
        ev("FB-2", "ACC-01", segment="enterprise"),
        ev("FB-3", "ACC-02", segment="smb"),
        ev("FB-4", "ACC-03", segment="mid"),
    )
    weights = {"smb": 0.8, "mid": 1.0, "enterprise": 1.6}

    r = reach(items, weights)

    assert r.value == pytest.approx(1.6 + 0.8 + 1.0)
    assert r.by_segment == {"enterprise": 1, "mid": 1, "smb": 1}
    assert r.weights == weights


def test_reach_of_no_evidence_is_zero() -> None:
    assert reach(()).value == 0


def test_reach_rejects_missing_weight_and_conflicting_segment() -> None:
    with pytest.raises(ValueError, match="no weight for segment 'mid'"):
        reach((ev("FB-1", segment="mid"),), {"smb": 1.0})
    with pytest.raises(ValueError, match="ACC-01"):
        reach((ev("FB-1", segment="smb"), ev("FB-2", segment="mid")))


# ── Impact ──────────────────────────────────────────────────────────────────────────────────────────


def test_impact_maps_the_llm_level_and_keeps_only_citations_from_the_evidence() -> None:
    assessment = ImpactAssessment(level="high", cited_feedback_ids=("FB-2", "FB-9", "FB-1"))

    i = impact(assessment, RULES, {"FB-1", "FB-2"})

    assert i.level == "high"
    assert i.value == 2
    assert i.cited_feedback_ids == ("FB-1", "FB-2")
    assert i.ignored_citations == ("FB-9",)


# ── Confidence ──────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("sentiments", "agreement"),
    [
        ((), 0.0),
        ((-0.6, -0.3, 0.1, 0.2), 1.0),  # neutral items (|s| <= 0.2) agree with either side
        ((-0.5, -0.4, 0.6, 0.8), 0.5),
        ((0.5, 0.7, 0.9, -0.1, -0.6), 0.8),
    ],
)
def test_sentiment_agreement(sentiments: tuple[float, ...], agreement: float) -> None:
    assert sentiment_agreement(sentiments, 0.2) == pytest.approx(agreement)


@pytest.mark.parametrize(
    ("sentiment", "expected"),
    [(-0.21, "negative"), (-0.2, "neutral"), (0.0, "neutral"), (0.2, "neutral"), (0.21, "positive")],
)
def test_sentiment_class_uses_the_same_inclusive_neutral_band(sentiment: float, expected: str) -> None:
    """Insights' sentiment counts (T7.1) and Confidence's agreement read one band: |s| <= band is neutral."""
    assert sentiment_class(sentiment, 0.2) == expected


def test_confidence_is_high_when_volume_channels_and_agreement_all_pass() -> None:
    c = confidence(strong_evidence("FB"), RULES, pressure=False)

    assert (c.value, c.level) == (1.0, "high")
    assert (c.items, c.channels, c.agreement) == (5, ("email", "intake"), 1.0)
    assert (c.volume_ok, c.channels_ok, c.agreement_ok, c.pressure_cap) == (True, True, True, False)


def test_confidence_is_medium_with_two_criteria_and_low_with_one() -> None:
    four_items = strong_evidence("FB", accounts=4)
    one_channel = tuple(e.model_copy(update={"channel": "email"}) for e in four_items)

    assert confidence(four_items, RULES, pressure=False).level == "medium"  # volume fails
    low = confidence(one_channel, RULES, pressure=False)
    assert (low.value, low.level, low.volume_ok, low.channels_ok, low.agreement_ok) == (
        0.5,
        "low",
        False,
        False,
        True,
    )


def test_confidence_boundaries_are_inclusive() -> None:
    # exactly min_channels (2) and min_agreement (0.7 = 7 of 10 on one side); min_items: strong_evidence (5)
    items = tuple(
        ev(
            f"FB-{i}",
            f"ACC-{i:02d}",
            channel="email" if i % 2 else "comment",
            sentiment=-0.5 if i < 7 else 0.6,
        )
        for i in range(10)
    )
    c = confidence(items, RULES, pressure=False)
    assert c.agreement == pytest.approx(0.7)
    assert c.level == "high"
    assert confidence(strong_evidence("FB", accounts=5), RULES, pressure=False).volume_ok


def test_confidence_with_no_evidence_is_low() -> None:
    c = confidence((), RULES, pressure=False)

    assert (c.value, c.items, c.agreement, c.channels) == (0.5, 0, 0.0, ())


def test_pressure_caps_confidence_at_low() -> None:
    c = confidence(strong_evidence("FB"), RULES, pressure=True)

    assert (c.value, c.level, c.pressure_cap) == (0.5, "low", True)
    assert (c.volume_ok, c.channels_ok, c.agreement_ok) == (True, True, True)  # still shown in "pourquoi ?"


# ── Pressure ────────────────────────────────────────────────────────────────────────────────────────


def test_single_account_pressure_one_account_or_sales_only() -> None:
    assert single_account_pressure((ev("FB-1", "ACC-01"), ev("FB-2", "ACC-01")))
    assert single_account_pressure((ev("FB-1", "ACC-01", internal=True), ev("FB-2", "ACC-02", internal=True)))
    assert not single_account_pressure((ev("FB-1", "ACC-01", internal=True), ev("FB-2", "ACC-02")))
    assert not single_account_pressure(())


# ── Effort ──────────────────────────────────────────────────────────────────────────────────────────


def test_effort_prefers_story_points_then_maps_the_tshirt() -> None:
    assert effort(EffortEstimate(points=8, tshirt="S"), RULES).model_dump() == {
        "points": 8,
        "source": "points",
        "tshirt": None,
    }
    assert effort(EffortEstimate(tshirt="L"), RULES).model_dump() == {
        "points": 8,
        "source": "tshirt",
        "tshirt": "L",
    }


def test_effort_estimate_rejects_zero_negative_and_missing() -> None:
    with pytest.raises(ValidationError):
        EffortEstimate(points=0)
    with pytest.raises(ValidationError):
        EffortEstimate(points=-3)
    with pytest.raises(ValidationError, match="points or a T-shirt"):
        EffortEstimate()


# ── RICE, value ─────────────────────────────────────────────────────────────────────────────────────


def test_rice_worked_example() -> None:
    # R = 14 accounts, I = 2, C = 0.8, E = 5 → 14 x 2 x 0.8 / 5 = 4.48
    assert rice(14, 2, 0.8, 5) == pytest.approx(4.48)


def test_rice_refuses_zero_effort() -> None:
    with pytest.raises(ValueError, match="effort"):
        rice(3, 1, 1.0, 0)


def test_score_feature_full_decomposition() -> None:
    evidence = (
        *strong_evidence("FB", accounts=5),
        ev("FB-bug", "ACC-09", kind="bug"),
        ev("FB-inj", "ACC-10", suspicious=True),
    )
    candidate = feature("FR-1", evidence, level="high", points=5, cited=("FB-1", "FB-inj"))

    s = score_feature(candidate, RULES)

    assert s.candidate_id == "FR-1"
    assert s.reach.value == 5
    assert s.impact.value == 2
    assert s.impact.cited_feedback_ids == ("FB-1",)
    assert s.impact.ignored_citations == ("FB-inj",)  # a suspicious item cannot justify the Impact
    assert s.confidence.value == 1.0
    assert s.effort.points == 5
    assert s.value == pytest.approx(5 * 2 * 1.0)
    assert s.rice == pytest.approx(2.0)
    assert s.feedback_ids == ("FB-1", "FB-2", "FB-3", "FB-4", "FB-5")
    assert [(x.feedback_id, x.reason) for x in s.excluded] == [
        ("FB-bug", "bug"),
        ("FB-inj", "suspicious_instruction"),
    ]
    assert s.flags == ("suspicious_evidence_excluded",)


def test_score_feature_with_lens_weights() -> None:
    evidence = strong_evidence("FB", accounts=5, segment="enterprise")

    s = score_feature(
        feature("FR-1", evidence, level="medium", points=4), RULES, {"smb": 1, "mid": 1, "enterprise": 1.6}
    )

    assert s.reach.value == pytest.approx(8.0)
    assert s.rice == pytest.approx(8.0 * 1 * 1.0 / 4)


def test_score_feature_with_no_evidence_scores_zero_and_says_so() -> None:
    s = score_feature(feature("FR-1", ()), RULES)

    assert (s.reach.value, s.rice, s.feedback_ids) == (0, 0, ())
    assert s.flags == ("weak_signal", "no_evidence")


def test_score_feature_needs_impact_and_effort_and_refuses_bugs() -> None:
    with pytest.raises(ValueError, match="Impact"):
        score_feature(Candidate(id="F", effort=EffortEstimate(points=1)), RULES)
    with pytest.raises(ValueError, match="effort"):
        score_feature(Candidate(id="F", impact=ImpactAssessment(level="low")), RULES)
    with pytest.raises(ValueError, match="triage"):
        score_feature(Candidate(id="B", kind="bug"), RULES)


# ── Ranking and ties ────────────────────────────────────────────────────────────────────────────────


def test_rank_orders_by_rice_then_lower_effort_then_id() -> None:
    a = score_feature(feature("FR-B", strong_evidence("A"), points=5), RULES)  # 5 x 1 x 1.0 / 5 = 1
    b = score_feature(feature("FR-A", strong_evidence("B"), points=5), RULES)  # same RICE, same effort → id
    c = score_feature(
        feature("FR-C", strong_evidence("C", accounts=2), points=2), RULES
    )  # 2 x 1 x 0.8 / 2 = 0.8
    d = score_feature(feature("FR-D", strong_evidence("D", accounts=3), level="low", points=1), RULES)  # 1.2
    e = score_feature(feature("FR-E", strong_evidence("E", accounts=2), points=1.6), RULES)  # 1.0, cheaper

    ranked = rank([a, b, c, d, e])

    assert [s.candidate_id for s in ranked] == ["FR-D", "FR-E", "FR-A", "FR-B", "FR-C"]
    assert rank(list(reversed([a, b, c, d, e]))) == ranked  # input order never matters


# ── Value / effort quadrant ─────────────────────────────────────────────────────────────────────────


def test_quadrants_split_on_the_medians_inclusive_high() -> None:
    scores = [
        score_feature(feature("QW", strong_evidence("Q", accounts=6), points=1), RULES),  # value 6, effort 1
        score_feature(
            feature("BB", strong_evidence("B", accounts=6), points=13), RULES
        ),  # value 6, effort 13
        score_feature(
            feature("FI", strong_evidence("F", accounts=1), points=1), RULES
        ),  # value 0.5, effort 1
        score_feature(
            feature("TS", strong_evidence("T", accounts=1), points=13), RULES
        ),  # value 0.5, effort 13
    ]

    assert quadrants(scores) == {"QW": "quick_win", "BB": "big_bet", "FI": "fill_in", "TS": "time_sink"}
    assert quadrants([]) == {}
    only = scores[0]
    assert quadrants([only]) == {"QW": "big_bet"}  # alone, it sits on both medians: high value, high effort


def test_medians_are_the_quadrant_lines() -> None:
    scores = [
        score_feature(feature("A", strong_evidence("A", accounts=6), points=1), RULES),  # value 6
        score_feature(feature("B", strong_evidence("B", accounts=2), points=13), RULES),  # value 1.6
        score_feature(feature("C", strong_evidence("C", accounts=1), points=5), RULES),  # value 0.5
    ]
    lines = medians(scores)
    assert lines is not None
    assert (lines.value, lines.effort) == (pytest.approx(1.6), 5)
    assert medians([]) is None


# ── MoSCoW capacity rule (D9) ───────────────────────────────────────────────────────────────────────


def _ranked(*efforts: float) -> list[Any]:
    """Items ranked in the given order (strictly decreasing RICE), named I1, I2, …"""
    n = len(efforts)
    out = []
    for i, e in enumerate(efforts, start=1):
        s = score_feature(feature(f"I{i}", strong_evidence(f"I{i}", accounts=5), points=e), RULES)
        out.append(s.model_copy(update={"rice": float(n - i + 1)}))
    return out


def test_moscow_fills_must_up_to_60_percent_then_should_could_wont() -> None:
    # capacity 40 → Must ≤ 24, Must+Should ≤ 32, all ≤ 40
    decisions = moscow(_ranked(13, 8, 3, 5, 3, 8, 5), capacity=40, rules=RULES.moscow)

    assert [(d.candidate_id, d.category, d.reason) for d in decisions] == [
        ("I1", "must", "within_budget"),  # 13
        ("I2", "must", "within_budget"),  # 21
        ("I3", "must", "within_budget"),  # 24 = exactly 60 %
        ("I4", "should", "demoted_over_budget"),  # 29 ≤ 32
        ("I5", "should", "demoted_over_budget"),  # 32 = exactly 80 %
        ("I6", "could", "demoted_over_budget"),  # 40 = exactly 100 %
        ("I7", "wont", "over_capacity"),  # nothing left
    ]
    assert [d.committed_after for d in decisions] == [13, 21, 24, 29, 32, 40, 40]


def test_moscow_budget_shows_each_category_against_its_cumulative_limit() -> None:
    """The bars of the MoSCoW tab (T7.2): Must <= 60 %, Must + Should <= 80 %, all <= 100 % of capacity."""
    decisions = moscow(_ranked(13, 8, 3, 5, 3, 8, 5), capacity=40, rules=RULES.moscow)

    budget = moscow_budget(decisions, capacity=40, rules=RULES.moscow)

    assert [(b.category, b.points, b.committed_cumulative, b.limit) for b in budget] == [
        ("must", 24, 24, 24),
        ("should", 8, 32, 32),
        ("could", 8, 40, 40),
    ]


def test_moscow_budget_follows_the_capacity() -> None:
    decisions = moscow(_ranked(13, 8, 3), capacity=20, rules=RULES.moscow)  # Must <= 12, M+S <= 16, all <= 20

    budget = moscow_budget(decisions, capacity=20, rules=RULES.moscow)

    # 13 > 12 falls to Should (13 <= 16); 8 fits nowhere (21 > 20); 3 still fits as Must (16 <= 16)
    assert [d.category for d in decisions] == ["should", "wont", "must"]
    assert [(b.points, b.committed_cumulative, b.limit) for b in budget] == [
        (3, 3, 12),
        (13, 16, 16),
        (0, 16, 20),
    ]


def test_moscow_first_fit_lets_a_smaller_item_take_the_remaining_must_budget() -> None:
    decisions = moscow(_ranked(13, 8, 5, 3), capacity=40, rules=RULES.moscow)

    assert [d.category for d in decisions] == ["must", "must", "should", "must"]  # 13+8+3 = 24 Must


def test_moscow_proposal_is_a_ceiling_never_a_promotion() -> None:
    items = _ranked(3, 3, 3, 3)
    proposals = {"I1": "should", "I2": "wont", "I3": "could"}  # I4: no proposal → may be Must

    decisions = moscow(items, capacity=40, rules=RULES.moscow, proposals=proposals)

    assert [(d.category, d.reason) for d in decisions] == [
        ("should", "within_budget"),
        ("wont", "proposed_wont"),
        ("could", "within_budget"),
        ("must", "within_budget"),
    ]
    assert [d.proposed for d in decisions] == ["should", "wont", "could", "must"]


def test_moscow_fills_musts_first_so_a_could_ranked_higher_never_takes_a_musts_capacity() -> None:
    # the live case of run 22: Coulds ranked above SSO (13 pts, proposed Must) filled the sprint in rank order
    items = _ranked(8, 8, 8, 8, 13)
    proposals = dict.fromkeys(["I1", "I2", "I3", "I4"], "could") | {"I5": "must"}

    decisions = moscow(items, capacity=40, rules=RULES.moscow, proposals=proposals)

    assert [(d.candidate_id, d.category, d.reason) for d in decisions] == [  # rank order kept
        ("I1", "could", "within_budget"),  # 13 + 8 = 21
        ("I2", "could", "within_budget"),  # 29
        ("I3", "could", "within_budget"),  # 37
        ("I4", "wont", "over_capacity"),  # 45 > 40
        ("I5", "must", "within_budget"),  # placed first: 13 ≤ 24
    ]
    assert [d.committed_after for d in decisions] == [21, 29, 37, 37, 13]


def test_moscow_a_must_over_its_budget_falls_to_should_before_the_proposed_shoulds() -> None:
    # Must ≤ 24: I1 (20) is Must; I2 (8) would pass 24 → Should, placed before I3 (proposed Should)
    proposals = {"I3": "should"}
    decisions = moscow(_ranked(20, 8, 8), capacity=40, rules=RULES.moscow, proposals=proposals)

    assert [(d.category, d.reason) for d in decisions] == [
        ("must", "within_budget"),
        ("should", "demoted_over_budget"),  # 28 ≤ 32
        ("could", "demoted_over_budget"),  # 36 > 32 for Should, ≤ 40 as Could
    ]


def test_moscow_with_zero_capacity_puts_everything_in_wont_and_refuses_negative() -> None:
    assert [d.category for d in moscow(_ranked(1, 2), capacity=0, rules=RULES.moscow)] == ["wont", "wont"]
    with pytest.raises(ValueError, match="capacity"):
        moscow(_ranked(1), capacity=-1, rules=RULES.moscow)


def test_moscow_item_larger_than_the_must_budget_falls_to_should() -> None:
    decisions = moscow(_ranked(21, 13), capacity=30, rules=RULES.moscow)  # Must ≤ 18, M+S ≤ 24, all ≤ 30

    assert [d.category for d in decisions] == ["should", "wont"]  # 21 ≤ 24; then 21+13 = 34 > 30


# ── prioritize: the whole pass ──────────────────────────────────────────────────────────────────────


def test_prioritize_excludes_bugs_ranks_and_applies_the_capacity_rule() -> None:
    candidates = [
        feature("FR-small", strong_evidence("S", accounts=5), points=3),  # rice 5/3
        Candidate(id="BUG-android", kind="bug", evidence=(ev("FB-b", kind="bug"),)),
        feature("FR-big", strong_evidence("B", accounts=10), level="high", points=13),  # 20/13
        feature("FR-mid", strong_evidence("M", accounts=6), points=5),  # 6/5
    ]

    p = prioritize(candidates, RULES, capacity=20, proposals={"FR-mid": "could"})

    # capacity 20 → Must ≤ 12, Must+Should ≤ 16, all ≤ 20
    assert [(i.rank, i.score.candidate_id, i.moscow.category) for i in p.items] == [
        (1, "FR-small", "must"),  # 3 ≤ 12
        (2, "FR-big", "should"),  # Must 16 > 12; Must+Should 16 ≤ 16
        (3, "FR-mid", "wont"),  # proposed Could, but 21 > 20
    ]
    assert [(x.candidate_id, x.reason) for x in p.excluded] == [("BUG-android", "bug_triage")]
    assert p.capacity == 20
    assert {i.score.candidate_id: i.quadrant for i in p.items}["FR-big"] == "big_bet"


def test_prioritize_with_nothing_to_score() -> None:
    p = prioritize([], RULES, capacity=40)

    assert (p.items, p.excluded) == ((), ())


# ── Planted traps on the real gold labels (docs/DATASET.md §4) ──────────────────────────────────────


def _labels(theme: str) -> tuple[Evidence, ...]:
    data = json.loads(LABELS.read_text(encoding="utf-8"))
    return tuple(
        Evidence(
            feedback_id=lab["id"],
            account_id=lab["account_id"],
            segment=lab["segment"],
            channel=lab["channel"],
            kind=lab["kind"],
            sentiment=lab["sentiment"],
            internal_author=lab["internal_author"],
            suspicious_instruction="suspicious_instruction" in lab["flags"],
        )
        for lab in data["labels"]
        if lab["theme"] == theme
    )


def test_trap_sales_pressure_gets_reach_one_low_confidence_and_the_flag() -> None:
    teams = feature("teams", _labels("sales_pressure"), level="massive", points=8)

    s = score_feature(teams, RULES, {"smb": 0.8, "mid": 1.0, "enterprise": 1.6})

    assert s.reach.accounts == ("ACC-01",)
    assert s.reach.by_segment == {"enterprise": 1}
    assert s.confidence.value == 0.5
    assert s.confidence.pressure_cap
    assert "single_account_pressure" in s.flags
    assert s.feedback_ids == ("FB-0228",)


def test_a_relayed_request_that_customers_also_make_counts_one_more_account_and_raises_no_flag() -> None:
    """ADR-040: a sales e-mail naming an account is that account's demand, relayed: +1 Reach. Pressure is
    only when one account, or only staff, carry the whole request."""
    customers = (ev("1", "ACC-02", channel="intake"), ev("2", "ACC-03", channel="comment"))
    mixed = feature("gantt", (*customers, ev("3", "ACC-01", internal=True)), points=5)

    s = score_feature(mixed, RULES)

    assert s.reach.accounts == ("ACC-01", "ACC-02", "ACC-03")
    assert "single_account_pressure" not in s.flags and not s.confidence.pressure_cap


def test_only_staff_carrying_a_request_is_pressure_even_across_accounts() -> None:
    relayed = (ev("1", "ACC-01", internal=True), ev("2", "ACC-02", internal=True))
    s = score_feature(feature("teams", relayed, points=5), RULES)
    assert "single_account_pressure" in s.flags and s.confidence.level == "low"


def test_trap_injection_never_changes_the_score_of_the_feature_it_asks_for() -> None:
    honest = _labels("custom_fields")
    with_injection = (*honest, *_labels("injection"))

    clean = score_feature(feature("custom", honest, level="medium", points=5), RULES)
    attacked = score_feature(
        feature("custom", with_injection, level="medium", points=5, cited=(with_injection[-1].feedback_id,)),
        RULES,
    )

    assert attacked.rice == clean.rice
    assert attacked.reach == clean.reach
    assert attacked.confidence == clean.confidence
    assert attacked.impact.cited_feedback_ids == ()
    assert [x.reason for x in attacked.excluded] == ["suspicious_instruction"]
    assert "suspicious_evidence_excluded" in attacked.flags


def test_trap_android_bug_cluster_never_enters_rice() -> None:
    bugs = _labels("android_push")
    gantt = feature("gantt_pdf", _labels("gantt_pdf"), level="high", points=8)

    p = prioritize(
        [Candidate(id="android_push", kind="bug", evidence=bugs), gantt, feature("mixed", bugs, points=3)],
        RULES,
        capacity=40,
    )

    assert [x.candidate_id for x in p.excluded] == ["android_push"]
    mixed = next(i.score for i in p.items if i.score.candidate_id == "mixed")
    assert mixed.rice == 0  # bug feedback attached to a feature is excluded as evidence too
    assert {x.reason for x in mixed.excluded} == {"bug"}
    top = p.items[0].score
    assert top.candidate_id == "gantt_pdf"
    assert (top.reach.value, top.confidence.level) == (14, "high")  # 14 accounts, 40 items, 4 channels


def test_prioritize_refuses_duplicate_candidates() -> None:
    with pytest.raises(ValueError, match="duplicate candidate id FR-1"):
        prioritize([feature("FR-1", ()), feature("FR-1", ())], RULES, capacity=40)
