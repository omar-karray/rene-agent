"""What v2 changes in a request's factors (owner decisions 4 and 17): Confidence by accounts and grounding,
each criterion kept; Effort from its three sources; the per-request score. Pure code (hard rule 1)."""

import pytest
from pydantic import ValidationError

from app.domain.vocabulary import Resolution
from app.prioritization.rules.factors import (
    AccountConfidenceRules,
    PriorityRules,
    confidence,
    request_effort,
    score_request,
)
from app.prioritization.rules.scoring import (
    Candidate,
    EffortEstimate,
    Evidence,
    ImpactAssessment,
    score_feature,
)
from app.seed.world import load_world
from tests.prioritization.support.samples import RULES, broad, need

# ── Confidence (decision 4) ─────────────────────────────────────────────────────────────────────────


def test_three_accounts_on_two_channels_that_agree_are_high_confidence() -> None:
    c = confidence(broad(1, 3), RULES, pressure=False)

    assert (c.level, c.value, c.accounts, c.items, c.channels) == ("high", 1.0, 3, 3, ("email", "intake"))
    assert (c.volume_ok, c.channels_ok, c.agreement_ok, c.grounding_ok, c.pressure_cap) == (
        True,
        True,
        True,
        False,
        False,
    )


def test_one_account_writing_six_times_is_one_voice() -> None:
    loud = [need(n, "ACC-07", channel="email" if n % 2 else "intake") for n in range(1, 7)]

    c = confidence(loud, RULES, pressure=False)

    assert (c.items, c.accounts, c.volume_ok) == (6, 1, False)  # six messages: v1 counted volume as met
    assert c.level == "medium"  # channels and agreement only


def test_single_account_pressure_still_caps_confidence_at_low() -> None:
    c = confidence(broad(1, 3), RULES, pressure=True)

    assert (c.level, c.value, c.pressure_cap) == ("low", 0.5, True)
    assert (c.volume_ok, c.channels_ok, c.agreement_ok) == (
        True,
        True,
        True,
    )  # still shown, criterion by criterion


@pytest.mark.parametrize("resolution", ["known_limit", "defect"])
def test_a_need_the_documentation_confirms_adds_the_grounding_criterion(resolution: Resolution) -> None:
    two_accounts = [need(1, "ACC-01"), need(2, "ACC-02", resolution=resolution, cited=True)]

    c = confidence(two_accounts, RULES, pressure=False)

    assert (c.grounding_ok, c.grounded_need_ids) == (True, (2,))
    assert c.level == "medium"  # agreement + grounding; the same two without it are low


@pytest.mark.parametrize("resolution", ["known_limit", "defect"])
def test_a_verdict_that_cites_no_section_confirms_nothing(resolution: Resolution) -> None:
    # A need below the grounding floor read as a bug is a `defect` decided by code, nothing cited: the wiki
    # never spoke of it, so it is no stronger evidence than a new one (owner, T9.8).
    two_accounts = [need(1, "ACC-01"), need(2, "ACC-02", resolution=resolution, cited=False)]

    c = confidence(two_accounts, RULES, pressure=False)

    assert (c.grounding_ok, c.grounded_need_ids, c.level) == (False, (), "low")


@pytest.mark.parametrize("resolution", ["new", "exists", "shipped", None])
def test_a_new_or_ungrounded_need_confirms_nothing(resolution: Resolution | None) -> None:
    two_accounts = [need(1, "ACC-01", resolution=resolution), need(2, "ACC-02", resolution=resolution)]

    c = confidence(two_accounts, RULES, pressure=False)

    assert (c.grounding_ok, c.grounded_need_ids, c.level) == (False, (), "low")


def test_grounding_lifts_a_medium_request_to_high() -> None:
    narrow = [need(1, "ACC-01"), need(2, "ACC-02", channel="intake", resolution="known_limit", cited=True)]

    assert confidence(narrow, RULES, pressure=False).level == "high"  # channels, agreement, grounding


