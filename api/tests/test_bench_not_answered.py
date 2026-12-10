"""A turn that never got its chance is « not answered », not a model fail (ADR-096): where its kind is
written.

The kind (`bench_answer.error_kind`) is recorded when the turn ends, never guessed on read: `filled` reads it
from the turn's end (the `error` event's `cause`, a stop), the runner for a refused turn or one it could not
read back, `LiveTurns` from the chat's events, the store for a turn the API lost, `kept_answers` for a
recording. Migration 0025 gives the rows written before it theirs, once, from our own constant strings.
Offline: fakes for the hub, the router and the runs; the migration's SQL as `alembic upgrade --sql` writes it.
"""

import asyncio
import importlib.util
import io
import re
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast

import pytest
from alembic import command
from fastapi import HTTPException
from langgraph.checkpoint.memory import InMemorySaver

from app.assistant.failure import UNREACHABLE
from app.bench import turns as live
from app.bench.model import (
    INTERRUPTED,
    NO_ANSWER,
    STOPPED,
    AnswerFill,
    ModelChoice,
    RunRecord,
    TurnEnd,
    filled,
    kind_of_cause,
)
from app.bench.recording import CUT, recorded_kind
from app.bench.runner import Asked, TurnRefused
from app.bench.turns import GONE, LOST, LiveTurns
from app.core.settings import get_settings
from app.db.migrate import alembic_config
from app.db.models import BenchErrorKind, BenchSlot, BenchStatus
from tests.bench.support.runner import LOCAL, FakeTurns, _run_all, answered_entries, job

KIND = BenchErrorKind
MIGRATION = (
    Path(__file__).resolve().parents[1] / "app/db/migrations/versions/20261208_0025_bench_error_kind.py"
)
PAYMENT = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 402 while fetching https://api.test/v1/"
    'chat/completions: {"object":"error","message":"Out of credits. Top up your balance to restore access."}'
)
BUSY = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 503 while fetching …: unreachable_backend"
)


# ── A turn's end → its row ──────────────────────────────────────────────────────────────────────────


def end(reason: str, kind: BenchErrorKind | None = None, error: str | None = "x") -> TurnEnd:
    return TurnEnd.model_validate(
        {"reason": reason, "error": error, "error_kind": kind, "entries": answered_entries()[:2]}
    )


@pytest.mark.parametrize("kind", [KIND.PROVIDER, KIND.TIMEOUT, KIND.INTERRUPTED, KIND.RENE])
def test_a_failed_turn_keeps_the_kind_its_end_carries(kind: BenchErrorKind) -> None:
    fill = filled(end("failed", kind), 1)
    assert (fill.status, fill.error_kind) == (BenchStatus.FAILED, kind)


def test_a_failure_nobody_blamed_or_a_turn_with_no_answer_is_rene_s() -> None:
    assert filled(end("failed", None), 1).error_kind == KIND.RENE  # an older process's event: never the model
    silent = filled(end("answered", KIND.PROVIDER, None), 1)  # no answer entry: René's, whatever was said
    assert (silent.error, silent.error_kind) == (NO_ANSWER, KIND.RENE)


def test_a_stop_is_written_stopped_and_an_answer_has_no_kind() -> None:
    stopped = filled(end("stopped"), 1)
    assert (stopped.status, stopped.error, stopped.error_kind) == (BenchStatus.STOPPED, STOPPED, KIND.STOPPED)
    answered = filled(TurnEnd(reason="answered", entries=answered_entries()), 1)
    assert (answered.status, answered.error_kind) == (BenchStatus.DONE, None)


def test_the_error_event_s_cause_names_the_kind_and_an_unknown_one_is_rene_s() -> None:
    assert [kind_of_cause(c) for c in ("provider", "timeout", "internal")] == [
        KIND.PROVIDER,
        KIND.TIMEOUT,
        KIND.RENE,
    ]
    assert kind_of_cause(None) == kind_of_cause("weather") == KIND.RENE


# ── The runner ──────────────────────────────────────────────────────────────────────────────────────


class Refusing(FakeTurns):
    def __init__(self, kind: BenchErrorKind | None) -> None:
        super().__init__()
        self.kind = kind

    async def ask(self, *args: Any, **kwargs: Any) -> Asked:
        raise TurnRefused("refused") if self.kind is None else TurnRefused("refused", self.kind)


