"""Alembic (T1.3), offline: one linear history, and the SQL the migrations would run (`upgrade --sql`).

That the migrated database matches the models is checked live by `make db-check` (`alembic check`).
"""

import io
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.script import ScriptDirectory

from app.core.settings import get_settings
from app.db.migrate import alembic_config, include_name
from app.db.models import Base


@pytest.fixture
def offline_sql(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """The SQL of `alembic upgrade head --sql`: no connection is made in offline mode."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.upgrade(config, "head", sql=True)
    yield buffer.getvalue()
    get_settings.cache_clear()


def test_history_is_linear_with_one_head() -> None:
    script = ScriptDirectory.from_config(alembic_config())
    assert len(script.get_heads()) == 1
    assert [r.down_revision for r in script.walk_revisions() if r.down_revision is None] == [None]


def test_upgrade_creates_every_model_table(offline_sql: str) -> None:
    for table in Base.metadata.tables:
        assert f"CREATE TABLE {table} (" in offline_sql


def test_upgrade_enables_pgvector_and_builds_the_hnsw_index(offline_sql: str) -> None:
    assert "CREATE EXTENSION IF NOT EXISTS vector" in offline_sql
    assert "embedding VECTOR(768)" in offline_sql
    assert "CREATE INDEX ix_feedback_embedding_hnsw ON feedback USING hnsw (embedding vector_cosine_ops)" in (
        offline_sql
    )


def test_upgrade_names_the_vocabulary_checks(offline_sql: str) -> None:
    assert "CONSTRAINT ck_feedback_kind CHECK" in offline_sql
    assert "CONSTRAINT ck_story_status CHECK" in offline_sql


def test_feature_requests_get_a_kind_a_backlog_check_and_one_request_per_theme(offline_sql: str) -> None:
    """0005 (T4.4): the kind prioritize reads, the stored backlog check, and a theme's single request."""
    assert "ADD CONSTRAINT ck_feature_request_kind CHECK (kind IN ('feature', 'bug'))" in offline_sql
    assert "ALTER TABLE feature_request ADD COLUMN backlog_match JSONB" in offline_sql
    assert "ADD CONSTRAINT uq_feature_request_theme_id UNIQUE (theme_id)" in offline_sql


def test_a_story_can_be_rejected(offline_sql: str) -> None:
    """0005, for T6.4: the PO may decline a draft at the interrupt."""
    assert "CHECK (status IN ('draft', 'approved', 'pushed', 'rejected'))" in offline_sql


def test_alembic_ignores_tables_it_does_not_own() -> None:
    """LangGraph's checkpoint tables share the database; `alembic check` must not propose to drop them."""
    assert include_name("feedback", "table", {})
    assert not include_name("checkpoints", "table", {})
    assert include_name("ix_anything", "index", {})


def test_a_score_knows_its_run_and_keeps_the_models_judgment(offline_sql: str) -> None:
    """0006 (T5.3): the run an agent score comes from, and the judgment code re-ranks from."""
    assert "ALTER TABLE score ADD COLUMN run_id INTEGER" in offline_sql
    assert "ALTER TABLE score ADD COLUMN details JSONB" in offline_sql
    assert "CREATE INDEX ix_score_run_id ON score (run_id)" in offline_sql


def test_feedback_knows_when_cadenza_staff_wrote_it(offline_sql: str) -> None:
    """0007 (TT.3): the mark the ingest graph sets on a relayed message, false for every existing row."""
    assert "ALTER TABLE feedback ADD COLUMN internal_author BOOLEAN DEFAULT false NOT NULL" in offline_sql


def test_a_feedback_backs_one_request_at_most(offline_sql: str) -> None:
    """0008: an item backing two requests keeps the oldest, then the index makes the rule the database's."""
    assert "DELETE FROM evidence e USING evidence first" in offline_sql
    assert "CREATE UNIQUE INDEX ix_evidence_feedback_id ON evidence (feedback_id)" in offline_sql


def test_a_story_keeps_its_estimate(offline_sql: str) -> None:
    """0009 (T6.3): the relative estimate, next to the INVEST verdict and the points."""
    assert "ALTER TABLE story ADD COLUMN estimate JSONB" in offline_sql
