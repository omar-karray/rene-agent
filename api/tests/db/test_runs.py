"""Run rows: stamped by the database clock, never by the demo clock; alive while their lock is held (ADR-056).

The lock itself needs Postgres (proved live, see the journal); offline, these pin the SQL and the in-process
bookkeeping: a task that ends without closing its run closes it as interrupted and lets its lock go. And the
run's events (ADR-064): written in the transaction that closes the run, in its launcher's name.
"""

import asyncio
from collections.abc import Sequence
from typing import Any

from sqlalchemy.dialects import postgresql

from app.activity.scope import act_as, current_run, enter_run
from app.db import runs
from app.db.models import Run
from app.db.runs import DEAD, LIVE, RUN_LOCK_SPACE, end_event, finish_statement, started_event, summary
from tests.activity.support.fakes import activity_rows


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))


def test_a_run_is_closed_at_the_database_clock() -> None:
    assert "finished_at=now()" in sql(finish_statement(7, {"saved": 3}))


def test_a_run_opens_at_the_database_clock() -> None:
    default = Run.__table__.c.started_at.server_default
    assert default is not None and "now" in str(default.arg)


def test_alive_is_the_runs_own_lock_in_this_database() -> None:
    live = sql(LIVE)
    assert "pg_locks" in live and "l.objid = run.id" in live and f"l.classid = {RUN_LOCK_SPACE}" in live
    assert "current_database()" in live  # Prefect's database shares the server
    assert sql(DEAD) == f"not {live}"


def test_a_dead_run_is_closed_as_interrupted_keeping_its_stats() -> None:
    closing = sql(runs._interrupt(DEAD))
    assert "finished_at=now()" in closing
    assert "run.finished_at IS NULL" in closing  # a finished run is never touched
    assert "run.stats || jsonb_build_object" in closing


class FakeConnection:
    def __init__(self) -> None:
        self.closed = False

    async def close(self) -> None:
        self.closed = True


class FakeResult:
    def __init__(self, rows: Sequence[tuple[Any, ...]]) -> None:
        self.rows = list(rows)

    def scalar_one_or_none(self) -> Any:
        return self.rows[0][0] if self.rows else None

    def tuples(self) -> list[tuple[Any, ...]]:
        return self.rows


class FakeSession:
    """Answers `UPDATE run … RETURNING` with `closed` (none by default: the run was already finished) and
    the launchers' query with `launched` (run id, username); keeps every statement it ran."""

    def __init__(
        self,
        log: list[str],
        closed: Sequence[tuple[Any, ...]] = (),
        launched: Sequence[tuple[int, str]] = (),
        statements: list[Any] | None = None,
    ) -> None:
        self.log = log
        self.closed = closed
        self.launched = launched
        self.statements = statements if statements is not None else []

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def begin(self) -> "FakeSession":
        return self

    async def execute(self, statement: Any) -> FakeResult:
        text = sql(statement)
        self.log.append(text)
        self.statements.append(statement)
        if text.startswith("UPDATE run"):
            return FakeResult(self.closed)
        if text.startswith("SELECT activity_event"):
            return FakeResult(self.launched)
        return FakeResult([])


def held(run_id: int) -> FakeConnection:
    connection = FakeConnection()
    runs._held[run_id] = connection  # type: ignore[assignment]
    return connection


def test_a_task_ending_without_closing_its_run_closes_it_and_lets_the_lock_go() -> None:
    asyncio.run(_task_ending_without_closing_its_run())


async def _task_ending_without_closing_its_run() -> None:
    log: list[str] = []

    def sessions() -> FakeSession:
        return FakeSession(log)

    async def cancelled_mid_run() -> None:
        connection = held(41)
        task = asyncio.current_task()
        assert task is not None
        task.add_done_callback(lambda t: runs._on_task_done(sessions, 41, t))  # type: ignore[arg-type]
        cancelled_mid_run.connection = connection  # type: ignore[attr-defined]
        raise asyncio.CancelledError

    task = asyncio.ensure_future(cancelled_mid_run())
    await asyncio.gather(task, return_exceptions=True)
    await asyncio.gather(*runs._closing)
    assert 41 not in runs._held
    assert cancelled_mid_run.connection.closed  # type: ignore[attr-defined]
    assert len(log) == 1 and "run.stats || jsonb_build_object" in log[0] and "AND run.id = " in log[0]


