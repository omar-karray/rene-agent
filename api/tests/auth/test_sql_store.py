"""The gate's SQL store (app/auth/store.py::SqlAuthStore) on a real Postgres: the queries the in-memory twin
stands in for everywhere else. The `last_ok` subquery, the « known good » address, `unlock`, `sweep`,
`revoke`, time zones, the e-mail found in any case, the import's one transaction, and the advisory locks that
make two processes take turns (the security review of 2026-12-12).

Skipped by `make test`, which stays offline: it runs only when `TEST_DATABASE_URL` names a database at 0035 or
later whose name contains `test` (a copy of the local stack's). Its rows use names and addresses no real one
has (`sqltest-…`, 192.0.2.0/24) and dates in 1999 for the sweep, and are removed at the end; it never touches
another row.

    TEST_DATABASE_URL=postgresql+psycopg://user@host/copilot_test uv run pytest tests/auth/test_sql_store.py
"""

import asyncio
import os
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.auth.gate import Refusal, Refused, sign_in
from app.auth.policy import Policy, SessionTimes, real_clock
from app.auth.store import NewAccount, SqlAuthStore
from app.db.models import AttemptOutcome, AuthAccount, AuthAttempt, AuthGroup
from tests.auth.memory import CHEAP, gate_on
from tests.auth.test_regulation import Slow

URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="needs TEST_DATABASE_URL (a copy of the stack's database)")

AT = datetime(2026, 12, 12, 9, 0, tzinfo=UTC)
PARIS = timezone(timedelta(hours=1))
OLD = datetime(1999, 6, 1, tzinfo=UTC)  # before any real row: what the sweep may remove
HOME, AWAY = "192.0.2.10", "192.0.2.20"


@asynccontextmanager
async def store_on_postgres() -> AsyncIterator[tuple[SqlAuthStore, str]]:
    """A store on the test database and a fresh name prefix; every row under that prefix removed after."""
    assert "test" in (make_url(URL).database or ""), "the database's name must contain « test »"
    engine = create_async_engine(URL, pool_size=5)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    prefix = f"sqltest-{uuid.uuid4().hex[:8]}"
    try:
        yield SqlAuthStore(sessions), prefix
    finally:
        async with sessions() as db:
            await db.execute(delete(AuthAttempt).where(AuthAttempt.username.startswith(prefix)))
            # an account's sessions go with it (ON DELETE CASCADE)
            await db.execute(delete(AuthAccount).where(AuthAccount.username.startswith(prefix)))
            await db.commit()
        await engine.dispose()


def on_postgres(test: Callable[[SqlAuthStore, str], Awaitable[None]]) -> None:
    async def go() -> None:
        async with store_on_postgres() as (store, prefix):
            await test(store, prefix)

    asyncio.run(go())


DIGEST = "$argon2id$v=19$m=8,t=1,p=1$c2FsdA$aGFzaA"


def account(name: str, email: str | None = None, disabled: bool = False) -> NewAccount:
    return NewAccount(name, None, email, AuthGroup.REVIEWERS, DIGEST, disabled)


def test_an_account_is_found_by_username_first_then_by_e_mail_in_any_case() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        await store.add_account(account(f"{p}-a", f"{p}-a@example.invalid"))
        found = await store.find_account(f"{p.upper()}-A@EXAMPLE.invalid")
        assert found is not None and found.username == f"{p}-a"
        # a username that is someone else's e-mail: the username wins
        await store.add_account(account(f"{p}-b@example.invalid"))
        await store.add_account(account(f"{p}-c", f"{p}-b@example.invalid"))
        assert (await store.find_account(f"{p}-b@example.invalid")).username == f"{p}-b@example.invalid"  # type: ignore[union-attr]

    on_postgres(test)


