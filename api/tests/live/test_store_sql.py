"""The run work log on a real Postgres (R7, ADR-126): the writer's batched inserts (`SqlWorkSink`), the
snapshot's « now » (only the runs going on: unfinished and their lock held) and its window on the database's
clock, the stream's rows after an id, the closed vocabularies, and the rows going with their run.

Skipped by `make test`, which stays offline: it runs only when `TEST_DATABASE_URL` names a database at 0037 or
later whose name contains `test` (a copy of the local stack's). Its runs and rows use ids far above any real
one and are removed at the end (the rows with their runs); it never touches another row.

    TEST_DATABASE_URL=postgresql+psycopg://user@host/copilot_test uv run pytest tests/live/test_store_sql.py
"""

import asyncio
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import pytest
from sqlalchemy import delete, func, insert, make_url, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.models import Run, RunWork
from app.db.runs import RUN_LOCK_SPACE
from app.live.store import Focus, SqlLiveWorkStore
from app.runtime.work import SqlWorkSink, WorkWriter

URL = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="needs TEST_DATABASE_URL (a copy of the stack's database)")

N = 9_100_000  # the test's run ids start here, far above any real one
LIVE, DEAD, DONE = N + 1, N + 2, N + 3
Sessions = async_sessionmaker[AsyncSession]


@asynccontextmanager
async def on_postgres() -> AsyncIterator[Sessions]:
    """Three runs: `LIVE` (unfinished, its lock held for the test), `DEAD` (unfinished, no lock: its process
    is gone), `DONE` (finished). Removed after, their rows with them."""
    assert "test" in (make_url(URL).database or ""), "the database's name must contain « test »"
    engine = create_async_engine(URL, pool_size=5)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with sessions() as db:
        await db.execute(delete(Run).where(Run.id.in_((LIVE, DEAD, DONE))))
        await db.execute(insert(Run), [{"id": i, "graph": "analyze"} for i in (LIVE, DEAD, DONE)])
        await db.execute(update(Run).where(Run.id == DONE).values(finished_at=func.now()))
        await db.commit()
    lock = await engine.connect()
    await lock.execute(text("select pg_advisory_lock(:space, :run)"), {"space": RUN_LOCK_SPACE, "run": LIVE})
    try:
        yield sessions
    finally:
        await lock.close()  # the lock goes with its connection
        async with sessions() as db:
            await db.execute(delete(Run).where(Run.id.in_((LIVE, DEAD, DONE))))  # the rows cascade
            await db.commit()
        await engine.dispose()


def run(test: Callable[[Sessions], Awaitable[None]]) -> None:
    async def go() -> None:
        async with on_postgres() as sessions:
            await test(sessions)

    asyncio.run(go())


async def told(sessions: Sessions, run_id: int, rows: Callable[[WorkWriter], None]) -> None:
    async with WorkWriter(run_id, "analyze", SqlWorkSink(sessions), tick=0.01) as work:
        rows(work)


def test_the_snapshot_holds_the_work_of_the_runs_going_on_and_what_just_ended() -> None:
    async def test(sessions: Sessions) -> None:
        def live(work: WorkWriter) -> None:
            work.start("read_feedback", "feedback", N + 10)
            work.end("read_feedback", "feedback", N + 10, {"needs": 2, "bugs": 1})
            work.start("judge_needs", "need", N + 20, {"feedback_id": N + 10})
            work.start("write_requests", "request", "feature-x")

        store = SqlLiveWorkStore(lambda: sessions)
        mark = await store.latest_id()
        writer = WorkWriter(LIVE, "analyze", SqlWorkSink(sessions), tick=0.01)
        async with writer:
            live(writer)
            await asyncio.sleep(0.1)  # written by tick, the run still going
            now = await store.now(Focus())
            assert [(r.step, r.object_id, r.draft) for r in now if r.run_id == LIVE] == [
                ("judge_needs", N + 20, None),
                ("write_requests", None, "feature-x"),
            ]
            one = await store.now(Focus(kind="need", object_id=N + 20))
            assert [r.outcome for r in one] == [{"feedback_id": N + 10}]
            recent = await store.recent(Focus(kind="feedback", object_id=N + 10))
            assert [(r.phase, r.outcome) for r in recent] == [("end", {"needs": 2, "bugs": 1})]
        # closed: what was open ended `unfinished`, and a dead or finished run is never « now »
        await told(sessions, DEAD, lambda w: w.start("read_feedback", "feedback", N + 11))
        async with sessions() as db, db.begin():  # the dead run's close never happened: its start stays
            await db.execute(delete(RunWork).where(RunWork.run_id == DEAD, RunWork.phase == "fail"))
        await told(sessions, DONE, lambda w: w.start("read_feedback", "feedback", N + 12))
        mine = [r for r in await store.now(Focus()) if r.run_id in (LIVE, DEAD, DONE)]
        assert [(r.run_id, r.step, r.object_id) for r in mine] == []  # LIVE's opens closed `unfinished`
        rows = await store.after(mark)
        assert [r.phase for r in rows if r.run_id == LIVE][-2:] == ["fail", "fail"]
        assert rows == sorted(rows, key=lambda r: r.id) and await store.latest_id() == rows[-1].id

    run(test)


def test_the_window_is_the_databases_clock_and_the_stream_resumes_after_an_id() -> None:
    async def test(sessions: Sessions) -> None:
        store = SqlLiveWorkStore(lambda: sessions)
        await told(sessions, DONE, lambda w: w.end("estimate", "story", N + 30, {"points": 5}))
        async with sessions() as db, db.begin():
            await db.execute(
                update(RunWork)
                .where(RunWork.run_id == DONE)
                .values(at=func.now() - text("interval '31 seconds'"))
            )
        await told(sessions, DONE, lambda w: w.end("estimate", "story", N + 31, {"points": 8}))
        recent = [r.object_id for r in await store.recent(Focus(kind="story")) if r.run_id == DONE]
        assert recent == [N + 31]  # 31 s ago: out of the window
        first, second = [r for r in await store.after(0) if r.run_id == DONE]
        assert [r.object_id for r in await store.after(first.id) if r.run_id == DONE] == [N + 31]
        assert second.at > first.at

    run(test)


def test_the_vocabularies_are_closed_and_the_rows_go_with_their_run() -> None:
    async def test(sessions: Sessions) -> None:
        bad = {"run_id": DONE, "graph": "analyze", "step": "x", "kind": "ticket", "phase": "end"}
        with pytest.raises(IntegrityError):
            async with sessions() as db, db.begin():
                await db.execute(
                    text(
                        "insert into run_work (run_id, graph, step, kind, phase) "
                        "values (:run_id, :graph, :step, :kind, :phase)"
                    ),
                    bad,
                )
        await told(sessions, DONE, lambda w: w.end("estimate", "story", N + 40))
        async with sessions() as db, db.begin():
            await db.execute(delete(Run).where(Run.id == DONE))
        async with sessions() as db:
            left = await db.scalar(select(func.count()).where(RunWork.run_id == DONE))
        assert left == 0

    run(test)
