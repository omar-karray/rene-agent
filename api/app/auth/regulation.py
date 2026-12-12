"""The sign-in's process-wide regulation (ADR-122, the security review of 2026-12-12): what one API process
shares between every sign-in, so a burst of them can neither outrun the lock nor take the process down.

- `KeyedLocks`: one `asyncio.Lock` per account and per address. A sign-in holds both from its re-check of the
  lock and the throttle to the record of its outcome, so fifty parallel tries on one account run one after
  the other: the first five verify, the rest find the account locked. Made on demand, dropped when nobody
  holds or waits for them (a flood of invented names leaves nothing behind). Always taken in one order (the
  keys sorted: `account:…` before `address:…`), so two sign-ins never wait for each other in a circle.
  The SQL store adds a Postgres advisory lock on the same keys (`store.serialized`) for a second process;
  these in-process locks come first, so waiting sign-ins wait here and not on the database pool.
- `Slots`: at most `ARGON2_SLOTS` verifications at once, on the regulator's own small thread pool (not the
  event loop's default one, which the rest of the API shares). A sign-in waits `Policy.busy_wait` for a slot,
  then is refused `busy` (503 + `Retry-After`): a queue with an end, not an unbounded one.
- `UnknownNames`: the failures on names no account has, in memory. Attempts store such a name as `<unknown>`,
  never what was typed (it may be a password typed in the wrong field), but a name nobody has must lock like a
  real one after five failures, or the lock would tell which names exist.
- `sweep_due`: the store's sweep (ended sessions, old attempts) at most once per `Policy.sweep_every`, never
  on every attempt.
"""

import asyncio
import hashlib
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import cached_property

from app.auth.policy import ARGON2_SLOTS


class Busy(Exception):
    """No turn (the keys' locks, an argon2 slot) within `Policy.busy_wait`: the sign-in answers 503 `busy`."""


class KeyedLocks:
    def __init__(self) -> None:
        self._locks: dict[str, tuple[asyncio.Lock, int]] = {}  # key → (its lock, holders and waiters)

    def __len__(self) -> int:
        return len(self._locks)

    @asynccontextmanager
    async def hold(self, *keys: str) -> AsyncIterator[None]:
        async with AsyncExitStack() as held:
            for key in sorted(set(keys)):
                await held.enter_async_context(self._one(key))
            yield

    @asynccontextmanager
    async def _one(self, key: str) -> AsyncIterator[None]:
        lock, users = self._locks.get(key) or (asyncio.Lock(), 0)
        self._locks[key] = (lock, users + 1)
        try:
            async with lock:
                yield
        finally:
            lock, users = self._locks[key]
            if users == 1:
                del self._locks[key]
            else:
                self._locks[key] = (lock, users - 1)


class Slots:
    """A semaphore of `size`, remade when the event loop changes (one loop in the API; one per test)."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._loop: asyncio.AbstractEventLoop | None = None
        self._semaphore = asyncio.Semaphore(size)

    def semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        if loop is not self._loop:
            self._loop, self._semaphore = loop, asyncio.Semaphore(self.size)
        return self._semaphore


def name_key(typed: str) -> str:
    """An unknown name as the regulator keeps it: its SHA-256, never the text."""
    return hashlib.sha256(typed.encode()).hexdigest()


class UnknownNames:
    """Failures per unknown name, newest first, within `horizon`; at most `capacity` names (oldest out)."""

    def __init__(self, capacity: int = 10_000) -> None:
        self.capacity = capacity
        self._failures: OrderedDict[str, list[datetime]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._failures)

    def failures(self, typed: str) -> list[datetime]:
        return list(self._failures.get(name_key(typed), []))

    def fail(self, typed: str, at: datetime, horizon: timedelta, keep: int) -> None:
        key = name_key(typed)
        recent = [when for when in self._failures.pop(key, []) if when > at - horizon]
        self._failures[key] = [at, *recent][:keep]
        while len(self._failures) > self.capacity:
            self._failures.popitem(last=False)


@dataclass
class Regulator:
    slots: int = ARGON2_SLOTS
    locks: KeyedLocks = field(default_factory=KeyedLocks)
    unknown: UnknownNames = field(default_factory=UnknownNames)
    last_sweep: datetime | None = None

    @cached_property
    def _slots(self) -> Slots:
        return Slots(self.slots)

    @cached_property
    def executor(self) -> ThreadPoolExecutor:
        return ThreadPoolExecutor(max_workers=self.slots, thread_name_prefix="argon2")

    @asynccontextmanager
    async def turn(self, wait: timedelta, *keys: str) -> AsyncIterator[None]:
        """The sign-in's turn: its keys' locks, then an argon2 slot, both within `wait`, else `Busy`."""
        async with AsyncExitStack() as held:
            try:
                async with asyncio.timeout(wait.total_seconds()):
                    await held.enter_async_context(self.locks.hold(*keys))
                    semaphore = self._slots.semaphore()
                    await semaphore.acquire()
            except TimeoutError:
                raise Busy from None
            held.callback(semaphore.release)
            yield

    async def run(self, work: Callable[[], bool]) -> bool:
        """`work` (one argon2 verification) on the regulator's own threads."""
        return await asyncio.get_running_loop().run_in_executor(self.executor, work)

    def sweep_due(self, now: datetime, every: timedelta) -> bool:
        """True at most once per `every`: the caller sweeps then."""
        if self.last_sweep is not None and now - self.last_sweep < every:
            return False
        self.last_sweep = now
        return True
