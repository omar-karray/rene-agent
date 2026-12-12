"""The gate's numbers as pure rules (app/auth/policy.py): the lock, the throttle, a session's life."""

from datetime import datetime, timedelta

from app.auth.policy import (
    Policy,
    SessionTimes,
    account_locked_until,
    address_throttled_until,
    due_for_touch,
    seconds_until,
    session_alive,
)
from tests.auth.memory import START

POLICY = Policy()
MIN = timedelta(minutes=1)


def newest_first(*minutes: int) -> list[datetime]:
    return sorted((START + m * MIN for m in minutes), reverse=True)


def test_five_failures_within_ten_minutes_lock_the_account_fifteen_minutes_after_the_last() -> None:
    assert account_locked_until(newest_first(0, 1, 2, 3, 9), POLICY) == START + 24 * MIN
    assert account_locked_until(newest_first(0, 1, 2, 3), POLICY) is None  # four
    assert account_locked_until(newest_first(0, 1, 2, 3, 11), POLICY) is None  # five, over eleven minutes


def test_twenty_failures_from_one_address_in_ten_minutes_throttle_it_until_the_oldest_leaves() -> None:
    now = START + MIN
    spread = newest_first(*range(1, 21))  # one a minute: never twenty within ten minutes
    assert address_throttled_until(spread, now + 10 * MIN, POLICY) is None
    burst = sorted((START + timedelta(seconds=10 * i) for i in range(20)), reverse=True)
    until = address_throttled_until(burst, START + 4 * MIN, POLICY)
    assert until == START + 10 * MIN  # the oldest of the twenty (START) leaves the window then


def test_a_session_ends_at_its_end_or_after_two_hours_without_a_request_unless_remembered() -> None:
    times = SessionTimes(START, START, START + POLICY.session, remember=False)
    assert session_alive(times, START + 119 * MIN, POLICY)
    assert not session_alive(times, START + 120 * MIN, POLICY)  # idle two hours
    busy = SessionTimes(START, START + 11 * timedelta(hours=1), START + POLICY.session, remember=False)
    assert not session_alive(busy, START + POLICY.session, POLICY)  # twelve hours, active or not
    kept = SessionTimes(START, START, START + POLICY.remember, remember=True)
    assert session_alive(kept, START + timedelta(days=29), POLICY)  # no inactivity limit
    assert not session_alive(kept, START + timedelta(days=30), POLICY)


def test_last_seen_is_written_at_most_once_a_minute_and_a_wait_rounds_up() -> None:
    times = SessionTimes(START, START, START + POLICY.session, remember=False)
    assert not due_for_touch(times, START + timedelta(seconds=59), POLICY)
    assert due_for_touch(times, START + MIN, POLICY)
    assert seconds_until(START + timedelta(seconds=1.2), START) == 2
    assert seconds_until(START, START + MIN) == 1
