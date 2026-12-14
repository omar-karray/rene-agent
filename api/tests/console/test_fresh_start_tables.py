"""The fresh start's database lists (`app/console/fresh_start/tables.py`): read from the models' metadata,
so a table added later is wiped by default and the keep-list cannot name a table that does not exist."""

import pytest
from sqlalchemy import Column, ForeignKey, Integer, MetaData, Table

from app.console.fresh_start.tables import (
    CHECKPOINT_TABLES,
    KEPT,
    SCHEMA_VERSIONS,
    classify,
    foreign_keys_into,
    truncate_statement,
    wiped_tables,
)
from app.db.models import Base

METADATA = Base.metadata


def test_the_keep_list_names_real_tables_each_with_its_reason() -> None:
    assert set(KEPT) <= set(METADATA.tables)
    assert all(reason.strip() for reason in KEPT.values())


def test_every_table_of_the_models_is_kept_or_wiped_never_both() -> None:
    wiped = set(wiped_tables(METADATA))
    assert set(KEPT).isdisjoint(wiped)
    assert set(KEPT) | (wiped - set(CHECKPOINT_TABLES)) == set(METADATA.tables)


def test_a_table_added_to_the_models_is_wiped_by_default() -> None:
    metadata = MetaData()
    for table in METADATA.tables.values():
        table.to_metadata(metadata)
    Table("next_feature", metadata, Column("id", Integer, primary_key=True))
    assert "next_feature" in wiped_tables(metadata)


def test_the_sign_in_and_the_consoles_configuration_are_kept() -> None:
    assert set(KEPT) == {
        "auth_account",
        "auth_attempt",
        "provider",
        "provider_secret",
        "model",
        "model_assignment",
    }


def test_the_input_the_derived_data_and_the_sessions_go() -> None:
    wiped = set(wiped_tables(METADATA))
    assert {
        "account",  # customer accounts: input, seeded again
        "auth_session",  # everyone signs in again
        "feedback",
        "feedback_need",
        "request",
        "theme",
        "story",  # stories and bug sheets
        "run",
        "run_work",
        "llm_call",
        "chat_thread",
        "change_proposal",
        "change_log",
        "activity_event",
        "bench_session",
        "eval_run",
        "knowledge_chunk",
    } <= wiped
    assert set(CHECKPOINT_TABLES) <= wiped  # LangGraph's paused threads, outside the metadata


def test_the_schemas_versions_are_never_wiped() -> None:
    assert set(SCHEMA_VERSIONS).isdisjoint(wiped_tables(METADATA))
    assert "checkpoint_migrations" in SCHEMA_VERSIONS  # LangGraph's own version rows: its setup reads them


def test_no_kept_table_points_at_a_wiped_one() -> None:
    """`TRUNCATE` without `CASCADE` would refuse it, and `CASCADE` would empty the kept table."""
    assert foreign_keys_into(METADATA, KEPT, wiped_tables(METADATA)) == []


def test_a_kept_table_pointing_at_a_wiped_one_is_found() -> None:
    metadata = MetaData()
    Table("feedback", metadata, Column("id", Integer, primary_key=True))
    Table("kept", metadata, Column("id", Integer, primary_key=True), Column("fb", ForeignKey("feedback.id")))
    assert foreign_keys_into(metadata, ["kept"], ["feedback"]) == ["kept.fb -> feedback"]


def test_the_live_database_is_sorted_out_and_refused_when_a_table_is_unknown_or_missing() -> None:
    live = set(METADATA.tables) | set(CHECKPOINT_TABLES) | set(SCHEMA_VERSIONS)
    sound = classify(live, METADATA)
    assert sound.refusals == []
    assert set(sound.kept) == set(KEPT)
    assert set(sound.wiped) == set(wiped_tables(METADATA))

    drifted = classify((live - {"story"}) | {"feature_request"}, METADATA)
    assert drifted.unknown == ("feature_request",)
    assert drifted.missing == ("story",)
    assert len(drifted.refusals) == 2


def test_langgraphs_tables_are_optional() -> None:
    """A database where no graph ever paused has no checkpoint tables yet: nothing to wipe there."""
    plan = classify(set(METADATA.tables) | {"alembic_version"}, METADATA)
    assert plan.refusals == []
    assert not set(CHECKPOINT_TABLES) & set(plan.wiped)


def test_one_truncate_restarts_the_sequences_and_never_cascades() -> None:
    statement = truncate_statement(["feedback", "checkpoint_writes"])
    assert statement == 'TRUNCATE TABLE "feedback", "checkpoint_writes" RESTART IDENTITY'
    assert "CASCADE" not in statement


@pytest.mark.parametrize("name", ["feedback; drop table auth_account", "Feedback", 'a"b'])
def test_only_plain_table_names_reach_the_sql(name: str) -> None:
    with pytest.raises(ValueError):
        truncate_statement([name])


def test_an_empty_truncate_is_refused() -> None:
    with pytest.raises(ValueError):
        truncate_statement([])
