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
    ActivityActor,
    ActivityType,
    Base,
    BenchMode,
    BenchStatus,
    BugStatus,
    ChangeActor,
    ChangeOperation,
    ChangeVia,
    Channel,
    EvalSource,
    EvalStatus,
    FeedbackKind,
    Framework,
    ModelScope,
    Moscow,
    NeedKind,
    NeedOrigin,
    ProposalStatus,
    ProviderPrivacy,
    ProviderProtocol,
    ProviderSource,
    RequestStatus,
    ScoreSource,
    Segment,
    Severity,
    StoryKind,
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
    "run_work",  # what each step of a run did to each object (0037, ADR-126)
    "chat_thread",
    "knowledge_chunk",
    "feedback_need",
    "change_proposal",
    "change_log",
    "model_assignment",
    "bench_session",
    "bench_question",
    "bench_answer",
    "activity_event",
    "eval_run",
    "feedback_claim",
    "feedback_seen",  # Flux as the PO's inbox: who opened which feedback (0036)
    "provider",
    "provider_secret",
    "model",
    "auth_account",
    "auth_session",
    "auth_attempt",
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


def test_a_runs_work_is_its_own_record_and_goes_with_it() -> None:
    assert foreign_keys("run_work") == {("run_id", "run.id")}
    assert "ON DELETE CASCADE" in ddl("run_work") and "outcome JSONB DEFAULT '{}' NOT NULL" in ddl("run_work")


def test_a_seen_mark_is_one_person_s_on_one_feedback_and_goes_with_it() -> None:
    assert {c.name for c in TABLES["feedback_seen"].primary_key} == {"person", "feedback_id"}
    assert foreign_keys("feedback_seen") == {("feedback_id", "feedback.id")}
    assert "ON DELETE CASCADE" in ddl("feedback_seen")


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
    ("table", "column"),
    [
        ("feedback", "embedding"),
        ("theme", "centroid"),
        ("knowledge_chunk", "embedding"),
        ("feedback_need", "embedding"),
        ("request", "centroid"),
    ],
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
        ("feedback_need", ("feedback_id", "feedback.id")),
        ("feedback_theme", ("feedback_id", "feedback.id")),
        ("feedback_theme", ("theme_id", "theme.id")),
        ("score", ("request_id", "request.id")),
    ],
)
def test_evidence_is_enforced_by_foreign_keys(table: str, link: tuple[str, str]) -> None:
    """Hard rule 5: a theme, a score or a story can always be traced back to feedback rows."""
    assert link in foreign_keys(table)
    assert not TABLES[table].c[link[0]].nullable


def test_a_live_story_is_always_traced_to_its_request() -> None:
    """Hard rule 5 for stories since rev 2 (0029, ADR-114): the column is nullable only so that a request may
    be deleted after one of its stories was soft-deleted; a live story always holds it (a CHECK), and a
    deleted one keeps the needs it was drafted from in its `basis`."""
    assert ("request_id", "request.id") in foreign_keys("story")
    assert checks("story")["ck_story_live_has_request"] == "request_id IS NOT NULL OR deleted_at IS NOT NULL"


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
        ("feedback_need", "kind", NeedKind),
        ("request", "status", RequestStatus),
        ("score", "framework", Framework),
        ("score", "moscow", Moscow),
        ("score", "source", ScoreSource),
        ("story", "status", StoryStatus),
        ("change_proposal", "operation", ChangeOperation),
        ("change_proposal", "status", ProposalStatus),
        ("change_log", "actor", ChangeActor),
        ("change_log", "via", ChangeVia),
        ("bench_session", "mode", BenchMode),
        ("bench_answer", "status", BenchStatus),
        ("activity_event", "type", ActivityType),
        ("activity_event", "actor", ActivityActor),
        ("eval_run", "source", EvalSource),
        ("eval_run", "status", EvalStatus),
        ("feedback_need", "origin", NeedOrigin),
        ("story", "kind", StoryKind),
        ("request", "bug_status", BugStatus),
        ("request", "po_severity", Severity),
        ("change_log", "operation", ChangeOperation),
        ("provider", "protocol", ProviderProtocol),
        ("provider", "privacy", ProviderPrivacy),
        ("provider", "source", ProviderSource),
        ("model", "scope", ModelScope),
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
    assert "status VARCHAR(9) DEFAULT 'draft' NOT NULL" in ddl("story")  # `set_aside` (0038)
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


