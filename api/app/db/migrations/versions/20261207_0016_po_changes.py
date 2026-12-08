"""The PO changes the analysis, René proposes (René v2 P3, ADR-063): own titles, proposals, a change log.

- `request.po_title`, `theme.po_label`: the PO's title or label, shown instead of the generated one when set,
  never written by a run.
- `change_proposal`: a change René proposed in the chat, waiting for the PO's decision at an `interrupt()`.
- `change_log`: every applied change (who, through what, before, after, its inverse for undo); unique on
  `proposal_id` (a proposal applies once) and on `undoes_id` (an entry is undone once).

Additive: no row is touched. Downgrade: drop the two tables and the two columns.

Revision ID: 0016
Revises: 0015 (grounding)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPERATIONS = ("rename", "merge", "move", "delete", "place", "reanalyse")
STATUSES = ("waiting", "applied", "rejected", "stale")
ACTORS = ("po", "rene", "pipeline")
VIAS = ("chat", "screen", "run")


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.add_column("request", sa.Column("po_title", sa.String(length=300), nullable=True))
    op.add_column("theme", sa.Column("po_label", sa.String(length=200), nullable=True))

    op.create_table(
        "change_proposal",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("thread_id", sa.String(length=64), nullable=True),
        sa.Column("operation", _choice(OPERATIONS, "operation"), nullable=False),
        sa.Column("targets", jsonb, nullable=False),
        sa.Column("payload", jsonb, nullable=False),
        sa.Column("expected", jsonb, nullable=False),
        sa.Column("diff", jsonb, nullable=False),
        sa.Column("status", _choice(STATUSES, "status"), server_default="waiting", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["chat_thread.id"],
            name=op.f("fk_change_proposal_thread_id_chat_thread"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_change_proposal")),
    )
    op.create_index(op.f("ix_change_proposal_thread_id"), "change_proposal", ["thread_id"])
    op.create_index(op.f("ix_change_proposal_status_created_at"), "change_proposal", ["status", "created_at"])

    op.create_table(
        "change_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("proposal_id", sa.Integer(), nullable=True),
        sa.Column("actor", _choice(ACTORS, "actor"), nullable=False),
        sa.Column("via", _choice(VIAS, "via"), nullable=False),
        sa.Column("thread_id", sa.String(length=64), nullable=True),
        sa.Column("run_id", sa.Integer(), nullable=True),
        sa.Column("operation", _choice(OPERATIONS, "operation"), nullable=False),
        sa.Column("targets", jsonb, nullable=False),
        sa.Column("before", jsonb, nullable=False),
        sa.Column("after", jsonb, nullable=False),
        sa.Column("inverse", jsonb, nullable=True),
        sa.Column("undoes_id", sa.Integer(), nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["proposal_id"], ["change_proposal.id"], name=op.f("fk_change_log_proposal_id_change_proposal")
        ),
        sa.ForeignKeyConstraint(["run_id"], ["run.id"], name=op.f("fk_change_log_run_id_run")),
        sa.ForeignKeyConstraint(
            ["undoes_id"], ["change_log.id"], name=op.f("fk_change_log_undoes_id_change_log")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_change_log")),
        sa.UniqueConstraint("proposal_id", name=op.f("uq_change_log_proposal_id")),
        sa.UniqueConstraint("undoes_id", name=op.f("uq_change_log_undoes_id")),
    )
    op.create_index(op.f("ix_change_log_at"), "change_log", ["at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_change_log_at"), table_name="change_log")
    op.drop_table("change_log")
    op.drop_index(op.f("ix_change_proposal_status_created_at"), table_name="change_proposal")
    op.drop_index(op.f("ix_change_proposal_thread_id"), table_name="change_proposal")
    op.drop_table("change_proposal")
    op.drop_column("theme", "po_label")
    op.drop_column("request", "po_title")