def test_failures_count_after_the_last_success_and_per_address_when_asked() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        name = f"{p}-a"
        for minutes, outcome, address in [
            (0, AttemptOutcome.INVALID, AWAY),
            (1, AttemptOutcome.INVALID, AWAY),
            (2, AttemptOutcome.OK, HOME),  # the last success: what came before no longer counts
            (3, AttemptOutcome.INVALID, AWAY),
            (4, AttemptOutcome.INVALID, HOME),
            (5, AttemptOutcome.LOCKED, AWAY),  # an old row's outcome: never a failure
        ]:
            await store.record(name, address, outcome, AT + timedelta(minutes=minutes))
        since, third, fourth = AT - timedelta(hours=1), AT + timedelta(minutes=3), AT + timedelta(minutes=4)
        assert await store.account_failures(name, since, 10) == [fourth, third]
        assert await store.account_failures(name, since, 1) == [fourth]  # newest first, limited
        assert await store.account_failures(name, since, 10, HOME) == [fourth]
        assert await store.account_failures(name, third, 10) == [fourth]
        # no success at all: coalesce falls back to `since`
        await store.record(f"{p}-b", AWAY, AttemptOutcome.INVALID, AT)
        assert await store.account_failures(f"{p}-b", since, 10) == [AT]
        assert third in await store.address_failures(AWAY, since, 50)

    on_postgres(test)


def test_times_compare_the_same_whatever_the_time_zone_they_were_written_in() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        name = f"{p}-a"
        paris = AT.astimezone(PARIS)  # 10:00 in Paris: 09:00 UTC
        await store.record(name, HOME, AttemptOutcome.INVALID, paris)
        failures = await store.account_failures(name, AT - timedelta(seconds=1), 5)
        assert failures == [AT] and failures[0].tzinfo is not None  # aware, the same instant
        assert await store.account_failures(name, AT.astimezone(PARIS), 5) == []  # `since` is exclusive

    on_postgres(test)


def test_an_address_is_known_good_after_a_success_from_it_within_the_window() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        name = f"{p}-a"
        await store.record(name, HOME, AttemptOutcome.OK, AT)
        await store.record(name, AWAY, AttemptOutcome.INVALID, AT)
        assert await store.known_good(name, HOME, AT - timedelta(days=30))
        assert not await store.known_good(name, AWAY, AT - timedelta(days=30))  # a failure is not a success
        assert not await store.known_good(name, HOME, AT)  # older than the window
        assert not await store.known_good(f"{p}-other", HOME, AT - timedelta(days=30))

    on_postgres(test)


def test_unlock_deletes_only_the_recent_failures_of_that_account() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        name, other = f"{p}-a", f"{p}-b"
        for minutes in range(5):
            await store.record(name, AWAY, AttemptOutcome.INVALID, AT + timedelta(minutes=minutes))
        await store.record(name, AWAY, AttemptOutcome.INVALID, AT - timedelta(hours=2))  # long ago: kept
        await store.record(name, HOME, AttemptOutcome.OK, AT - timedelta(hours=3))
        await store.record(other, AWAY, AttemptOutcome.INVALID, AT)
        assert await store.unlock(name, AT - timedelta(minutes=25)) == 5
        assert await store.account_failures(name, AT - timedelta(minutes=25), 10) == []
        assert await store.account_failures(name, AT - timedelta(days=1), 10) == [AT - timedelta(hours=2)]
        assert await store.account_failures(other, AT - timedelta(days=1), 10) == [AT]

    on_postgres(test)