def test_agreement_counts_each_message_once_whatever_its_needs() -> None:
    praise = [
        need(n, "ACC-01", feedback="FB-A", sentiment=0.6) for n in (1, 2, 3)
    ]  # one message, three needs
    complaints = [need(n, f"ACC-0{n}", sentiment=-0.6) for n in (4, 5, 6, 7)]

    c = confidence(praise + complaints, RULES, pressure=False)

    assert (c.items, c.agreement, c.agreement_ok) == (5, 0.8, True)  # 4 of 5 messages; per need it was 4 of 7


def test_no_evidence_is_low_confidence_with_nothing_met() -> None:
    c = confidence([], RULES, pressure=False)

    assert (c.level, c.accounts, c.items, c.agreement, c.channels) == ("low", 0, 0, 0.0, ())


def test_the_criteria_a_level_needs_are_the_rules() -> None:
    strict = RULES.model_copy(update={"confidence": RULES.confidence.model_copy(update={"high_criteria": 4})})

    assert confidence(broad(1, 3), strict, pressure=False).level == "medium"  # 3 of 4: no longer high


@pytest.mark.parametrize(
    ("high", "medium"),
    [(2, 2), (2, 3), (5, 2), (3, 0)],
)
def test_confidence_levels_need_medium_below_high_within_four_criteria(high: int, medium: int) -> None:
    with pytest.raises(ValidationError):
        AccountConfidenceRules(
            min_items=5,
            min_accounts=3,
            min_channels=2,
            min_agreement=0.7,
            neutral_band=0.2,
            high_criteria=high,
            medium_criteria=medium,
            values={"low": 0.5, "medium": 0.8, "high": 1.0},
        )


def test_the_canon_reads_v1_rules_and_v2_thresholds_from_one_scoring_section() -> None:
    scoring = load_world().strategy.scoring

    assert isinstance(scoring, PriorityRules)
    assert (scoring.confidence.min_items, scoring.confidence.min_accounts) == (5, 3)  # v1's until the cutover
    assert (scoring.confidence.high_criteria, scoring.confidence.medium_criteria) == (3, 2)


# ── Effort (decision 17) ────────────────────────────────────────────────────────────────────────────


def test_the_pos_effort_wins_over_stories_and_renes_size() -> None:
    e = request_effort(po_points=3, story_points={7: 5}, tshirt="L", rules=RULES)

    assert (e.points, e.source, e.tshirt, e.story_ids) == (3, "po", "L", ())


def test_a_split_request_costs_the_sum_of_its_approved_stories() -> None:
    e = request_effort(po_points=None, story_points={12: 3, 7: 5, 9: 2}, tshirt="XL", rules=RULES)

    assert (e.points, e.source, e.tshirt, e.story_ids) == (10, "stories", "XL", (7, 9, 12))


def test_without_override_or_story_renes_size_gives_the_points() -> None:
    e = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    assert (e.points, e.source, e.tshirt) == (5, "rene", "M")


def test_a_request_not_judged_yet_has_no_effort() -> None:
    with pytest.raises(ValueError, match="no Effort"):
        request_effort(po_points=None, story_points={}, tshirt=None, rules=RULES)


def test_an_effort_is_never_zero() -> None:
    with pytest.raises(ValidationError):
        request_effort(po_points=0, story_points={}, tshirt="M", rules=RULES)


# ── The per-request score ───────────────────────────────────────────────────────────────────────────


def test_a_request_is_scored_with_rice_from_accounts_and_the_v2_confidence() -> None:
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    s = score_request(42, broad(1, 4), ImpactAssessment(level="high"), effort, RULES)

    assert s.candidate_id == "42"
    assert (s.reach.value, s.impact.value, s.confidence.value, s.effort.points) == (4, 2, 1.0, 5)
    assert (s.value, s.rice) == (8, 1.6)
    assert (s.effort.source, s.effort.tshirt, s.effort_basis) == ("tshirt", "M", effort)
    assert s.flags == ()


def test_two_needs_of_one_message_count_it_once() -> None:
    evidence = [need(1, "ACC-01", feedback="FB-A"), need(2, "ACC-01", feedback="FB-A"), *broad(10, 2)]
    effort = request_effort(po_points=None, story_points={}, tshirt="S", rules=RULES)

    s = score_request(
        1, evidence, ImpactAssessment(level="medium", cited_feedback_ids=("FB-A",)), effort, RULES
    )

    assert s.reach.accounts == ("ACC-01", "ACC-10", "ACC-11")
    assert s.feedback_ids == s.reach.feedback_ids == ("FB-10", "FB-11", "FB-A")
    assert s.impact.cited_feedback_ids == ("FB-A",)
    assert s.confidence.items == 3


