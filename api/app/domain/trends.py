"""Trends and spikes of a theme on the demo clock (T4.3, ADR-022, ADR-041): pure code (hard rule 1).

A theme's trend compares its feedback of the last 14 days with the 14 days before, both windows ending at
`now` (the demo clock, `app/core/clock.py`), half-open: `[now - 14 d, …)` and `[now - 28 d, now - 14 d)`.
An item dated after `now` counts as recent: under a frozen `DEMO_NOW`, a live injection is stamped by the
real clock, later.

A spike is at least `MIN_RECENT` recent items and more than `SPIKE_GROWTH` (+50 %) over the previous window,
compared exactly (a `Fraction`: `recent > 3/2 x previous`, no float rounding). Why these windows and this
minimum, measured on the dataset for every `DEMO_NOW` day (journal, ADR-041):
- ISO weeks miss the planted Gantt PDF spike (11 vs 12 over the last two weeks at DEMO_NOW); two fortnights
  see it (23 vs 9);
- a minimum of 5 makes small themes spike at 5 vs 3 a day either side of DEMO_NOW (SSO, custom fields, audit
  log, time tracking); with 8, Gantt is the only spike from Dec 2 to Dec 6, and before Dec 2 the Android bug
  spikes too, which is true (it started with version 4.12).

`weekly` cuts the same edges into 7-day buckets for the theme card's sparkline (T7.1), so the bars of the last
two weeks always add up to the badge's `recent`.

Computed when themes are read, never stored: the values follow the clock and the data, so they are never
stale and there is nothing to bake.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from fractions import Fraction

WINDOW = timedelta(days=14)
MIN_RECENT = 8
SPIKE_GROWTH = Fraction(1, 2)  # a spike grows by more than this share over the 14 days before (+50 %)
WEEK = WINDOW / 2  # the sparkline's bucket: two weeks make one trend window
SPARKLINE_WEEKS = 8  # four trend windows: the spike and the two months before it


@dataclass(frozen=True)
class Trend:
    recent: int  # items in the last 14 days (or dated after now)
    previous: int  # items in the 14 days before
    spike: bool


def trend(dates: Iterable[datetime], now: datetime) -> Trend:
    """The trend of one theme from its members' dates."""
    recent = previous = 0
    for date in dates:
        if date >= now - WINDOW:
            recent += 1
        elif date >= now - 2 * WINDOW:
            previous += 1
    return Trend(
        recent=recent,
        previous=previous,
        spike=recent >= MIN_RECENT and recent > (1 + SPIKE_GROWTH) * previous,
    )


def weekly(dates: Iterable[datetime], now: datetime, weeks: int = SPARKLINE_WEEKS) -> tuple[int, ...]:
    """Items per week over the last `weeks` weeks, oldest first: the theme card's sparkline (T7.1).

    Same edges as `trend`: half-open 7-day buckets ending at `now`, an item dated after now in the last one.
    So the last two weeks always sum to `trend().recent` and the two before to `previous`: the sparkline
    never contradicts the « En hausse » badge. Items older than the first week are not counted."""
    if weeks < 1:
        raise ValueError(f"weekly counts need at least one week, got {weeks}")
    counts = [0] * weeks
    start = now - weeks * WEEK
    for date in dates:
        if date < start:
            continue
        index = min((date - start) // WEEK, weeks - 1)  # after now: the last week
        counts[index] += 1
    return tuple(counts)
