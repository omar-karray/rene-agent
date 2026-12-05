"""Relational model (T1.3): the schema of ARCHITECTURE §5 and the integrity it promises.

Offline on purpose: SQLite has no `vector`, no JSONB and no HNSW, so a SQLite run would test another
database. These tests read the model metadata and the DDL compiled for Postgres; `make db-check` then checks
the real database (migrations at head, no drift from the models, vector queries).
"""

import pytest
from sqlalchemy import CheckConstraint, ForeignKeyConstraint, UniqueConstraint
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.embeddings import EMBEDDING_DIM
from app.db.models import (
    Base,
    Channel,
    FeedbackKind,
    Framework,
    Moscow,
    RequestStatus,
    ScoreSource,
    Segment,
    StoryStatus,
)

TABLES = Base.metadata.tables
SECTION_5 = {
    "account",
    "feedback",
    "theme",
    "feedback_theme",
    "request",
    "evidence",
    "score",
    "story",
    "run",
    "llm_system_prompt",
    "llm_call",
    "chat_thread",
    "knowledge_chunk",
}


def ddl(table: str) -> str:
    return str(CreateTable(TABLES[table]).compile(dialect=postgresql.dialect()))


def foreign_keys(table: str) -> set[tuple[str, str]]:
    """(local column, referred table.column) of every foreign key."""
    return {
        (fk.parent.name, fk.target_fullname)
        for c in TABLES[table].constraints
        if isinstance(c, ForeignKeyConstraint)
        for fk in c.elements
    }


def test_the_tables_are_exactly_those_of_section_5() -> None:
    assert set(TABLES) == SECTION_5


def test_a_call_belongs_to_its_run_and_its_instructions_are_stored_once() -> None:
    assert foreign_keys("llm_call") == {("run_id", "run.id"), ("system_sha", "llm_system_prompt.sha")}
    assert "ON DELETE CASCADE" in ddl("llm_call")  # the calls go with their run
    assert "UNIQUE (run_id, seq)" in ddl("llm_call")


def test_feedback_is_unique_per_channel_and_source_ref() -> None:
    uniques = {
        tuple(c.columns.keys()) for c in TABLES["feedback"].constraints if isinstance(c, UniqueConstraint)
    }
    assert ("channel", "source_ref") in uniques


@pytest.mark.parametrize(
    ("table", "column"), [("feedback", "embedding"), ("theme", "centroid"), ("knowledge_chunk", "embedding")]
)
def test_vectors_have_the_embedding_model_dimension(table: str, column: str) -> None:
    assert TABLES[table].c[column].type.dim == EMBEDDING_DIM  # type: ignore[attr-defined]
    assert f"{column} VECTOR({EMBEDDING_DIM})" in ddl(table)


def test_feedback_embedding_has_a_cosine_hnsw_index() -> None:
    (index,) = [i for i in TABLES["feedback"].indexes if i.name == "ix_feedback_embedding_hnsw"]
    sql = str(CreateIndex(index).compile(dialect=postgresql.dialect()))
    assert "USING hnsw (embedding vector_cosine_ops)" in sql


def test_a_knowledge_chunk_is_unique_by_its_natural_key_and_searchable_two_ways() -> None:
    """ADR-052: upsert on its natural key; HNSW cosine on the vector, GIN on the generated tsv."""
    uniques = {
        tuple(c.columns.keys())
        for c in TABLES["knowledge_chunk"].constraints
        if isinstance(c, UniqueConstraint)
    }
    assert ("source", "lang", "page_slug", "anchor") in uniques
    indexes = {
        i.name: str(CreateIndex(i).compile(dialect=postgresql.dialect()))
        for i in TABLES["knowledge_chunk"].indexes
    }
    assert "USING hnsw (embedding vector_cosine_ops)" in indexes["ix_knowledge_chunk_embedding_hnsw"]
    assert "USING gin (tsv)" in indexes["ix_knowledge_chunk_tsv"]
    table = ddl("knowledge_chunk")
    assert (
        "tsv TSVECTOR GENERATED ALWAYS AS (setweight(to_tsvector(CASE WHEN lang = 'fr' THEN 'french'" in table
    )
    assert "CONSTRAINT ck_knowledge_chunk_source CHECK (source IN ('wiki', 'docs'))" in table
    assert "CONSTRAINT ck_knowledge_chunk_lang CHECK (lang IN ('fr', 'en'))" in table


