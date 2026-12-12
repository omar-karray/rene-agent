"""The sign-in under load and under attack (app/auth/gate.py, regulation.py; the security review of
2026-12-12): parallel tries take turns, argon2 runs two at a time on its own threads, a full queue answers
503, the sweep stays off the hot path, a stranger cannot lock the owner out, refusals write nothing, an
unknown name is stored as `<unknown>` yet locks like a real one, and a new sign-in ends the session it
replaces."""

import asyncio
import threading
import time
from dataclasses import dataclass, field
from datetime import timedelta

from app.auth.gate import UNKNOWN, Refusal, Refused, SignedIn, sign_in, signed_in, token_hash
from app.auth.passwords import Passwords
from app.auth.policy import ARGON2_SLOTS, Policy
from app.db.models import AttemptOutcome
from tests.auth.memory import ADMIN_PASSWORD, CHEAP, FakeClock, MemoryAuthStore, gate_on, seeded
from tests.auth.support import stand

WRONG = "a-wrong-password-here"
HOME, STRANGER = "198.51.100.7", "203.0.113.9"


@dataclass
class Slow(Passwords):
    """The cheap hasher, made slow and watched: how many verifications ran, how many at once at most, and on
    which threads."""

    delay: float = 0.02
    calls: int = 0
    running: int = 0
    most: int = 0
    threads: set[str] = field(default_factory=set)
    guard: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        super().__init__(CHEAP.hasher)

    def check(self, digest: str | None, password: str) -> bool:
        with self.guard:
            self.calls += 1
            self.running += 1
            self.most = max(self.most, self.running)
            self.threads.add(threading.current_thread().name)
        try:
            time.sleep(self.delay)
            return super().check(digest, password)
        finally:
            with self.guard:
                self.running -= 1


def run_burst(
    slow: Slow, tries: list[tuple[str, str, str]], policy: Policy | None = None
) -> tuple[list[SignedIn | Refused], MemoryAuthStore]:
    """`tries` (login, password, address), all at once, on one gate with a slow hasher."""

    async def go() -> tuple[list[SignedIn | Refused], MemoryAuthStore]:
        store = await seeded(MemoryAuthStore())
        gate = gate_on(store, FakeClock(), passwords=slow, policy=policy)
        outcomes = await asyncio.gather(*(sign_in(gate, name, pw, False, at) for name, pw, at in tries))
        return list(outcomes), store

    return asyncio.run(go())


def codes(outcomes: list[SignedIn | Refused]) -> list[str]:
    return [o.code.value if isinstance(o, Refused) else "ok" for o in outcomes]


# ── 1. parallel tries take turns ─────────────────────────────────────────────────────────────────────────


def test_fifty_parallel_tries_on_one_account_verify_five_times_and_find_it_locked() -> None:
    slow = Slow()
    outcomes, store = run_burst(slow, [("admin", WRONG, f"192.0.2.{i}") for i in range(50)])
    policy = Policy()
    assert slow.calls == policy.max_failures  # five argon2 verifications, not fifty
    assert codes(outcomes).count("invalid") == policy.max_failures
    assert codes(outcomes).count("locked") == 50 - policy.max_failures
    assert len(store.attempts) == policy.max_failures  # the refusals are not recorded
    assert len(store.locks) == 0  # the store's per-key locks are gone once released


def test_fifty_parallel_tries_from_one_address_verify_twenty_times_and_find_it_throttled() -> None:
    slow = Slow()
    outcomes, _ = run_burst(slow, [(f"guess-{i}", WRONG, STRANGER) for i in range(50)])  # one try per name
    policy = Policy()
    assert slow.calls == policy.address_max_failures
    assert codes(outcomes).count("invalid") == policy.address_max_failures
    assert codes(outcomes).count("throttled") == 50 - policy.address_max_failures


# ── 2. argon2 two at a time, on its own threads; a full queue answers 503 ────────────────────────────────


def test_argon2_runs_at_most_two_at_a_time_on_the_regulators_own_threads() -> None:
    slow = Slow(delay=0.03)
    outcomes, _ = run_burst(slow, [(f"name-{i}", WRONG, f"192.0.2.{i}") for i in range(12)])
    assert codes(outcomes) == ["invalid"] * 12 and slow.calls == 12
    assert slow.most == ARGON2_SLOTS == 2
    assert slow.threads and all(
        name.startswith("argon2") for name in slow.threads
    )  # not asyncio's default pool


def test_a_full_queue_answers_busy_rather_than_waiting_without_end() -> None:
    slow = Slow(delay=0.2)
    quick = Policy(busy_wait=timedelta(milliseconds=50))
    outcomes, store = run_burst(slow, [(f"name-{i}", WRONG, f"192.0.2.{i}") for i in range(10)], quick)
    busy = [o for o in outcomes if isinstance(o, Refused) and o.code is Refusal.BUSY]
    assert len(busy) == 10 - ARGON2_SLOTS and slow.calls == ARGON2_SLOTS
    assert all(o.retry_after == 1 for o in busy)
    assert len(store.attempts) == ARGON2_SLOTS  # a busy answer is no failure: nothing recorded


