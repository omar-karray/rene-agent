"""Migration 0031 (ADR-120, after the provider catalog's 0030): a session is one model, the verdict a
grade; the old A/B rows are deleted.

Offline, as `tests/db/test_migrations.py` reads the history: the SQL `alembic upgrade --sql` would run, no
database. The live schema against the models is `make db-check`'s (`alembic check`).
"""

import io

import pytest
from alembic import command

from app.core.settings import get_settings
from app.db.migrate import alembic_config


def _sql(monkeypatch: pytest.MonkeyPatch, down: bool = False) -> str:
    """The SQL of 0030 → 0031 (or back, `down`): no connection is made in offline mode."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    try:
        buffer = io.StringIO()
        config = alembic_config()
        config.output_buffer = buffer
        if down:
            command.downgrade(config, "0031:0030", sql=True)
        else:
            command.upgrade(config, "0030:0031", sql=True)
        return buffer.getvalue()
    finally:
        get_settings.cache_clear()


def test_the_upgrade_deletes_every_old_bench_row_before_it_reshapes_the_tables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A database holding old two-chat sessions keeps no bench row: answers, notes, sessions."""
    sql = _sql(monkeypatch)
    deletes = [sql.index(f"DELETE FROM {t}") for t in ("bench_answer", "bench_question", "bench_session")]
    assert deletes == sorted(deletes)
    assert max(deletes) < sql.index("ALTER TABLE bench_session DROP COLUMN label")


def test_the_session_holds_its_model_mode_and_a_unique_name(monkeypatch: pytest.MonkeyPatch) -> None:
    sql = _sql(monkeypatch)
    for column in (
        "name VARCHAR(60) NOT NULL",
        "description TEXT",
        "provider VARCHAR(16) NOT NULL",
        "model VARCHAR(100) NOT NULL",
        "mode VARCHAR(12) DEFAULT 'alone' NOT NULL",
        "recorded BOOLEAN DEFAULT false NOT NULL",
    ):
        assert f"ALTER TABLE bench_session ADD COLUMN {column}" in sql
    assert "ADD CONSTRAINT uq_bench_session_name UNIQUE (name)" in sql
    assert "ck_bench_session_provider" not in sql  # a catalog provider id (0030), open
    assert "ALTER TABLE bench_answer DROP CONSTRAINT ck_bench_answer_provider" in sql
    assert "ALTER TABLE bench_answer ALTER COLUMN provider TYPE VARCHAR(16)" in sql


def test_an_answer_loses_its_slot_and_mode_and_gets_a_grade_from_1_to_5(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sql = _sql(monkeypatch)
    for column in ("slot", "mode", "verdict"):
        assert f"ALTER TABLE bench_answer DROP COLUMN {column}" in sql
    assert "ALTER TABLE bench_answer ADD COLUMN grade SMALLINT" in sql
    assert "ADD CONSTRAINT ck_bench_answer_grade CHECK (grade BETWEEN 1 AND 5)" in sql
    assert "DROP INDEX ix_bench_answer_session_id_question_id_slot_asked_at" in sql
    assert (
        "CREATE INDEX ix_bench_answer_session_id_question_id_asked_at ON bench_answer"
        " (session_id, question_id, asked_at)" in sql
    )


def test_the_question_sets_are_files_the_migration_never_touches(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the three bench tables are written: nothing else is deleted or altered."""
    sql = _sql(monkeypatch)
    touched = {
        line.split()[2].rstrip(";")
        for line in sql.splitlines()
        if line.startswith(("DELETE FROM", "ALTER TABLE"))
    }
    assert touched == {"bench_answer", "bench_question", "bench_session"}


def test_the_downgrade_restores_the_old_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    sql = _sql(monkeypatch, down=True)
    assert "ALTER TABLE bench_answer ADD COLUMN slot VARCHAR(1) NOT NULL" in sql
    assert "ALTER TABLE bench_answer ADD COLUMN verdict VARCHAR(7)" in sql
    assert "ALTER TABLE bench_session ADD COLUMN label VARCHAR(200) NOT NULL" in sql
    assert "ALTER TABLE bench_session DROP COLUMN name" in sql