def test_feedback_keeps_the_model_that_produced_its_vector() -> None:
    assert "embedding_model" in TABLES["feedback"].c


@pytest.mark.parametrize(
    ("table", "link"),
    [
        ("evidence", ("feedback_id", "feedback.id")),
        ("evidence", ("request_id", "request.id")),
        ("feedback_theme", ("feedback_id", "feedback.id")),
        ("feedback_theme", ("theme_id", "theme.id")),
        ("score", ("request_id", "request.id")),
        ("story", ("request_id", "request.id")),
    ],
)
def test_evidence_is_enforced_by_foreign_keys(table: str, link: tuple[str, str]) -> None:
    """Hard rule 5: a theme, a score or a story can always be traced back to feedback rows."""
    assert link in foreign_keys(table)
    assert not TABLES[table].c[link[0]].nullable


def test_evidence_and_theme_links_are_unique_pairs() -> None:
    for table in ("evidence", "feedback_theme"):
        assert set(TABLES[table].primary_key.columns.keys()) >= {"feedback_id"}
        assert len(TABLES[table].primary_key.columns) == 2


def test_a_theme_records_the_runs_that_created_and_last_fed_it() -> None:
    """ADR-022: stable identity, the theme's id survives re-analysis; the runs date it."""
    assert {("first_run_id", "run.id"), ("last_run_id", "run.id")} <= foreign_keys("theme")
    assert not TABLES["theme"].c.centroid.nullable


@pytest.mark.parametrize(
    ("table", "column", "vocabulary"),
    [
        ("account", "segment", Segment),
        ("feedback", "channel", Channel),
        ("feedback", "kind", FeedbackKind),
        ("request", "status", RequestStatus),
        ("score", "framework", Framework),
        ("score", "moscow", Moscow),
        ("score", "source", ScoreSource),
        ("story", "status", StoryStatus),
    ],
)
def test_vocabularies_are_varchar_with_a_named_check(table: str, column: str, vocabulary: type) -> None:
    sql = ddl(table)
    values = ", ".join(f"'{v.value}'" for v in vocabulary)  # type: ignore[attr-defined]
    assert f"CONSTRAINT ck_{table}_{column} CHECK ({column} IN ({values}))" in sql
    assert "CREATE TYPE" not in sql and f"{column} VARCHAR(" in sql


def test_feedback_ranges_are_checked() -> None:
    checks = {
        c.name: str(c.sqltext) for c in TABLES["feedback"].constraints if isinstance(c, CheckConstraint)
    }
    assert checks["ck_feedback_sentiment_range"] == "sentiment BETWEEN -1 AND 1"
    assert checks["ck_feedback_urgency_range"] == "urgency BETWEEN 1 AND 3"


def test_defaults_for_new_rows() -> None:
    assert "status VARCHAR(10) DEFAULT 'new' NOT NULL" in ddl("request")
    assert "status VARCHAR(8) DEFAULT 'draft' NOT NULL" in ddl("story")
    assert "stats JSONB DEFAULT '{}' NOT NULL" in ddl("run")


def test_a_story_has_at_most_one_langgraph_thread() -> None:
    assert any(
        isinstance(c, UniqueConstraint) and c.columns.keys() == ["thread_id"]
        for c in TABLES["story"].constraints
    )


def test_every_index_and_constraint_has_a_deterministic_name() -> None:
    """Naming convention: later migrations can drop or alter them by name."""
    sql = ddl("feedback")
    assert "CONSTRAINT pk_feedback PRIMARY KEY" in sql
    assert "CONSTRAINT fk_feedback_account_id_account FOREIGN KEY" in sql
    assert "CONSTRAINT uq_feedback_channel_source_ref UNIQUE" in sql


def test_score_units_follow_the_scoring_module() -> None:
    """Reach is a weighted sum under a strategy lens (2.5 accounts), effort in story points: floats."""
    for column in ("reach", "impact", "confidence", "effort", "value"):
        assert f"{column} DOUBLE PRECISION" in ddl("score")
