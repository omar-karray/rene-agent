"""Alembic (T1.3), offline: one linear history, and the SQL the migrations would run (`upgrade --sql`).

That the migrated database matches the models is checked live by `make db-check` (`alembic check`).
"""

import io

import pytest
from alembic import command
from alembic.script import ScriptDirectory

from app.core.settings import get_settings
from app.db.migrate import alembic_config, include_name
from app.db.models import Base


@pytest.fixture(scope="module")
def offline_sql() -> str:
    """The SQL of `alembic upgrade head --sql`: no connection is made in offline mode. Run once per module;
    the environment and the settings cache are restored before any test reads the text."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
        get_settings.cache_clear()
        buffer = io.StringIO()
        config = alembic_config()
        config.output_buffer = buffer
        command.upgrade(config, "head", sql=True)
    get_settings.cache_clear()
    return buffer.getvalue()


def test_history_is_linear_with_one_head() -> None:
    script = ScriptDirectory.from_config(alembic_config())
    assert len(script.get_heads()) == 1
    assert [r.down_revision for r in script.walk_revisions() if r.down_revision is None] == [None]


def test_upgrade_creates_every_model_table(offline_sql: str) -> None:
    """Created under its name, or under an older one and renamed (0011: `feature_request` → `request`)."""
    for table in Base.metadata.tables:
        assert f"CREATE TABLE {table} (" in offline_sql or f" RENAME TO {table};" in offline_sql


def test_upgrade_enables_pgvector_and_builds_the_hnsw_index(offline_sql: str) -> None:
    assert "CREATE EXTENSION IF NOT EXISTS vector" in offline_sql
    assert "embedding VECTOR(768)" in offline_sql
    assert "CREATE INDEX ix_feedback_embedding_hnsw ON feedback USING hnsw (embedding vector_cosine_ops)" in (
        offline_sql
    )


def test_upgrade_names_the_vocabulary_checks(offline_sql: str) -> None:
    assert "CONSTRAINT ck_feedback_kind CHECK" in offline_sql
    assert "CONSTRAINT ck_story_status CHECK" in offline_sql


def test_requests_get_a_kind_a_backlog_check_and_one_request_per_theme(offline_sql: str) -> None:
    """0005 (T4.4): the kind prioritize reads, the stored backlog check, and a theme's single request (the
    table's name then)."""
    assert "ADD CONSTRAINT ck_feature_request_kind CHECK (kind IN ('feature', 'bug'))" in offline_sql
    assert "ALTER TABLE feature_request ADD COLUMN backlog_match JSONB" in offline_sql
    assert "ADD CONSTRAINT uq_feature_request_theme_id UNIQUE (theme_id)" in offline_sql


