"""Trends and spikes on the demo clock (T4.3, ADR-041): two 14-day windows ending at `now`, pure code."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.trends import MIN_RECENT, WINDOW, Trend, trend

NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


def days_ago(*days: float) -> list[datetime]:
    return [NOW - timedelta(days=d) for d in days]


def counts(recent: int, previous: int) -> list[datetime]:
    return days_ago(*[1] * recent, *[20] * previous)


def test_the_windows_are_two_fortnights_ending_now() -> None:
    assert timedelta(days=14) == WINDOW
    result = trend(days_ago(0, 13.9, 14, 27.9, 28, 40), NOW)
    # half-open: an item exactly 14 days old opens the recent window, one exactly 28 days old the previous one
    assert (result.recent, result.previous) == (3, 2)


@pytest.mark.parametrize(
    ("recent", "previous", "spike"),
    [
        (24, 8, True),  # the planted Gantt PDF spike
        (8, 5, True),  # 8 > 1.5 * 5
        (9, 6, False),  # 9 = 1.5 * 6: not more than +50 %
        (7, 0, False),  # a new theme still needs volume
        (8, 0, True),
        (5, 3, False),  # the small themes that crossed +50 % with a minimum of 5 (measured, ADR-041)
    ],
)
def test_a_spike_needs_volume_and_more_than_half_again(recent: int, previous: int, spike: bool) -> None:
    assert trend(counts(recent, previous), NOW) == Trend(recent=recent, previous=previous, spike=spike)


def test_the_minimum_is_the_measured_one() -> None:
    assert MIN_RECENT == 8  # change only with a new measurement over DEMO_NOW days (ADR-041)


def test_an_item_dated_after_now_counts_as_recent() -> None:
    """A live injection under a frozen DEMO_NOW is stamped by the real clock, after `now`."""
    assert trend([NOW + timedelta(days=3)], NOW).recent == 1


def test_no_items_no_trend() -> None:
    assert trend([], NOW) == Trend(recent=0, previous=0, spike=False)