class Unreadable(FakeTurns):
    async def wait(self, asked: Asked) -> TurnEnd:
        raise RuntimeError("the checkpointer is down")


@pytest.mark.parametrize(("kind", "written"), [(None, KIND.INTERRUPTED), (KIND.RENE, KIND.RENE)])
def test_a_refused_turn_writes_whose_refusal_it_was(
    kind: BenchErrorKind | None, written: BenchErrorKind
) -> None:
    store = asyncio.run(_run_all([job("q01", BenchSlot.A, LOCAL)], Refusing(kind)))
    (row,) = store.answers_.values()
    assert (row.status, row.error, row.error_kind) == (BenchStatus.FAILED, "refused", written)


def test_a_turn_the_bench_could_not_read_back_is_interrupted() -> None:
    store = asyncio.run(_run_all([job("q01", BenchSlot.A, LOCAL)], Unreadable()))
    (row,) = store.answers_.values()
    assert (row.status, row.error_kind) == (BenchStatus.FAILED, KIND.INTERRUPTED)
    assert row.error == "RuntimeError: the checkpointer is down"


def test_failed_needs_its_kind() -> None:
    assert AnswerFill.failed("e" * 900, KIND.INTERRUPTED).model_dump(include={"error_kind"}) == {
        "error_kind": KIND.INTERRUPTED
    }


# ── The chat as the bench drives it (`LiveTurns`) ───────────────────────────────────────────────────


class Hub:
    def __init__(self, events: list[dict[str, Any] | None]) -> None:
        self.events = events

    async def subscribe(self, thread_id: str) -> AsyncIterator[dict[str, Any] | None]:
        for event in self.events:
            yield event


class Runs:
    async def run(self, run_id: int) -> RunRecord | None:
        return RunRecord(provider="mistral", model="m", stats={})


class Router:
    def __init__(self, why: str | None = None) -> None:
        self.why = why

    def refusal(self, name: str, model: str | None = None) -> str | None:
        return self.why


def turns(events: list[dict[str, Any] | None] | None = None, why: str | None = None) -> LiveTurns:
    return LiveTurns(
        hub=cast(Any, Hub(events or [])),
        ctx=cast(Any, SimpleNamespace(checkpointer=InMemorySaver())),
        llm=cast(Any, Router(why)),
        threads=cast(Any, None),
        runs=Runs(),
    )


ASKED = Asked(thread_id="chat-" + "1" * 32, turn=1, run_id=7, provider="mistral", model="m")


@pytest.mark.parametrize(
    ("cause", "kind"), [("provider", KIND.PROVIDER), ("timeout", KIND.TIMEOUT), (None, KIND.RENE)]
)
def test_the_chat_s_error_event_says_whom_to_blame(cause: str | None, kind: BenchErrorKind) -> None:
    error = {"type": "error", "detail": PAYMENT, "retryable": True} | ({"cause": cause} if cause else {})
    ended = asyncio.run(turns([None, error, {"type": "done", "reason": "failed"}]).wait(ASKED))
    assert (ended.reason, ended.error, ended.error_kind) == ("failed", PAYMENT, kind)
    assert filled(ended, 1).error_kind == kind


def test_a_stream_that_ends_without_done_lost_the_turn() -> None:
    ended = asyncio.run(turns([]).wait(ASKED))
    assert (ended.reason, ended.error, ended.error_kind) == ("failed", LOST, KIND.INTERRUPTED)


def test_our_own_refusal_of_the_model_is_rene_s_and_opens_no_thread() -> None:
    with pytest.raises(TurnRefused) as refused:
        asyncio.run(
            turns(why="mistral: not configured").ask("?", None, ModelChoice(provider="mistral"), None)
        )
    assert refused.value.kind == KIND.RENE and "not configured" in str(refused.value)


def test_a_thread_gone_is_interrupted(monkeypatch: pytest.MonkeyPatch) -> None:
    async def gone(*args: Any) -> int:
        raise HTTPException(status_code=404, detail="unknown thread")

    monkeypatch.setattr(live, "start_turn", gone)
    with pytest.raises(TurnRefused) as refused:
        asyncio.run(turns().ask("?", None, ModelChoice(provider="mistral"), ASKED.thread_id))
    assert (str(refused.value), refused.value.kind) == (GONE, KIND.INTERRUPTED)