def test_requests_take_their_pm_name_and_a_theme_holds_one_per_kind(offline_sql: str) -> None:
    """0011 (TU.8): the table, its sequence, the columns pointing at it and every constraint named after
    it are renamed; the theme's single request becomes one per kind."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0010 -> 0011") :]
    assert "ALTER TABLE feature_request RENAME TO request;" in upgrade
    assert "ALTER SEQUENCE feature_request_id_seq RENAME TO request_id_seq;" in upgrade
    for table in ("evidence", "score", "story"):
        assert f"ALTER TABLE {table} RENAME feature_request_id TO request_id;" in upgrade
        assert (
            f"RENAME CONSTRAINT fk_{table}_feature_request_id_feature_request "
            f"TO fk_{table}_request_id_request" in upgrade
        )
    for name in ("pk", "ck_{}_kind", "ck_{}_status", "fk_{}_theme_id_theme", "fk_{}_first_run_id_run"):
        before, after = (
            name.format(t) if "{}" in name else f"{name}_{t}" for t in ("feature_request", "request")
        )
        assert f"ALTER TABLE request RENAME CONSTRAINT {before} TO {after};" in upgrade
    assert "ALTER INDEX ix_score_feature_request_id RENAME TO ix_score_request_id;" in upgrade
    assert "ALTER TABLE request DROP CONSTRAINT uq_feature_request_theme_id;" in upgrade
    assert "ALTER TABLE request ADD CONSTRAINT uq_request_theme_id_kind UNIQUE (theme_id, kind);" in upgrade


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


def test_the_knowledge_index_gets_its_table_and_both_indexes(offline_sql: str) -> None:
    """0012 (TU.4 lane B1, ADR-052): sections of the public sites, a vector and a generated tsvector each."""
    assert "CREATE TABLE knowledge_chunk (" in offline_sql
    assert "embedding VECTOR(768) NOT NULL" in offline_sql
    assert "tsv TSVECTOR GENERATED ALWAYS AS (setweight(to_tsvector(CASE WHEN lang = 'fr'" in offline_sql
    unique = (
        "CONSTRAINT uq_knowledge_chunk_source_lang_page_slug_anchor UNIQUE (source, lang, page_slug, anchor)"
    )
    assert unique in offline_sql
    hnsw = "ix_knowledge_chunk_embedding_hnsw ON knowledge_chunk USING hnsw (embedding vector_cosine_ops)"
    assert f"CREATE INDEX {hnsw}" in offline_sql
    assert "CREATE INDEX ix_knowledge_chunk_tsv ON knowledge_chunk USING gin (tsv)" in offline_sql


def test_the_knowledge_index_migration_downgrades_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.downgrade(config, "0012:0011", sql=True)
    get_settings.cache_clear()
    down = buffer.getvalue()
    assert (
        "DROP INDEX ix_knowledge_chunk_tsv" in down and "DROP INDEX ix_knowledge_chunk_embedding_hnsw" in down
    )
    assert "DROP TABLE knowledge_chunk" in down


def _statement(sql: str, *parts: str) -> str:
    """The one statement of `sql` that holds every part."""
    return next(s for s in sql.split(";") if all(p in s for p in parts))


def test_past_runs_read_the_step_names_of_now(offline_sql: str) -> None:
    """0013 (TC.11): the call log, the step lists, a prioritize run's failures and the backlog judge's prompt
    ref are renamed, each through its graph's own map, so a generic old name never touches another graph."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0012 -> 0013") :]
    for graph, old, new in (
        ("analyze", "extract", "read_feedback"),
        ("prioritize", "moscow", "rank_requests"),
        ("ingest", "upsert", "save_feedback"),
        ("knowledge", "write", "save_sections"),
    ):
        calls = _statement(upgrade, "UPDATE llm_call", f"r.graph = '{graph}'")
        steps = _statement(upgrade, "'{steps}'", f"graph = '{graph}'")
        assert f'"{old}": "{new}"' in calls and f'"{old}": "{new}"' in steps
    analyze = _statement(upgrade, "UPDATE llm_call", "r.graph = 'analyze'")
    assert '"embed": "embed_feedback"' in analyze and "embed_sections" not in analyze
    failed = _statement(upgrade, "'{failed}'")
    assert "graph = 'prioritize'" in failed and '"moscow": "propose_moscow"' in failed  # the proposal's
    assert "to_jsonb('match_to_backlog' || substr(backlog_match ->> 'prompt', 14))" in upgrade
    assert "starts_with(backlog_match ->> 'prompt', 'match_backlog ')" in upgrade
    assert "seedgen" not in upgrade and "stories" not in upgrade


