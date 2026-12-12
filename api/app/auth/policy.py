"""The gate's numbers and the pure rules that apply them (ADR-122): no I/O, no clock of their own.

Authelia's settings, kept: a session lives 12 h and ends after 2 h without a request; « rester connecté »
makes it 30 days, with no inactivity limit; five wrong passwords for one account within ten minutes lock it
for fifteen. Added: a per-address throttle (twenty failures in ten minutes from one address), against a
guesser spreading over many names; and the « known good » address (the security review, 2026-12-12): an
address the account signed in from before is locked only by its own failures, so a stranger's guesses lock the
account for strangers, never for its owner at home.

The process's own limits (`ARGON2_SLOTS`, `Policy.busy_wait`, `Policy.sweep_every`) keep a flood of sign-ins
from taking the API's CPU, memory and database pool: two argon2 verifications at a time, a short wait for a
slot, then 503 `busy`.

The clock is injected (`Clock`): the routes read `real_clock`, the tests a fake one. Never `DEMO_NOW`.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

Clock = Callable[[], datetime]

ARGON2_SLOTS = 2  # argon2 verifications at once in the process (64 MiB each), on their own two threads


def real_clock() -> datetime:
    """The wall clock, aware: the gate's only clock in the running API."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class Policy:
    session: timedelta = timedelta(hours=12)  # absolute life of a session
    inactivity: timedelta = timedelta(hours=2)  # without a request; not applied to a remembered session
    remember: timedelta = timedelta(days=30)  # « rester connecté »
    touch_every: timedelta = timedelta(minutes=1)  # `last_seen_at` written at most this often
    max_failures: int = 5  # per account …
    find_time: timedelta = timedelta(minutes=10)  # … within this window …
    ban_time: timedelta = timedelta(minutes=15)  # … lock it this long
    address_max_failures: int = 20  # per address, within `address_window`
    address_window: timedelta = timedelta(minutes=10)
    attempts_kept: timedelta = timedelta(days=30)  # `auth_attempt` rows older than this are swept …
    sweep_every: timedelta = timedelta(minutes=10)  # … at most this often per process, never per attempt
    busy_wait: timedelta = timedelta(seconds=2)  # a sign-in waits this long for an argon2 slot, then 503

    def lifetime(self, remember: bool) -> timedelta:
        return self.remember if remember else self.session

    @property
    def lock_horizon(self) -> timedelta:
        """How far back an account's failures can still matter: a lock needs its newest within `ban_time`."""
        return self.find_time + self.ban_time


def account_locked_until(failures: Sequence[datetime], policy: Policy) -> datetime | None:
    """When the account's lock ends, or None. `failures`: its failed attempts since its last success, newest
    first, at least the `max_failures` newest. Locked when the newest `max_failures` of them fall within
    `find_time`, until `ban_time` after the newest. Refusals while locked are not failures (they are not
    counted), so the lock ends on time."""
    if len(failures) < policy.max_failures:
        return None
    newest, oldest = failures[0], failures[policy.max_failures - 1]
    if newest - oldest > policy.find_time:
        return None
    return newest + policy.ban_time


def address_throttled_until(failures: Sequence[datetime], now: datetime, policy: Policy) -> datetime | None:
    """When the address may try again, or None. `failures`: its failed attempts, newest first. Throttled while
    `address_max_failures` of them fall within the last `address_window`: until the oldest of them leaves."""
    recent = [at for at in failures if at > now - policy.address_window]
    if len(recent) < policy.address_max_failures:
        return None
    return recent[policy.address_max_failures - 1] + policy.address_window


@dataclass(frozen=True)
class SessionTimes:
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    remember: bool


def session_alive(times: SessionTimes, now: datetime, policy: Policy) -> bool:
    """Before its absolute end and, unless remembered, within `inactivity` of its last request."""
    if now >= times.expires_at:
        return False
    return times.remember or now - times.last_seen_at < policy.inactivity


def due_for_touch(times: SessionTimes, now: datetime, policy: Policy) -> bool:
    """`last_seen_at` is rewritten at most once per `touch_every`: one write a minute, not one per request."""
    return now - times.last_seen_at >= policy.touch_every


def seconds_until(moment: datetime, now: datetime) -> int:
    """Whole seconds, rounded up, at least 1: a `Retry-After`."""
    return max(1, math.ceil((moment - now).total_seconds()))