def test_a_run_finished_by_its_task_is_left_alone_when_the_task_ends() -> None:
    asyncio.run(_run_finished_by_its_task())


async def _run_finished_by_its_task() -> None:
    log: list[str] = []
    connection = held(42)

    def sessions() -> FakeSession:
        return FakeSession(log)

    await runs.finish_run(sessions, 42, {"saved": 1})  # type: ignore[arg-type]
    runs._on_task_done(sessions, 42, asyncio.current_task())  # type: ignore[arg-type]
    assert connection.closed and 42 not in runs._held and not runs._closing
    assert len(log) == 1 and "stats=" in log[0]


# ── A run's events (ADR-064) ────────────────────────────────────────────────────────────────────────


def _finish(
    graph: str, stats: dict[str, Any], launched: Sequence[tuple[int, str]] = ()
) -> list[dict[str, Any]]:
    statements: list[Any] = []

    def sessions() -> FakeSession:
        return FakeSession([], closed=[(graph,)], launched=launched, statements=statements)

    async def go() -> None:
        enter_run(42)
        await runs.finish_run(sessions, 42, stats)  # type: ignore[arg-type]
        assert current_run() is None  # the task's later events belong to no run

    asyncio.run(go())
    return activity_rows(statements)


def test_a_run_that_ends_writes_its_end_in_the_closing_transaction_in_its_launchers_name() -> None:
    (row,) = _finish("analyze", {"saved": 3, "seconds": 12.5, "themes": ["x"]}, launched=[(42, "alice")])
    assert row["type"] == "run.finished" and row["actor"] == "pipeline"
    assert row["username"] == "alice" and row["run_id"] == 42 and row["refs"] == ["RUN-42"]
    assert row["data"] == {"graph": "analyze", "saved": 3, "seconds": 12.5}  # top-level numbers only


def test_a_failed_run_keeps_its_exception_name_never_its_message() -> None:
    (row,) = _finish("prioritize", {"error": "ValueError: the model said « Acme pays 40k »"})
    assert row["type"] == "run.failed" and row["data"]["error"] == "ValueError"
    assert "Acme" not in repr(row)
    assert end_event(7, "seed", {"failed": True}, None).type == "run.failed"  # Studio's flag


def test_a_chat_turn_writes_no_run_event() -> None:
    assert _finish("assistant", {"tokens": 900}) == []


def test_a_run_that_made_a_bug_s1_tells_its_alarm_with_its_end_even_a_quiet_one() -> None:
    """Rev 2 layer 4b (LB.5): the keys only, for the open chat's « after » line (`activity/heard.py`)."""
    alarms = [{"request": "REQ-34", "feedback": "FB-29"}]
    (ended,) = _finish("analyze", {"saved": 3, "alarms": alarms}, launched=[(42, "alice")])
    assert ended["data"] == {"graph": "analyze", "saved": 3, "alarms": alarms}
    (step,) = _finish("guided_analysis", {"seconds": 2.0, "alarms": alarms})  # a guided step, quiet otherwise
    assert step["type"] == "run.finished" and step["data"]["alarms"] == alarms
    assert _finish("guided_analysis", {"seconds": 2.0, "alarms": []}) == []


def test_a_run_closed_as_interrupted_tells_it_as_the_system_in_its_launchers_name() -> None:
    statements: list[Any] = []

    def sessions() -> FakeSession:
        return FakeSession([], closed=[("ingest", 41), ("assistant", 43)], statements=statements)

    async def go() -> None:
        act_as("bob")  # nobody started 41 in the feed: the acting user stands in
        held(41)
        await runs._close_interrupted(sessions, 41)  # type: ignore[arg-type]

    asyncio.run(go())
    (row,) = activity_rows(statements)  # the chat turn is quiet
    assert (row["type"], row["actor"], row["username"], row["run_id"]) == (
        "run.interrupted",
        "system",
        "bob",
        41,
    )


def test_a_run_start_names_its_graph_and_model_and_a_summary_keeps_numbers() -> None:
    started = started_event(5, "analyze", "local", "qwen")
    assert started.data == {"graph": "analyze", "provider": "local", "model": "qwen"}
    assert started.refs == ("RUN-5",) and started.run_id == 5 and started.username is None  # the launcher
    assert summary({"ok": True, "n": 2, "deep": {"x": 1}}) == {"n": 2}