def test_the_step_names_migration_downgrades_to_the_old_names(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.downgrade(config, "0013:0012", sql=True)
    get_settings.cache_clear()
    down = buffer.getvalue()
    assert '"read_feedback": "extract"' in down and '"save_sections": "write"' in down
    assert '"propose_moscow": "moscow"' in _statement(down, "'{failed}'")
    assert "starts_with(backlog_match ->> 'prompt', 'match_to_backlog ')" in down


def test_the_need_becomes_the_unit_and_lifts_the_one_request_constraints(offline_sql: str) -> None:
    """0014 (ADR-057): `feedback_need`, a theme's user problems, a request's centroid; a feedback may back two
    requests and a theme hold many."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0013 -> 0014") :]
    table = _statement(upgrade, "CREATE TABLE feedback_need (")
    assert "CONSTRAINT ck_feedback_need_kind CHECK (kind IN ('feature', 'bug'))" in table
    assert "quotes JSONB NOT NULL" in table and "embedding VECTOR(768)," in table
    assert "CONSTRAINT uq_feedback_need_feedback_id_position UNIQUE (feedback_id, position)" in table
    assert "REFERENCES feedback (id) ON DELETE CASCADE" in table
    assert "REFERENCES request (id) ON DELETE SET NULL" in table
    assert "CREATE INDEX ix_feedback_need_request_id ON feedback_need (request_id)" in upgrade
    assert "ALTER TABLE theme ADD COLUMN user_problems JSONB" in upgrade
    assert "ALTER TABLE request ADD COLUMN centroid VECTOR(768)" in upgrade
    assert "DROP INDEX ix_evidence_feedback_id" in upgrade
    assert "CREATE INDEX ix_evidence_feedback_id ON evidence (feedback_id)" in upgrade
    assert "ALTER TABLE request DROP CONSTRAINT uq_request_theme_id_kind" in upgrade


def test_the_need_migration_downgrades_to_one_request_per_feedback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.downgrade(config, "0014:0013", sql=True)
    get_settings.cache_clear()
    down = buffer.getvalue()
    assert "ADD CONSTRAINT uq_request_theme_id_kind UNIQUE (theme_id, kind)" in down
    assert "CREATE UNIQUE INDEX ix_evidence_feedback_id ON evidence (feedback_id)" in down
    assert "DROP TABLE feedback_need" in down


def test_a_need_gets_its_grounding(offline_sql: str) -> None:
    """0015 (ADR-059): a need's resolution against the documentation, what backs it, and the run."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0014 -> 0015") :]
    assert "ALTER TABLE feedback_need ADD COLUMN resolution VARCHAR(11)" in upgrade
    check = "CONSTRAINT ck_feedback_need_resolution CHECK (resolution IN ('exists', 'known_limit', "
    assert check in upgrade
    assert "ALTER TABLE feedback_need ADD COLUMN grounding JSONB" in upgrade
    assert "ALTER TABLE feedback_need ADD COLUMN grounded_run_id INTEGER" in upgrade
    assert "FOREIGN KEY(grounded_run_id) REFERENCES run (id)" in upgrade


def test_the_po_gets_its_titles_proposals_and_a_change_log(offline_sql: str) -> None:
    """0016 (ADR-063): the PO's own titles, René's proposals waiting for the PO, every change logged once."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0015 -> 0016") :]
    assert "ALTER TABLE request ADD COLUMN po_title VARCHAR(300)" in upgrade
    assert "ALTER TABLE theme ADD COLUMN po_label VARCHAR(200)" in upgrade
    proposal = _statement(upgrade, "CREATE TABLE change_proposal (")
    assert "status VARCHAR(8) DEFAULT 'waiting' NOT NULL" in proposal
    statuses = "('waiting', 'applied', 'rejected', 'stale')"
    assert f"CONSTRAINT ck_change_proposal_status CHECK (status IN {statuses})" in proposal
    assert "REFERENCES chat_thread (id) ON DELETE SET NULL" in proposal
    log = _statement(upgrade, "CREATE TABLE change_log (")
    assert "CONSTRAINT uq_change_log_proposal_id UNIQUE (proposal_id)" in log
    assert "CONSTRAINT uq_change_log_undoes_id UNIQUE (undoes_id)" in log
    assert "CONSTRAINT ck_change_log_actor CHECK (actor IN ('po', 'rene', 'pipeline'))" in log
    assert "CREATE INDEX ix_change_log_at ON change_log (at)" in upgrade


def test_a_graph_gets_its_model_provider(offline_sql: str) -> None:
    """0017 (ADR-062): one row per graph the admin set, its provider checked."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0016 -> 0017") :]
    table = _statement(upgrade, "CREATE TABLE model_assignment (")
    assert "CONSTRAINT ck_model_assignment_provider CHECK (provider IN ('local', 'mistral'))" in table
    assert "CONSTRAINT pk_model_assignment PRIMARY KEY (graph)" in table


