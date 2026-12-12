"""The gate's store in memory (`app/auth/store.py::AuthStore`), a fake clock, a cheap hasher: what the auth
tests run on, with no database and no wall clock."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher

from app.auth.gate import Gate
from app.auth.passwords import Passwords
from app.auth.policy import Policy, SessionTimes
from app.auth.regulation import KeyedLocks, Regulator
from app.auth.rules import Names
from app.auth.store import Account, NewAccount, Signed
from app.db.models import AttemptOutcome, AuthGroup

START = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


@dataclass
class FakeClock:
    now: datetime = START

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **by: float) -> None:
        self.now += timedelta(**by)


@dataclass
class Attempt:
    username: str
    address: str
    outcome: AttemptOutcome
    at: datetime


@dataclass
class MemoryAuthStore:
    accounts_by_name: dict[str, Account] = field(default_factory=dict)
    sessions: dict[str, tuple[int, SessionTimes]] = field(default_factory=dict)
    attempts: list[Attempt] = field(default_factory=list)
    touches: int = 0
    lookups: int = 0
    sweeps: int = 0
    locks: KeyedLocks = field(default_factory=KeyedLocks)  # `serialized`: the advisory locks' twin

    async def find_account(self, login: str) -> Account | None:
        if login in self.accounts_by_name:
            return self.accounts_by_name[login]
        return next(
            (a for a in self.accounts_by_name.values() if (a.email or "").lower() == login.lower()), None
        )

    async def accounts(self) -> list[Account]:
        return sorted(self.accounts_by_name.values(), key=lambda a: a.username)

    async def add_account(self, new: NewAccount) -> Account:
        account = Account(
            len(self.accounts_by_name) + 1,
            new.username,
            new.display_name,
            new.email,
            new.group,
            new.password_hash,
            new.disabled,
        )
        self.accounts_by_name[new.username] = account
        return account

    async def add_accounts(self, new: list[NewAccount]) -> None:
        for one in new:
            await self.add_account(one)

    async def set_password(self, username: str, password_hash: str) -> bool:
        return self._change(username, password_hash=password_hash)

    async def set_disabled(self, username: str, disabled: bool) -> bool:
        return self._change(username, disabled=disabled)

    def _change(self, username: str, **values: object) -> bool:
        if username not in self.accounts_by_name:
            return False
        self.accounts_by_name[username] = replace(self.accounts_by_name[username], **values)  # type: ignore[arg-type]
        return True

    def _by_id(self, account_id: int) -> Account:
        return next(a for a in self.accounts_by_name.values() if a.id == account_id)

    async def session(self, token_hash: str) -> Signed | None:
        self.lookups += 1
        if token_hash not in self.sessions:
            return None
        account_id, times = self.sessions[token_hash]
        return Signed(times, self._by_id(account_id))

    async def create_session(self, token_hash: str, account_id: int, times: SessionTimes) -> None:
        self.sessions[token_hash] = (account_id, times)

    async def touch(self, token_hash: str, at: datetime) -> None:
        self.touches += 1
        account_id, times = self.sessions[token_hash]
        self.sessions[token_hash] = (account_id, replace(times, last_seen_at=at))

    async def end_session(self, token_hash: str) -> None:
        self.sessions.pop(token_hash, None)

    async def revoke(self, username: str) -> int:
        account = self.accounts_by_name.get(username)
        gone = [h for h, (owner, _) in self.sessions.items() if account and owner == account.id]
        for digest in gone:
            del self.sessions[digest]
        return len(gone)

    async def record(self, username: str, address: str, outcome: AttemptOutcome, at: datetime) -> None:
        self.attempts.append(Attempt(username, address, outcome, at))

    async def account_failures(
        self, username: str, since: datetime, limit: int, address: str | None = None
    ) -> list[datetime]:
        mine = [a for a in self.attempts if a.username == username]
        last_ok = max((a.at for a in mine if a.outcome is AttemptOutcome.OK), default=since)
        failed = [
            a.at
            for a in mine
            if a.outcome is AttemptOutcome.INVALID
            and a.at > max(since, last_ok)
            and (address is None or a.address == address)
        ]
        return sorted(failed, reverse=True)[:limit]

    async def known_good(self, username: str, address: str, since: datetime) -> bool:
        return any(
            a.username == username
            and a.address == address
            and a.outcome is AttemptOutcome.OK
            and a.at > since
            for a in self.attempts
        )

    async def unlock(self, username: str, since: datetime) -> int:
        cleared = [
            a
            for a in self.attempts
            if a.username == username and a.outcome is AttemptOutcome.INVALID and a.at > since
        ]
        self.attempts = [a for a in self.attempts if a not in cleared]
        return len(cleared)

    async def address_failures(self, address: str, since: datetime, limit: int) -> list[datetime]:
        failed = [
            a.at
            for a in self.attempts
            if a.address == address and a.outcome is AttemptOutcome.INVALID and a.at > since
        ]
        return sorted(failed, reverse=True)[:limit]

    async def sweep(
        self, sessions_before: datetime, idle_before: datetime, attempts_before: datetime
    ) -> None:
        self.sweeps += 1
        self.sessions = {
            h: (owner, t)
            for h, (owner, t) in self.sessions.items()
            if t.expires_at > sessions_before and (t.remember or t.last_seen_at > idle_before)
        }
        self.attempts = [a for a in self.attempts if a.at >= attempts_before]

    @asynccontextmanager
    async def serialized(self, *keys: str) -> AsyncIterator[None]:
        async with self.locks.hold(*keys):
            yield


# Cheap argon2id for the tests (the same algorithm and PHC form; 8 MiB of work, not 64)
CHEAP = Passwords(PasswordHasher(time_cost=1, memory_cost=8, parallelism=1))
LOCAL = Names(app="copilot.localhost")
PRODUCTION = Names(app="app.rene.example.invalid", parent="rene.example.invalid", scheme="https")
ADMIN_PASSWORD = "an-invented-admin-pass"
REVIEWER_PASSWORD = "an-invented-reviewer-pass"


async def seeded(store: MemoryAuthStore, passwords: Passwords = CHEAP) -> MemoryAuthStore:
    await store.add_account(
        NewAccount(
            "admin",
            "Camille Admin",
            "admin@cadenza.invalid",
            AuthGroup.ADMINS,
            passwords.hash(ADMIN_PASSWORD),
        )
    )
    await store.add_account(
        NewAccount(
            "reviewer", "Hélène Relecture", None, AuthGroup.REVIEWERS, passwords.hash(REVIEWER_PASSWORD)
        )
    )
    return store


def gate_on(
    store: MemoryAuthStore,
    clock: FakeClock,
    names: Names = LOCAL,
    on: bool = True,
    passwords: Passwords = CHEAP,
    policy: Policy | None = None,
) -> Gate:
    return Gate(
        store=store,
        passwords=passwords,
        clock=clock,
        policy=policy or Policy(),
        names=names,
        on=on,
        regulator=Regulator(),
    )
