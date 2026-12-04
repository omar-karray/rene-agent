"""Run rows are stamped by the database clock, never by the demo clock (`app/db/runs.py`)."""

from sqlalchemy.dialects import postgresql

from app.db.models import Run
from app.db.runs import finish_statement


def test_a_run_is_closed_at_the_database_clock() -> None:
    sql = str(finish_statement(7, {"saved": 3}).compile(dialect=postgresql.dialect()))
    assert "finished_at=now()" in sql


def test_a_run_opens_at_the_database_clock() -> None:
    default = Run.__table__.c.started_at.server_default
    assert default is not None and "now" in str(default.arg)