def test_sweep_removes_ended_sessions_and_old_attempts_and_revoke_ends_one_accounts() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        mine = await store.add_account(account(f"{p}-a"))
        hour = timedelta(hours=1)
        old = {
            "expired": SessionTimes(OLD - 10 * hour, OLD - 2 * hour, OLD - hour, False),
            "idle": SessionTimes(OLD - 10 * hour, OLD - 5 * hour, OLD + 1000 * 24 * hour, False),
            "idle-remembered": SessionTimes(OLD - 10 * hour, OLD - 5 * hour, OLD + 1000 * 24 * hour, True),
        }
        for token, times in old.items():
            await store.create_session(f"{p}-{token}", mine.id, times)
        await store.record(f"{p}-a", AWAY, AttemptOutcome.INVALID, OLD - hour)
        await store.record(f"{p}-a", AWAY, AttemptOutcome.INVALID, OLD + hour)
        await store.sweep(sessions_before=OLD, idle_before=OLD - 4 * hour, attempts_before=OLD)
        assert await store.session(f"{p}-expired") is None and await store.session(f"{p}-idle") is None
        assert await store.session(f"{p}-idle-remembered") is not None  # remembered: no inactivity limit
        assert await store.account_failures(f"{p}-a", OLD - 2 * hour, 10) == [OLD + hour]
        await store.create_session(f"{p}-live", mine.id, SessionTimes(AT, AT, AT + hour, False))
        assert await store.revoke(f"{p}-a") == 2  # the remembered one and the live one
        assert await store.revoke(f"{p}-nobody") == 0

    on_postgres(test)


def test_an_import_is_written_in_one_transaction_disabled_included() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        await store.add_accounts([account(f"{p}-a"), account(f"{p}-b", disabled=True)])
        assert (await store.find_account(f"{p}-b")).disabled  # type: ignore[union-attr]
        with pytest.raises(IntegrityError):  # the second breaks the username CHECK: the first is not kept
            await store.add_accounts([account(f"{p}-c"), account(f"{p}-with space")])
        assert await store.find_account(f"{p}-c") is None

    on_postgres(test)


def test_serialized_makes_two_holders_of_one_key_take_turns_and_lets_other_keys_run() -> None:
    async def test(store: SqlAuthStore, p: str) -> None:
        order: list[str] = []

        async def hold(name: str, key: str, wait: float) -> None:
            async with store.serialized(f"account:{p}-{key}", f"address:{HOME}-{p}"):
                order.append(f"{name} in")
                await asyncio.sleep(wait)
                order.append(f"{name} out")

        await asyncio.gather(hold("first", "same", 0.3), asyncio.sleep(0.05))
        order.clear()
        first = asyncio.create_task(hold("first", "same", 0.3))
        await asyncio.sleep(0.1)
        await hold("second", "same", 0)  # waits for the first's commit
        await first
        assert order == ["first in", "first out", "second in", "second out"]

        order.clear()

        async def apart(name: str, key: str, wait: float) -> None:
            async with store.serialized(f"account:{p}-{key}"):
                order.append(f"{name} in")
                await asyncio.sleep(wait)
                order.append(f"{name} out")

        first = asyncio.create_task(apart("first", "one", 0.3))
        await asyncio.sleep(0.1)
        await apart("second", "two", 0)  # another key: no wait
        await first
        assert order == ["first in", "second in", "second out", "first out"]

    on_postgres(test)


def test_two_processes_signing_in_at_once_still_verify_five_times() -> None:
    """Two gates with their own regulators (two API processes) on one database: their in-process locks do not
    see each other, so only the advisory locks make the fifty tries take turns."""

    async def test(store: SqlAuthStore, p: str) -> None:
        slow = Slow(delay=0.02)
        await store.add_account(
            NewAccount(f"{p}-admin", None, None, AuthGroup.ADMINS, CHEAP.hash("right-one"))
        )
        gates = [gate_on(store, real_clock, passwords=slow) for _ in range(2)]  # type: ignore[arg-type]
        tries = [sign_in(gates[i % 2], f"{p}-admin", "a-wrong-one", False, f"{p}-{i}") for i in range(50)]
        outcomes = await asyncio.gather(*tries)
        codes = [o.code for o in outcomes if isinstance(o, Refused)]
        assert slow.calls == Policy().max_failures == codes.count(Refusal.INVALID)
        # the rest find the account locked, or, queued past `busy_wait` behind the database's turns, busy
        assert len(codes) == 50 and set(codes) <= {Refusal.INVALID, Refusal.LOCKED, Refusal.BUSY}
        assert codes.count(Refusal.LOCKED) > 0

    on_postgres(test)
