"""LLM call log (TC.4): every model call of a graph run, as sent and as answered, kept locally.

- `llm_system_prompt`: the instructions part, once per distinct text (SHA-256): a run's 273 extraction calls
  share one row instead of repeating ~6 KB each.
- `llm_call`: one row per call (a retry is its own row), linked to its run and node, ordered by `seq`.
  Deleted with its run.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "llm_system_prompt",
        sa.Column("sha", sa.String(length=64), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("sha", name=op.f("pk_llm_system_prompt")),
    )
    op.create_table(
        "llm_call",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("node", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("system_sha", sa.String(length=64), nullable=True),
        sa.Column("messages", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("response", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("seconds", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"], ["run.id"], name=op.f("fk_llm_call_run_id_run"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["system_sha"], ["llm_system_prompt.sha"], name=op.f("fk_llm_call_system_sha_llm_system_prompt")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_llm_call")),
        sa.UniqueConstraint("run_id", "seq", name=op.f("uq_llm_call_run_id_seq")),
    )
    op.create_index(op.f("ix_llm_call_run_id_node"), "llm_call", ["run_id", "node"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_llm_call_run_id_node"), table_name="llm_call")
    op.drop_table("llm_call")
    op.drop_table("llm_system_prompt")