def test_a_need_belongs_to_its_feedback_and_reopens_when_its_request_goes() -> None:
    """ADR-057: a feedback's needs go with it; deleting a request sets its needs' `request_id` to NULL."""
    on_delete = {fk.parent.name: fk.ondelete for fk in TABLES["feedback_need"].foreign_keys}
    expected = {"feedback_id": "CASCADE", "request_id": "SET NULL", "read_run_id": None}
    expected["grounded_run_id"] = None
    assert on_delete == expected
    uniques = {
        tuple(c.columns.keys())
        for c in TABLES["feedback_need"].constraints
        if isinstance(c, UniqueConstraint)
    }
    assert ("feedback_id", "position") in uniques


def test_a_feedback_may_back_several_requests_and_a_theme_hold_several() -> None:
    """0014 lifted the uniqueness of `ix_evidence_feedback_id` and of `(theme_id, kind)`."""
    assert {i.name: i.unique for i in TABLES["evidence"].indexes} == {"ix_evidence_feedback_id": False}
    assert not [c for c in TABLES["request"].constraints if isinstance(c, UniqueConstraint)]


def test_a_change_is_logged_once_and_undone_once() -> None:
    """ADR-063: a proposal applies once (a double resume writes nothing more); an entry is undone once."""
    uniques = {
        tuple(c.columns.keys()) for c in TABLES["change_log"].constraints if isinstance(c, UniqueConstraint)
    }
    assert {("proposal_id",), ("undoes_id",)} <= uniques
    assert {("proposal_id", "change_proposal.id"), ("undoes_id", "change_log.id"), ("run_id", "run.id")} == (
        foreign_keys("change_log")
    )
    assert "status VARCHAR(8) DEFAULT 'waiting' NOT NULL" in ddl("change_proposal")


def test_the_pos_titles_sit_beside_the_generated_ones() -> None:
    """ADR-063: a run writes `title` / `label`, the PO `po_title` / `po_label`; both kept."""
    assert TABLES["request"].c.po_title.nullable and TABLES["theme"].c.po_label.nullable


def test_a_bench_answer_outlives_its_thread_and_run_but_not_its_session() -> None:
    """TC.15: answers keep their own copy; a deleted run leaves the answer, a deleted session takes all."""
    assert foreign_keys("bench_answer") == {("session_id", "bench_session.id"), ("run_id", "run.id")}
    assert foreign_keys("bench_question") == {("session_id", "bench_session.id")}
    on_delete = {fk.parent.name: fk.ondelete for fk in TABLES["bench_answer"].foreign_keys}
    assert on_delete == {"session_id": "CASCADE", "run_id": "SET NULL"}
    answer = ddl("bench_answer")
    assert "status VARCHAR(7) DEFAULT 'running' NOT NULL" in answer
    assert "thread_id VARCHAR(64)," in answer  # text, no foreign key: a deleted thread leaves the answer
    assert "PRIMARY KEY (session_id, question_id)" in ddl("bench_question")
    assert "model VARCHAR(100)," in ddl("model_assignment")  # NULL: the provider's configured model


def test_an_activity_event_names_who_did_it_and_outlives_its_run() -> None:
    """P4 (ADR-064): `username` defaults to `local` (no gate); a deleted run leaves the event."""
    event = ddl("activity_event")
    assert "id BIGSERIAL NOT NULL" in event
    assert "username VARCHAR(64) DEFAULT 'local' NOT NULL" in event
    assert "refs JSONB DEFAULT '[]' NOT NULL" in event and "data JSONB DEFAULT '{}' NOT NULL" in event
    on_delete = {fk.parent.name: fk.ondelete for fk in TABLES["activity_event"].foreign_keys}
    assert on_delete == {"run_id": "SET NULL"}


# ── Rev 2 (0027 to 0029, ADR-113 to ADR-119) ─────────────────────────────────────────────────────────


def checks(table: str) -> dict[str, str]:
    return {str(c.name): str(c.sqltext) for c in TABLES[table].constraints if isinstance(c, CheckConstraint)}


def test_a_conversation_has_its_owner_listed_by_owner() -> None:
    """LU (ADR-116): `local` without a gate, as `activity_event.username`; the list reads it by owner."""
    assert "username VARCHAR(64) DEFAULT 'local' NOT NULL" in ddl("chat_thread")
    indexes = {tuple(c.name for c in i.columns) for i in TABLES["chat_thread"].indexes}
    assert ("username", "updated_at") in indexes