# ── A recording (TC.31) ─────────────────────────────────────────────────────────────────────────────


def test_a_recorded_turn_s_kind_is_read_from_the_detail_our_code_wrote() -> None:
    assert recorded_kind("done", None) is None
    assert recorded_kind("stopped", None) == KIND.STOPPED
    assert recorded_kind("failed", PAYMENT) == KIND.PROVIDER
    assert recorded_kind("failed", f"{UNREACHABLE} : local: ReadTimeout: timed out") == KIND.TIMEOUT
    assert recorded_kind("failed", CUT) == KIND.INTERRUPTED
    assert (
        recorded_kind("failed", f"{UNREACHABLE} : mistral: not configured (URL, model or key)") == KIND.RENE
    )
    assert recorded_kind("failed", "RuntimeError") == KIND.RENE


# ── Migration 0025: the rows written before ─────────────────────────────────────────────────────────


def migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0025", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = migration()


def test_the_migration_s_literals_are_today_s_constants() -> None:
    """Its copies, checked once: if a constant changes later, the rows written before keep the old text, so
    the migration keeps its copy and this check of that one goes."""
    assert (M.UNREACHABLE, M.STOPPED) == (UNREACHABLE, STOPPED)
    assert M.INTERRUPTED == (INTERRUPTED, LOST, GONE, CUT)
    assert set(M.KINDS) == {k.value for k in BenchErrorKind}


def kind_of(status: str, error: str | None) -> str:
    """The data step's CASE, rule by rule, on Python's regex (the patterns use only what both engines read
    alike: anchors, classes, alternation)."""
    if status == "stopped" or error == M.STOPPED:
        return "stopped"
    if error is not None and re.search(M.TIMEOUT_PATTERN, error):
        return "timeout"
    if error is not None and re.search(M.PROVIDER_PATTERN, error):
        return "provider"
    if error in M.INTERRUPTED:
        return "interrupted"
    return "rene"


@pytest.mark.parametrize(
    ("status", "error", "kind"),
    [
        ("failed", PAYMENT, "provider"),  # the 87 rows of 2026-12-08: out of credits
        ("failed", BUSY, "provider"),  # and the 8 with a 503
        ("stopped", STOPPED, "stopped"),
        ("failed", f"{UNREACHABLE} : local: ReadTimeout: timed out", "timeout"),
        ("failed", f"{UNREACHABLE} : local: TimeoutError", "timeout"),
        (
            "failed",
            f"{UNREACHABLE} : local: APITimeoutError: Request timed out.",
            "provider",
        ),  # not ours or httpx's
        ("failed", f"{UNREACHABLE} : mistral: HTTPStatusError: … ReadTimeout: …", "provider"),  # named later
        (
            "failed",
            f"{UNREACHABLE} : mistral-large is not an allowed mistral model",
            "rene",
        ),  # our own refusal
        ("failed", f"{UNREACHABLE} : mistral: not configured (URL, model or key missing in .env)", "rene"),
        ("failed", INTERRUPTED, "interrupted"),
        ("failed", LOST, "interrupted"),
        ("failed", GONE, "interrupted"),
        ("failed", "RuntimeError", "rene"),
        ("failed", None, "rene"),
    ],
)
def test_each_old_row_gets_its_kind_once(status: str, error: str | None, kind: str) -> None:
    assert kind_of(status, error) == kind


@pytest.fixture
def offline_sql(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.upgrade(config, "0024:0025", sql=True)
    yield buffer.getvalue()
    get_settings.cache_clear()


def test_the_data_step_runs_the_rules_in_that_order(offline_sql: str) -> None:
    assert "ALTER TABLE bench_answer ADD COLUMN error_kind VARCHAR(11)" in offline_sql
    assert "CONSTRAINT ck_bench_answer_error_kind CHECK" in offline_sql
    case = offline_sql[offline_sql.index("UPDATE bench_answer SET error_kind") :]
    order = [case.index(f"THEN '{k}'") for k in ("stopped", "timeout", "provider", "interrupted")]
    assert order == sorted(order) and "ELSE 'rene'" in case
    assert "WHERE status IN ('failed', 'stopped')" in case
    assert "'the turn''s events were lost (the API restarted?)'" in case  # each literal quoted as SQL
