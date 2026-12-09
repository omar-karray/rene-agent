"""The need is the unit of analysis (analysis v2, ADR-057): `feedback_need`, and the two constraints it lifts.

- `feedback_need`: one row per thing to build or fix that the reading found in a feedback (kind `feature` or
  `bug`, a French statement, 1-3 verbatim quotes, a canon module or NULL, its own vector), unique by
  `(feedback_id, position)`. It belongs to its feedback (`ON DELETE CASCADE`) and to the run that read it,
  and points at the request it backs once grouped (`request_id`, `ON DELETE SET NULL`: deleting a request
  reopens its needs, as the console's reset does).
- `theme.user_problems` (JSONB list, NULL before v2) beside `user_problem`, which readers keep reading.
- `request.centroid` (vector(768), NULL before v2): the unit mean of its needs' vectors.
- A feedback with two needs may back two requests: the unique index `ix_evidence_feedback_id` (0008) becomes a
  plain index (the primary key `(request_id, feedback_id)` still counts a feedback once per request).
- A theme may hold many requests: `uq_request_theme_id_kind` (0011) is dropped.

Additive except the two lifted constraints: no row is touched (derived data is rebuilt by the next analysis,
ADR-049). Downgrade: the reverse, and it fails while a feedback backs two requests or a theme holds two
requests of one kind (the old constraints cannot hold them): reset the analysis first (`make reanalyze`).

Revision ID: 0014
Revises: 0013 (TC.11, the step names)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_need",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum("feature", "bug", name="kind", native_enum=False, create_constraint=True, length=7),
            nullable=False,
        ),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("quotes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("module", sa.String(length=32), nullable=True),
        sa.Column("embedding", Vector(768), nullable=True),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("request_id", sa.Integer(), nullable=True),
        sa.Column("read_run_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["feedback_id"],
            ["feedback.id"],
            name=op.f("fk_feedback_need_feedback_id_feedback"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["request.id"],
            name=op.f("fk_feedback_need_request_id_request"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(["read_run_id"], ["run.id"], name=op.f("fk_feedback_need_read_run_id_run")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback_need")),
        sa.UniqueConstraint("feedback_id", "position", name=op.f("uq_feedback_need_feedback_id_position")),
    )
    op.create_index(op.f("ix_feedback_need_request_id"), "feedback_need", ["request_id"], unique=False)
    op.add_column("theme", sa.Column("user_problems", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column("request", sa.Column("centroid", Vector(768), nullable=True))
    op.drop_index("ix_evidence_feedback_id", table_name="evidence")
    op.create_index("ix_evidence_feedback_id", "evidence", ["feedback_id"], unique=False)
    op.drop_constraint("uq_request_theme_id_kind", "request", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint("uq_request_theme_id_kind", "request", ["theme_id", "kind"])
    op.drop_index("ix_evidence_feedback_id", table_name="evidence")
    op.create_index("ix_evidence_feedback_id", "evidence", ["feedback_id"], unique=True)
    op.drop_column("request", "centroid")
    op.drop_column("theme", "user_problems")
    op.drop_index(op.f("ix_feedback_need_request_id"), table_name="feedback_need")
    op.drop_table("feedback_need")
