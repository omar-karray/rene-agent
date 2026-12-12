"""Where the gate keeps its three tables (ADR-122): one protocol, Postgres behind it (`SqlAuthStore`).

The gate's logic (`gate.py`) reads and writes only through `AuthStore`, so its tests run on an in-memory twin
(`tests/auth/memory.py`) with no database; `tests/auth/test_sql_store.py` runs the same protocol on a real
Postgres when `TEST_DATABASE_URL` names one. Every method is one short statement and its own transaction: a
sign-in's attempt is recorded even when what follows fails. Two exceptions: `add_accounts` writes a whole
import in one transaction (all or nothing), and `serialized` holds a transaction open for its Postgres
advisory locks, so that two processes signing in to one account take turns (`gate.sign_in`).

The forward's fast path is `session`: one lookup on the primary key (the token's SHA-256) joined to its
account, no argon2, no write; `touch` writes `last_seen_at` at most once a minute (`policy.due_for_touch`).
"""

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import Select, delete, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.auth.policy import SessionTimes
from app.db.models import AttemptOutcome, AuthAccount, AuthAttempt, AuthGroup, AuthSession


@dataclass(frozen=True)
class Account:
    id: int
    username: str
    display_name: str | None
    email: str | None
    group: AuthGroup
    password_hash: str
    disabled: bool


@dataclass(frozen=True)
class NewAccount:
    username: str
    display_name: str | None
    email: str | None
    group: AuthGroup
    password_hash: str
    disabled: bool = False


LOCK_CLASS = 122  # the advisory locks' first key: the sign-in's (ADR-122), apart from any other lock


@dataclass(frozen=True)
class Signed:
    """A session found by its token's hash, with its account."""

    times: SessionTimes
    account: Account


class AuthStore(Protocol):
    # ── accounts ──
    async def find_account(self, login: str) -> Account | None:
        """The account whose username is `login`, else whose e-mail is (any case); disabled ones included."""
        ...

    async def accounts(self) -> list[Account]:
        """Every account, by username."""
        ...

    async def add_account(self, new: NewAccount) -> Account: ...

    async def add_accounts(self, new: list[NewAccount]) -> None:
        """Every one of them, in one transaction: all or none (the import)."""
        ...

    async def set_password(self, username: str, password_hash: str) -> bool:
        """False when there is no such account."""
        ...

    async def set_disabled(self, username: str, disabled: bool) -> bool: ...

    # ── sessions ──
    async def session(self, token_hash: str) -> Signed | None: ...

    async def create_session(self, token_hash: str, account_id: int, times: SessionTimes) -> None: ...

    async def touch(self, token_hash: str, at: datetime) -> None: ...

    async def end_session(self, token_hash: str) -> None: ...

    async def revoke(self, username: str) -> int:
        """Every session of that account deleted; how many."""
        ...

    # ── attempts ──
    async def record(self, username: str, address: str, outcome: AttemptOutcome, at: datetime) -> None: ...

    async def account_failures(
        self, username: str, since: datetime, limit: int, address: str | None = None
    ) -> list[datetime]:
        """The `invalid` attempts on `username` after `since` and after its last success, newest first; only
        those from `address` when one is given (a « known good » address's own lock)."""
        ...

    async def known_good(self, username: str, address: str, since: datetime) -> bool:
        """Whether `username` signed in successfully from `address` after `since`."""
        ...

    async def unlock(self, username: str, since: datetime) -> int:
        """The `invalid` attempts on `username` after `since` deleted (its lock lifted); how many."""
        ...

    async def address_failures(self, address: str, since: datetime, limit: int) -> list[datetime]:
        """The `invalid` attempts from `address` after `since`, newest first."""
        ...

    async def sweep(
        self, sessions_before: datetime, idle_before: datetime, attempts_before: datetime
    ) -> None:
        """Ended sessions out (expired, or idle and not remembered), old attempts out."""
        ...

    def serialized(self, *keys: str) -> AbstractAsyncContextManager[None]:
        """Held while one sign-in checks, verifies and records: no other process holding one of `keys` runs
        meanwhile (the in-process turn is `regulation.KeyedLocks`)."""
        ...


def account_of(row: AuthAccount) -> Account:
    return Account(
        id=row.id,
        username=row.username,
        display_name=row.display_name,
        email=row.email,
        group=row.group_name,
        password_hash=row.password_hash,
        disabled=row.disabled,
    )


def row_of(new: NewAccount) -> AuthAccount:
    return AuthAccount(
        username=new.username,
        display_name=new.display_name,
        email=new.email,
        group_name=new.group,
        password_hash=new.password_hash,
        disabled=new.disabled,
    )


def times_of(row: AuthSession) -> SessionTimes:
    return SessionTimes(
        created_at=row.created_at,
        last_seen_at=row.last_seen_at,
        expires_at=row.expires_at,
        remember=row.remember,
    )


class SqlAuthStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.sessions = sessions

    async def find_account(self, login: str) -> Account | None:
        query = (
            select(AuthAccount)
            .where(or_(AuthAccount.username == login, func.lower(AuthAccount.email) == login.lower()))
            .order_by((AuthAccount.username == login).desc())
            .limit(1)
        )
        async with self.sessions() as db:
            row = await db.scalar(query)
        return account_of(row) if row else None

    async def accounts(self) -> list[Account]:
        async with self.sessions() as db:
            rows = await db.scalars(select(AuthAccount).order_by(AuthAccount.username))
            return [account_of(row) for row in rows]

    async def add_account(self, new: NewAccount) -> Account:
        row = row_of(new)
        async with self.sessions() as db:
            db.add(row)
            await db.commit()
            await db.refresh(row)
        return account_of(row)

    async def add_accounts(self, new: list[NewAccount]) -> None:
        async with self.sessions() as db:
            db.add_all([row_of(one) for one in new])
            await db.commit()

    async def _update_account(self, username: str, **values: object) -> bool:
        async with self.sessions() as db:
            changed = await db.execute(
                update(AuthAccount).where(AuthAccount.username == username).values(**values)
            )
            await db.commit()
        return bool(changed.rowcount)  # type: ignore[attr-defined]

    async def set_password(self, username: str, password_hash: str) -> bool:
        return await self._update_account(username, password_hash=password_hash)

    async def set_disabled(self, username: str, disabled: bool) -> bool:
        return await self._update_account(username, disabled=disabled)

    async def session(self, token_hash: str) -> Signed | None:
        query = select(AuthSession, AuthAccount).join(AuthAccount).where(AuthSession.token_hash == token_hash)
        async with self.sessions() as db:
            found = (await db.execute(query)).first()
        return Signed(times_of(found[0]), account_of(found[1])) if found else None

    async def create_session(self, token_hash: str, account_id: int, times: SessionTimes) -> None:
        async with self.sessions() as db:
            db.add(
                AuthSession(
                    token_hash=token_hash,
                    account_id=account_id,
                    remember=times.remember,
                    created_at=times.created_at,
                    last_seen_at=times.last_seen_at,
                    expires_at=times.expires_at,
                )
            )
            await db.commit()

    async def touch(self, token_hash: str, at: datetime) -> None:
        async with self.sessions() as db:
            await db.execute(
                update(AuthSession).where(AuthSession.token_hash == token_hash).values(last_seen_at=at)
            )
            await db.commit()

    async def end_session(self, token_hash: str) -> None:
        async with self.sessions() as db:
            await db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash))
            await db.commit()

    async def revoke(self, username: str) -> int:
        mine = select(AuthAccount.id).where(AuthAccount.username == username).scalar_subquery()
        async with self.sessions() as db:
            gone = await db.execute(delete(AuthSession).where(AuthSession.account_id == mine))
            await db.commit()
        return int(gone.rowcount)  # type: ignore[attr-defined]

    async def record(self, username: str, address: str, outcome: AttemptOutcome, at: datetime) -> None:
        async with self.sessions() as db:
            db.add(AuthAttempt(at=at, username=username, address=address, outcome=outcome))
            await db.commit()

    async def account_failures(
        self, username: str, since: datetime, limit: int, address: str | None = None
    ) -> list[datetime]:
        last_ok = (
            select(func.max(AuthAttempt.at))
            .where(AuthAttempt.username == username, AuthAttempt.outcome == AttemptOutcome.OK)
            .scalar_subquery()
        )
        query = (
            select(AuthAttempt.at)
            .where(
                AuthAttempt.username == username,
                AuthAttempt.outcome == AttemptOutcome.INVALID,
                AuthAttempt.at > since,
                AuthAttempt.at > func.coalesce(last_ok, since),
            )
            .order_by(AuthAttempt.at.desc())
            .limit(limit)
        )
        if address is not None:
            query = query.where(AuthAttempt.address == address)
        return await self._times(query)

    async def known_good(self, username: str, address: str, since: datetime) -> bool:
        succeeded = exists().where(
            AuthAttempt.username == username,
            AuthAttempt.address == address,
            AuthAttempt.outcome == AttemptOutcome.OK,
            AuthAttempt.at > since,
        )
        async with self.sessions() as db:
            return bool(await db.scalar(select(succeeded)))

    async def unlock(self, username: str, since: datetime) -> int:
        failures = delete(AuthAttempt).where(
            AuthAttempt.username == username,
            AuthAttempt.outcome == AttemptOutcome.INVALID,
            AuthAttempt.at > since,
        )
        async with self.sessions() as db:
            gone = await db.execute(failures)
            await db.commit()
        return int(gone.rowcount)  # type: ignore[attr-defined]

    async def address_failures(self, address: str, since: datetime, limit: int) -> list[datetime]:
        query = (
            select(AuthAttempt.at)
            .where(
                AuthAttempt.address == address,
                AuthAttempt.outcome == AttemptOutcome.INVALID,
                AuthAttempt.at > since,
            )
            .order_by(AuthAttempt.at.desc())
            .limit(limit)
        )
        return await self._times(query)

    async def _times(self, query: Select[datetime]) -> list[datetime]:
        async with self.sessions() as db:
            return list(await db.scalars(query))

    async def sweep(
        self, sessions_before: datetime, idle_before: datetime, attempts_before: datetime
    ) -> None:
        ended = or_(
            AuthSession.expires_at <= sessions_before,
            (AuthSession.last_seen_at <= idle_before) & AuthSession.remember.is_(False),
        )
        async with self.sessions() as db:
            await db.execute(delete(AuthSession).where(ended))
            await db.execute(delete(AuthAttempt).where(AuthAttempt.at < attempts_before))
            await db.commit()

    @asynccontextmanager
    async def serialized(self, *keys: str) -> AsyncIterator[None]:
        """`pg_advisory_xact_lock(122, hashtext(key))` per key, sorted, in one transaction held until the
        block ends: its commit releases them. A hash collision only makes two keys take turns."""
        async with self.sessions() as db, db.begin():
            for key in sorted(set(keys)):
                await db.execute(select(func.pg_advisory_xact_lock(LOCK_CLASS, func.hashtext(key))))
            yield
