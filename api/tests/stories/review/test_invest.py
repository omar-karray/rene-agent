"""The INVEST rules code owns (T6.2): what passes, when the graph revises, and the verdict's shape."""

import pytest
from pydantic import ValidationError

from app.stories.review.invest import (
    INVEST_KEYS,
    MAX_REVISIONS,
    InvestCriterion,
    InvestVerdict,
    after_critic,
    passed,
)


def criteria(**levels: str) -> list[InvestCriterion]:
    """Six criteria in INVEST order, `ok` unless given."""
    return [
        InvestCriterion(
            key=key,
            level=levels.get(key, "ok"),
            reason="Une raison assez longue pour le schéma.",
            fix=None if levels.get(key, "ok") == "ok" else "Préciser le résultat attendu.",
        )
        for key in INVEST_KEYS
    ]


def test_the_keys_are_in_invest_order() -> None:
    assert INVEST_KEYS == ("independent", "negotiable", "valuable", "estimable", "small", "testable")


def test_a_story_passes_with_no_ko() -> None:
    assert passed(criteria())
    assert not passed(criteria(testable="ko"))


def test_a_fragile_level_is_shown_not_revised() -> None:
    assert passed(criteria(small="fragile", negotiable="fragile"))


@pytest.mark.parametrize(
    ("verdict", "revisions", "expected"),
    [
        (True, 0, "estimate"),
        (False, 0, "revise"),
        (False, 1, "revise"),
        (False, MAX_REVISIONS, "estimate"),  # the loop is bounded: still ko after 2 revisions goes on
        (None, 0, "estimate"),  # the critique failed: no verdict to revise against
    ],
)
def test_after_critic_revises_at_most_twice(verdict: bool | None, revisions: int, expected: str) -> None:
    assert MAX_REVISIONS == 2
    assert after_critic(verdict, revisions) == expected


def test_a_verdict_holds_the_six_criteria_once_each_in_order() -> None:
    verdict = InvestVerdict(passed=True, revisions=0, prompt="invest_critic v1", criteria=criteria())
    assert [c.key for c in verdict.criteria] == list(INVEST_KEYS)
    assert verdict.max_revisions == MAX_REVISIONS and verdict.stale is False

    with pytest.raises(ValidationError, match="INVEST order"):
        InvestVerdict(passed=True, revisions=0, prompt="p", criteria=list(reversed(criteria())))
    with pytest.raises(ValidationError, match="INVEST order"):
        InvestVerdict(passed=True, revisions=0, prompt="p", criteria=criteria()[:5])


def test_passed_must_agree_with_the_levels() -> None:
    with pytest.raises(ValidationError, match="passed"):
        InvestVerdict(passed=True, revisions=0, prompt="p", criteria=criteria(valuable="ko"))
