"""Migration 0025 gave the bench rows written before it their « not answered » kind (ADR-096), once, from
our own constant strings, René's among them: its literals are checked against today's constants, and its
data step's rules, in order, as `alembic upgrade --sql` writes them. Migration 0027 (ADR-120) deletes those
rows since; the history stays valid. Offline."""

import importlib.util
import io
import re
from collections.abc import Iterator
from types import ModuleType

import pytest
from alembic import command

from app.assistant.failure import UNREACHABLE
from app.bench.model import INTERRUPTED, STOPPED
from app.bench.targets.rene.recording import CUT
from app.bench.targets.rene.turns import GONE, LOST
from app.core.settings import get_settings
from app.db.migrate import alembic_config
from app.db.models import BenchErrorKind
from tests.support import paths

KIND = BenchErrorKind
MIGRATION = paths.API / "app/db/migrations/versions/20261208_0025_bench_error_kind.py"
PAYMENT = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 402 while fetching https://api.test/v1/"
    'chat/completions: {"object":"error","message":"Out of credits. Top up your balance to restore access."}'
)
BUSY = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 503 while fetching …: unreachable_backend"
)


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