def test_a_graph_gets_its_model_and_the_workbench_keeps_its_answers(offline_sql: str) -> None:
    """0018 (TC.14, TC.15): a model beside the provider; the workbench's sessions, notes and answers."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0017 -> 0018") :]
    assert "ALTER TABLE model_assignment ADD COLUMN model VARCHAR(100)" in upgrade
    answer = _statement(upgrade, "CREATE TABLE bench_answer (")
    assert "CONSTRAINT ck_bench_answer_slot CHECK (slot IN ('a', 'b'))" in answer
    assert "CONSTRAINT ck_bench_answer_verdict CHECK (verdict IN ('ok', 'partial', 'wrong'))" in answer
    assert "REFERENCES bench_session (id) ON DELETE CASCADE" in answer
    assert "REFERENCES run (id) ON DELETE SET NULL" in answer
    question = _statement(upgrade, "CREATE TABLE bench_question (")
    assert "CONSTRAINT pk_bench_question PRIMARY KEY (session_id, question_id)" in question


def test_what_happened_and_who_did_it_is_one_table(offline_sql: str) -> None:
    """0019 (P4, ADR-064): `activity_event`, its type and actor checked, `username` defaulting to `local`."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0018 -> 0019") :]
    table = _statement(upgrade, "CREATE TABLE activity_event (")
    assert "username VARCHAR(64) DEFAULT 'local' NOT NULL" in table
    assert "CONSTRAINT ck_activity_event_actor CHECK (actor IN ('po', 'rene', 'pipeline', 'system'))" in table
    assert "REFERENCES run (id) ON DELETE SET NULL" in table
    assert "CREATE INDEX ix_activity_event_username_at ON activity_event (username, at)" in upgrade


def test_a_bench_answer_knows_its_mode_and_its_turn(offline_sql: str) -> None:
    """0020 (TC.17): alone or a turn of a conversation; existing rows read alone, turn 1."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0019 -> 0020") :]
    assert "ADD COLUMN mode VARCHAR(12) DEFAULT 'alone' NOT NULL" in upgrade
    assert "CONSTRAINT ck_bench_answer_mode CHECK (mode IN ('alone', 'conversation'))" in upgrade
    assert "ADD COLUMN turn SMALLINT DEFAULT '1' NOT NULL" in upgrade


def test_a_step_eval_run_is_one_row_its_export_kept_once(offline_sql: str) -> None:
    """0024 (TC.32, ADR-095): `eval_run`, its vocabularies checked, the kept file's path unique (the import
    runs once), the history read by kind and time."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0023 -> 0024") :]
    table = _statement(upgrade, "CREATE TABLE eval_run (")
    statuses = "'running', 'done', 'failed', 'stopped', 'interrupted'"
    assert f"CONSTRAINT ck_eval_run_status CHECK (status IN ({statuses}))" in table
    assert "CONSTRAINT ck_eval_run_source CHECK (source IN ('make', 'console', 'import'))" in table
    assert "CONSTRAINT ck_eval_run_provider CHECK (provider IN ('local', 'mistral'))" in table
    assert "CONSTRAINT uq_eval_run_export UNIQUE (export)" in table
    assert "CREATE INDEX ix_eval_run_kind_started_at ON eval_run (kind, started_at)" in upgrade


def test_a_guided_card_can_be_replaced(offline_sql: str) -> None:
    """0033 (rev 2 layer 4a, ADR-113): `replaced` checked in; it fits the column as it is (8 characters,
    `rejected`'s width since 0016)."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0032 -> 0033") :]
    upgrade = upgrade[: upgrade.index("UPDATE alembic_version")]
    assert "ALTER TABLE change_proposal DROP CONSTRAINT ck_change_proposal_status" in upgrade
    statuses = "'waiting', 'applied', 'rejected', 'stale', 'done', 'replaced'"
    assert f"CONSTRAINT ck_change_proposal_status CHECK (status IN ({statuses}))" in upgrade
    assert "ALTER COLUMN" not in upgrade and len("replaced") == len("rejected")


def test_the_replaced_card_migration_downgrades_to_the_old_check(monkeypatch: pytest.MonkeyPatch) -> None:
    """Down puts the check back (a row holding `replaced` refuses it: the live test)."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.downgrade(config, "0033:0032", sql=True)
    get_settings.cache_clear()
    down = buffer.getvalue()
    statuses = "'waiting', 'applied', 'rejected', 'stale', 'done'"
    assert f"CONSTRAINT ck_change_proposal_status CHECK (status IN ({statuses}))" in down