def test_flagged_bug_and_answered_evidence_never_count_and_are_listed_once() -> None:
    evidence = [
        *broad(1, 3),
        need(10, "ACC-10", feedback="FB-X", suspicious=True),
        need(11, "ACC-10", feedback="FB-X", suspicious=True),  # one flagged message, two needs
        need(12, "ACC-12", kind="bug"),
        need(13, "ACC-13", kind="question"),
    ]
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    s = score_request(
        1, evidence, ImpactAssessment(level="medium", cited_feedback_ids=("FB-X",)), effort, RULES
    )

    assert s.reach.value == 3
    assert [(x.feedback_id, x.reason) for x in s.excluded] == [
        ("FB-12", "bug"),
        ("FB-13", "not_a_request"),
        ("FB-X", "suspicious_instruction"),
    ]
    assert s.flags == ("suspicious_evidence_excluded",)
    assert s.impact.ignored_citations == ("FB-X",)


def test_one_account_raises_pressure_and_a_weak_signal() -> None:
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    s = score_request(
        1,
        [need(1, "ACC-01"), need(2, "ACC-01", channel="intake")],
        ImpactAssessment(level="high"),
        effort,
        RULES,
    )

    assert s.flags == ("single_account_pressure", "weak_signal")
    assert (s.reach.value, s.confidence.level, s.confidence.pressure_cap) == (1, "low", True)


def test_nothing_left_to_score_is_flagged_and_worth_nothing() -> None:
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    s = score_request(1, [need(1, kind="bug")], ImpactAssessment(level="massive"), effort, RULES)

    assert (s.reach.value, s.rice) == (0, 0)
    assert s.flags == ("weak_signal", "no_evidence")


def test_a_lens_weighs_each_account_once() -> None:
    evidence = [need(1, "ACC-01", segment="smb"), need(2, "ACC-02", segment="enterprise", channel="intake")]
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)

    s = score_request(
        1,
        evidence,
        ImpactAssessment(level="medium"),
        effort,
        RULES,
        {"smb": 1.5, "mid": 1, "enterprise": 0.8},
    )

    assert s.reach.value == pytest.approx(2.3)
    assert s.reach.weights == {"smb": 1.5, "mid": 1, "enterprise": 0.8}


@pytest.mark.parametrize(
    ("po_points", "stories", "source"),
    [(3.0, {}, "po"), (None, {5: 8}, "stories")],
)
def test_points_from_the_po_or_stories_are_points_not_a_size(
    po_points: float | None, stories: dict[int, int], source: str
) -> None:
    effort = request_effort(po_points=po_points, story_points=stories, tshirt="XL", rules=RULES)

    s = score_request(1, broad(1, 3), ImpactAssessment(level="medium"), effort, RULES)

    assert (s.effort.source, s.effort.tshirt, s.effort.points) == ("points", None, effort.points)
    assert (s.effort_basis.source, s.effort_basis.tshirt) == (source, "XL")


def test_v2_and_v1_agree_where_v2_changed_nothing() -> None:
    """Reach, Impact, value and RICE are v1's functions: on evidence where accounts and messages coincide and
    nothing is grounded, a v1 Candidate and a v2 request score alike."""
    needs = broad(1, 5)
    effort = request_effort(po_points=None, story_points={}, tshirt="M", rules=RULES)
    v2 = score_request(1, needs, ImpactAssessment(level="high"), effort, RULES)
    v1 = score_feature(
        Candidate(
            id="1",
            evidence=tuple(
                Evidence.model_validate(n.model_dump(exclude={"need_id", "resolution", "documented"}))
                for n in needs
            ),
            impact=ImpactAssessment(level="high"),
            effort=EffortEstimate(tshirt="M"),
        ),
        RULES,
    )

    assert (v2.reach, v2.impact, v2.value, v2.rice, v2.flags) == (
        v1.reach,
        v1.impact,
        v1.value,
        v1.rice,
        v1.flags,
    )
