"""A bench session is one model (ADR-120): the model, the mode and a generated name move onto the session; the
PO's verdict becomes a grade from 1 to 5.

- `bench_session` gains `name` (unique, String(60)), `description`, `provider`, `model`, `mode` and
  `recorded` (a thread's recording, never asked); `label` goes (`name` replaces it).
- `bench_answer` loses `slot` (no René A / René B) and `mode` (the session's now), its index becomes
  `(session_id, question_id, asked_at)`, and `verdict` (ok / partial / wrong) becomes `grade` (SmallInteger,
  CHECK 1 to 5, NULL: not graded).

**Data step:** every bench row is deleted first (the sessions; their questions and answers by the cascade,
and explicitly here so the step does not lean on it). Old sessions mixed models in one slot after relaunches,
their labels said nothing of what was tested, and a split would carry that noise into the new pages (owner,
plan §2). On a server, the owner takes a `pg_dump` of the three bench tables before this runs. The question
sets are files (`evals/assistant/sets/`) and stay untouched.

Written by hand to match `app/db/models.py::BenchSession` and `BenchAnswer` (no database at hand to
autogenerate; `alembic check` confirms it on the stack). Downgrade deletes the rows again and restores the old
columns (a slot `a`, a verdict per row cannot be rebuilt from a grade).

Revision ID: 0027
Revises: 0026 (create operation)
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROVIDERS = ("local", "mistral")  # the environment's providers, for the downgrade of `bench_answer.provider`
MODES = ("alone", "conversation")  # `BenchMode`
SLOTS = ("a", "b")  # the old `BenchSlot`, for the downgrade
VERDICTS = ("ok", "partial", "wrong")  # the old `BenchVerdict`, for the downgrade
OLD_INDEX = "ix_bench_answer_session_id_question_id_slot_asked_at"
NEW_INDEX = "ix_bench_answer_session_id_question_id_asked_at"


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    """A closed vocabulary as `app/db/models.py::choice` writes it: VARCHAR + CHECK `ck_<table>_<name>`."""
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def _delete_rows() -> None:
    """Every bench row, answers and questions first: nothing of the old A/B sessions is carried over."""
    for table in ("bench_answer", "bench_question", "bench_session"):
        op.execute(sa.text(f"DELETE FROM {table}"))


def upgrade() -> None:
    _delete_rows()
    op.drop_column("bench_session", "label")
    op.add_column("bench_session", sa.Column("name", sa.String(length=60), nullable=False))
    op.create_unique_constraint(op.f("uq_bench_session_name"), "bench_session", ["name"])
    op.add_column("bench_session", sa.Column("description", sa.Text(), nullable=True))
    # a catalog provider id (0030, ADR-121), open like `model_assignment.provider`
    op.add_column("bench_session", sa.Column("provider", sa.String(length=16), nullable=False))
    op.add_column("bench_session", sa.Column("model", sa.String(length=100), nullable=False))
    op.add_column(
        "bench_session",
        sa.Column("mode", _choice(MODES, "mode"), server_default="alone", nullable=False),
    )
    op.add_column(
        "bench_session", sa.Column("recorded", sa.Boolean(), server_default=sa.false(), nullable=False)
    )

    op.drop_index(op.f(OLD_INDEX), table_name="bench_answer")
    op.drop_column("bench_answer", "slot")  # its CHECK goes with it
    op.drop_column("bench_answer", "mode")
    op.drop_column("bench_answer", "verdict")
    op.add_column("bench_answer", sa.Column("grade", sa.SmallInteger(), nullable=True))
    op.create_check_constraint(op.f("ck_bench_answer_grade"), "bench_answer", "grade BETWEEN 1 AND 5")
    op.create_index(op.f(NEW_INDEX), "bench_answer", ["session_id", "question_id", "asked_at"])
    # the answer's provider is a catalog provider id too (0030 left it closed: the bench had not merged yet)
    op.drop_constraint(op.f("ck_bench_answer_provider"), "bench_answer", type_="check")
    op.alter_column(
        "bench_answer", "provider", existing_type=sa.String(length=7), type_=sa.String(length=16)
    )


def downgrade() -> None:
    _delete_rows()
    op.alter_column(
        "bench_answer", "provider", existing_type=sa.String(length=16), type_=sa.String(length=7)
    )
    op.create_check_constraint(
        op.f("ck_bench_answer_provider"), "bench_answer", sa.column("provider").in_(PROVIDERS)
    )
    op.drop_index(op.f(NEW_INDEX), table_name="bench_answer")
    op.drop_constraint(op.f("ck_bench_answer_grade"), "bench_answer", type_="check")
    op.drop_column("bench_answer", "grade")
    op.add_column("bench_answer", sa.Column("verdict", _choice(VERDICTS, "verdict"), nullable=True))
    op.add_column(
        "bench_answer", sa.Column("mode", _choice(MODES, "mode"), server_default="alone", nullable=False)
    )
    op.add_column("bench_answer", sa.Column("slot", _choice(SLOTS, "slot"), nullable=False))
    op.create_index(op.f(OLD_INDEX), "bench_answer", ["session_id", "question_id", "slot", "asked_at"])

    for column in ("recorded", "mode", "model", "provider", "description"):
        op.drop_column("bench_session", column)
    op.drop_constraint(op.f("uq_bench_session_name"), "bench_session", type_="unique")
    op.drop_column("bench_session", "name")
    op.add_column("bench_session", sa.Column("label", sa.String(length=200), nullable=False))