def test_the_run_work_log_is_closed_indexed_and_goes_with_its_run(offline_sql: str) -> None:
    """0037 (R7, ADR-126): the kind and the phase are closed vocabularies; a run's rows go with it."""
    assert (
        "CONSTRAINT ck_run_work_kind CHECK (kind IN ('feedback', 'need', 'request', 'theme', 'story', 'bug'))"
        in (offline_sql)
    )
    assert "CONSTRAINT ck_run_work_phase CHECK (phase IN ('start', 'end', 'fail'))" in offline_sql
    assert (
        "FOREIGN KEY(run_id) REFERENCES run (id) ON DELETE CASCADE"
        in offline_sql.split("CREATE TABLE run_work")[1]
    )
    assert "CREATE INDEX ix_run_work_kind_object_id_id ON run_work (kind, object_id, id)" in offline_sql


def _down_sql(monkeypatch: pytest.MonkeyPatch, span: str) -> str:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user@db.invalid/copilot")
    get_settings.cache_clear()
    buffer = io.StringIO()
    config = alembic_config()
    config.output_buffer = buffer
    command.downgrade(config, span, sql=True)
    get_settings.cache_clear()
    return buffer.getvalue()


def test_a_rejected_story_is_set_aside_and_may_still_be_deleted(offline_sql: str) -> None:
    """0038 (ADR-127): the rows move, the column fits `set_aside`, both checks hold the new name, and the feed
    takes `story.set_aside` and `story.taken_back` while it keeps `story.rejected` for its old rows."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0037 -> 0038") :]
    upgrade = upgrade[: upgrade.index("UPDATE alembic_version")]
    assert "UPDATE story SET status = 'set_aside' WHERE status = 'rejected'" in upgrade
    assert "ALTER TABLE story ALTER COLUMN status TYPE VARCHAR(9)" in upgrade
    statuses = "'draft', 'approved', 'pushed', 'set_aside'"
    assert f"CONSTRAINT ck_story_status CHECK (status IN ({statuses}))" in upgrade
    assert "CHECK (deleted_at IS NULL OR status IN ('draft', 'set_aside'))" in upgrade
    checked = upgrade[upgrade.index("ck_activity_event_type CHECK") :]
    assert "'story.rejected'" in checked and "'story.set_aside', 'story.taken_back'" in checked


def test_the_set_aside_migration_downgrades_to_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """Down moves the rows and the feed's `story.set_aside` back, then the old column and checks."""
    down = _down_sql(monkeypatch, "0038:0037")
    assert "UPDATE activity_event SET type = 'story.rejected' WHERE type = 'story.set_aside'" in down
    assert "UPDATE story SET status = 'rejected' WHERE status = 'set_aside'" in down
    assert "ALTER TABLE story ALTER COLUMN status TYPE VARCHAR(8)" in down
    assert "CHECK (status IN ('draft', 'approved', 'pushed', 'rejected'))" in down
    assert "CHECK (deleted_at IS NULL OR status IN ('draft', 'rejected'))" in down
    assert "'story.taken_back'" not in down.split("ck_activity_event_type CHECK")[-1]


def test_the_po_s_verdict_on_a_need_is_an_operation(offline_sql: str) -> None:
    """0039 (ADR-127): `judge_need` checked in on both change tables; it fits the columns as they are (12
    characters, `create_theme`'s width since 0028)."""
    upgrade = offline_sql[offline_sql.index("Running upgrade 0038 -> 0039") :]
    upgrade = upgrade[: upgrade.index("UPDATE alembic_version")]
    for table in ("change_log", "change_proposal"):
        assert f"ALTER TABLE {table} DROP CONSTRAINT ck_{table}_operation" in upgrade
        assert f"CONSTRAINT ck_{table}_operation CHECK (operation IN (" in upgrade
    assert "'reclassify', 'judge_need')" in upgrade
    assert "ALTER COLUMN" not in upgrade and len("judge_need") <= len("create_theme")