def test_a_feedback_is_claimed_once_and_its_claim_goes_with_it() -> None:
    """LU (ADR-116): one row per feedback (the primary key is the atomic claim); times written by code."""
    claim = ddl("feedback_claim")
    assert "CONSTRAINT pk_feedback_claim PRIMARY KEY (feedback_id)" in claim
    assert "claimed_at TIMESTAMP WITH TIME ZONE NOT NULL," in claim  # no server default: the project's clock
    assert "active_at TIMESTAMP WITH TIME ZONE NOT NULL," in claim
    on_delete = {fk.parent.name: fk.ondelete for fk in TABLES["feedback_claim"].foreign_keys}
    assert on_delete == {"feedback_id": "CASCADE"}
    assert checks("feedback_claim") == {"ck_feedback_claim_active_after_claim": "active_at >= claimed_at"}


def test_a_feedback_out_of_the_analysis_is_its_own_fact() -> None:
    """L4 (ADR-113): « hors analyse » is not `reading_frozen_at`."""
    feedback = ddl("feedback")
    assert "excluded_at TIMESTAMP WITH TIME ZONE," in feedback
    assert "reading_frozen_at TIMESTAMP WITH TIME ZONE," in feedback


def test_a_need_is_set_aside_one_way_and_only_while_open() -> None:
    """L4 (ADR-113): « plus tard » or « sans suite », never both, never inside a request."""
    assert (
        checks("feedback_need").items()
        >= {
            "ck_feedback_need_one_aside": "later_at IS NULL OR excluded_at IS NULL",
            "ck_feedback_need_aside_open": "request_id IS NULL OR (later_at IS NULL AND excluded_at IS NULL)",
        }.items()
    )


def test_a_need_keeps_renes_sentence_beside_the_pos_and_its_origin() -> None:
    """LN (ADR-118): `po_statement` beside `statement`; every need read so far comes from the reading."""
    need = ddl("feedback_need")
    assert "statement TEXT NOT NULL," in need and "po_statement TEXT," in need
    assert "origin VARCHAR(7) DEFAULT 'reading' NOT NULL" in need


def test_a_story_may_be_deleted_softly_never_once_sent() -> None:
    """L5 (ADR-114): a deleted story keeps its row; only a deleted one may lose its request, which then
    becomes NULL rather than blocking the request's delete; a bug sheet is a story row of kind `bug`."""
    story = ddl("story")
    assert "deleted_at TIMESTAMP WITH TIME ZONE," in story
    assert "request_id INTEGER," in story  # nullable
    assert "kind VARCHAR(5) DEFAULT 'story' NOT NULL" in story
    on_delete = {fk.parent.name: fk.ondelete for fk in TABLES["story"].foreign_keys}
    assert on_delete["request_id"] == "SET NULL"
    assert (
        checks("story").items()
        >= {
            "ck_story_live_has_request": "request_id IS NOT NULL OR deleted_at IS NOT NULL",
            "ck_story_deleted_unsent": "deleted_at IS NULL OR status IN ('draft', 'set_aside')",
        }.items()
    )


def test_a_requests_bug_facts_belong_to_bugs_only() -> None:
    """LB (ADR-119): the PO's status and severity hold on a bug request; a note needs its severity."""
    request = ddl("request")
    for column in ("bug_status VARCHAR(9),", "po_severity VARCHAR(2),", "po_severity_note TEXT,"):
        assert column in request
    assert (
        checks("request").items()
        >= {
            "ck_request_bug_facts": "kind = 'bug' OR (bug_status IS NULL AND po_severity IS NULL)",
            "ck_request_severity_note": "po_severity_note IS NULL OR po_severity IS NOT NULL",
        }.items()
    )


def test_the_catalog_holds_providers_their_sealed_keys_and_their_models() -> None:
    """0030 (ADR-121): a key is ciphertext with its master key's version, gone with its provider; a model is
    one per provider and served id; an assignment and an eval run hold any catalog provider id."""
    assert foreign_keys("provider_secret") == {("provider_id", "provider.id")}
    secret = ddl("provider_secret")
    assert "ciphertext BYTEA NOT NULL" in secret and "key_version SMALLINT NOT NULL" in secret
    assert "value" not in secret.lower().replace("key_version", "")
    assert foreign_keys("model") == {("provider_id", "provider.id")}
    assert "CONSTRAINT uq_model_provider_id_served_id UNIQUE (provider_id, served_id)" in ddl("model")
    assert "privacy VARCHAR(11) DEFAULT 'third_party' NOT NULL" in ddl("provider")
    for table in ("model_assignment", "eval_run"):
        assert f"ck_{table}_provider" not in ddl(table) and "provider VARCHAR(16)" in ddl(table)