def test_the_route_answers_busy_with_503_and_retry_after() -> None:
    with stand() as s:
        object.__setattr__(s.gate, "policy", Policy(busy_wait=timedelta(seconds=1)))
        s.gate.regulator.slots = 0  # no slot at all: the sign-in waits its second, then is refused
        answer = s.sign_in("admin", ADMIN_PASSWORD)
    assert (answer.status_code, answer.json()) == (503, {"code": "busy", "retry_after": 1})
    assert answer.headers["retry-after"] == "1" and "set-cookie" not in answer.headers


def test_the_sweep_runs_once_per_ten_minutes_not_on_every_attempt() -> None:
    with stand() as s:
        for _ in range(8):
            s.sign_in("nobody-here", WRONG)
            s.clock.advance(seconds=30)
        assert s.store.sweeps == 1  # four minutes of tries: one sweep
        s.clock.advance(minutes=7)
        s.sign_in("nobody-here", WRONG)
        assert s.store.sweeps == 2


# ── 3. a stranger cannot lock the owner out ──────────────────────────────────────────────────────────────


def test_a_strangers_failures_never_lock_the_owner_out_of_an_address_known_good() -> None:
    async def go() -> None:
        store, clock = await seeded(MemoryAuthStore()), FakeClock()
        gate = gate_on(store, clock)
        assert isinstance(await sign_in(gate, "admin", ADMIN_PASSWORD, False, HOME), SignedIn)  # known good
        clock.advance(hours=1)
        for _ in range(5):  # a stranger, elsewhere
            await sign_in(gate, "admin", WRONG, False, STRANGER)
        assert await sign_in(gate, "admin", ADMIN_PASSWORD, False, STRANGER) == Refused(Refusal.LOCKED, 900)
        assert await sign_in(gate, "admin", ADMIN_PASSWORD, False, "192.0.2.50") == Refused(
            Refusal.LOCKED, 900
        )
        assert isinstance(await sign_in(gate, "admin", ADMIN_PASSWORD, False, HOME), SignedIn)  # the owner
        # yet the owner's own failures at home still lock home
        clock.advance(seconds=1)
        for _ in range(5):
            await sign_in(gate, "admin", WRONG, False, HOME)
        assert (await sign_in(gate, "admin", ADMIN_PASSWORD, False, HOME)).code is Refusal.LOCKED  # type: ignore[union-attr]

    asyncio.run(go())


def test_an_address_is_known_good_only_for_the_attempts_kept() -> None:
    async def go() -> None:
        store, clock = await seeded(MemoryAuthStore()), FakeClock()
        gate = gate_on(store, clock)
        await sign_in(gate, "admin", ADMIN_PASSWORD, False, HOME)
        clock.advance(days=31)  # its success is older than the thirty days kept
        for _ in range(5):
            await sign_in(gate, "admin", WRONG, False, STRANGER)
        assert (await sign_in(gate, "admin", ADMIN_PASSWORD, False, HOME)).code is Refusal.LOCKED  # type: ignore[union-attr]

    asyncio.run(go())


# ── 8 and 10. what attempts store ────────────────────────────────────────────────────────────────────────


def test_an_unknown_name_is_stored_as_unknown_never_as_typed_and_locks_like_a_real_one() -> None:
    typed = "my-secret-password-in-the-wrong-field"
    with stand() as s:
        answers = [s.sign_in(typed, WRONG) for _ in range(6)]
        assert [a.status_code for a in answers] == [401] * 5 + [
            429
        ]  # like a real account: locked at the sixth
        assert answers[-1].json() == {"code": "locked", "retry_after": 900}
        assert {a.username for a in s.store.attempts} == {UNKNOWN}
        assert len(s.store.attempts) == 5  # the refusal is not recorded
        assert typed not in repr(s.store.attempts) and typed not in repr(s.gate.regulator.unknown._failures)
        assert (
            s.sign_in("another-unknown-name", WRONG).status_code == 401
        )  # each unknown name has its own count


def test_throttled_refusals_are_not_recorded() -> None:
    with stand() as s:
        for i in range(20):
            s.sign_in(f"guess-{i}", WRONG)
        for _ in range(30):
            assert s.sign_in("admin", ADMIN_PASSWORD).json()["code"] == "throttled"
        assert len(s.store.attempts) == 20 and {a.outcome for a in s.store.attempts} == {
            AttemptOutcome.INVALID
        }


def test_attempts_are_kept_thirty_days() -> None:
    assert Policy().attempts_kept == timedelta(days=30)


# ── 11. a new sign-in replaces the session behind the cookie sent ────────────────────────────────────────


def test_a_new_sign_in_ends_the_session_behind_the_cookie_the_browser_presents() -> None:
    with stand() as s:
        old = s.token("admin", ADMIN_PASSWORD)
        again = s.client.post(
            "/auth/sign-in",
            json={"username": "reviewer", "password": "an-invented-reviewer-pass"},
            headers={**s.origin, "Cookie": f"{s.cookie}={old}"},
        )
        assert again.status_code == 200
        assert token_hash(old) not in s.store.sessions and len(s.store.sessions) == 1
        assert asyncio.run(signed_in(s.gate, old)) is None
        assert s.forward("copilot.localhost", "/api/home", old).status_code == 401
