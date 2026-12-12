"""The cleanup's backlog read compiles for Postgres (offline: no database, the statements only)."""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.cleanup.facts import needs_query, requests_query, themes_query


@pytest.mark.parametrize("query", [requests_query, themes_query, needs_query])
def test_each_read_compiles_for_postgres(query: Callable[[], Any]) -> None:
    sql = str(query().compile(dialect=postgresql.dialect()))
    assert sql.startswith("SELECT")


def test_the_needs_read_leaves_out_placed_needs_and_flagged_feedback() -> None:
    sql = str(needs_query().compile(dialect=postgresql.dialect()))
    assert "request_id IS NULL" in sql and "suspicious" in sql
