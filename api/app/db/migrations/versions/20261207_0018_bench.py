"""The Mistral model per graph (TC.14) and the question workbench's records (TC.15).

- `model_assignment.model`: the provider's model chosen in the console (`mistral-small-…` beside the default
  `mistral-medium-…`); NULL: the model the environment configures for that provider.
- `bench_session`: one sitting of the question workbench, a question set asked to René on one or two models.
- `bench_question`: what the PO wrote about a question of that sitting (edited text, expected answer,
  observation).
- `bench_answer`: one answer per question, chat (A or B) and model, with its own copy of the question and the
  answer (it outlives its thread), its run (SET NULL when the run goes), the tools it called, its time and
  tokens, and the PO's verdict.

The PO's evaluation records: « Reset analysis » never touches them; `make demo-bake` keeps them (FORMAT 8).
Additive. Downgrade: drop the three tables and the column.

Revision ID: 0018
Revises: 0017 (model per graph)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SLOTS = ("a", "b")
STATUSES = ("running", "done", "failed", "stopped")
VERDICTS = ("ok", "partial", "wrong")
PROVIDERS = ("local", "mistral")


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.add_column("model_assignment", sa.Column("model", sa.String(length=100), nullable=True))

    op.create_table(
        "bench_session",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("set_id", sa.String(length=40), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bench_session")),
    )
    op.create_index(op.f("ix_bench_session_set_id"), "bench_session", ["set_id"])

    op.create_table(
        "bench_question",
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=40), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("expected", sa.Text(), nullable=True),
        sa.Column("observation", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["bench_session.id"],
            name=op.f("fk_bench_question_session_id_bench_session"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("session_id", "question_id", name=op.f("pk_bench_question")),
    )

    op.create_table(
        "bench_answer",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.String(length=40), nullable=False),
        sa.Column("slot", _choice(SLOTS, "slot"), nullable=False),
        sa.Column("provider", _choice(PROVIDERS, "provider"), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("thread_id", sa.String(length=64), nullable=True),
        sa.Column("run_id", sa.Integer(), nullable=True),
        sa.Column("status", _choice(STATUSES, "status"), server_default="running", nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("refs", jsonb, server_default="[]", nullable=False),
        sa.Column("tools", jsonb, server_default="[]", nullable=False),
        sa.Column("seconds", sa.Float(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("verdict", _choice(VERDICTS, "verdict"), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("asked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["bench_session.id"],
            name=op.f("fk_bench_answer_session_id_bench_session"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["run.id"], name=op.f("fk_bench_answer_run_id_run"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bench_answer")),
    )
    op.create_index(
        op.f("ix_bench_answer_session_id_question_id_slot_asked_at"),
        "bench_answer",
        ["session_id", "question_id", "slot", "asked_at"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_bench_answer_session_id_question_id_slot_asked_at"), table_name="bench_answer")
    op.drop_table("bench_answer")
    op.drop_table("bench_question")
    op.drop_index(op.f("ix_bench_session_set_id"), table_name="bench_session")
    op.drop_table("bench_session")
    op.drop_column("model_assignment", "model")
