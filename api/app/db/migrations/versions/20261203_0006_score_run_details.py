"""Persisted prioritization (T5.3, ADR-039): each score row knows its run and keeps the model's judgment.

- `score.run_id`: the prioritize run an agent row comes from (NULL for a PO override). The latest run with
  agent rows is the ranking's source; older runs stay as history.
- `score.details` (JSONB): what code needs to re-rank without the model and what the PO reads: for an
  agent row the Impact level, its justification and cited feedback, the T-shirt size and its rationale, the
  MoSCoW ceiling and its justification, the explanation's citations, and the rank and category at run time;
  for a PO row the overridden values (`prioritize_ranking.Override`).

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("score", sa.Column("run_id", sa.Integer(), nullable=True))
    op.create_foreign_key(op.f("fk_score_run_id_run"), "score", "run", ["run_id"], ["id"])
    op.create_index(op.f("ix_score_run_id"), "score", ["run_id"])
    op.add_column("score", sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column("score", "details")
    op.drop_index(op.f("ix_score_run_id"), table_name="score")
    op.drop_constraint(op.f("fk_score_run_id_run"), "score", type_="foreignkey")
    op.drop_column("score", "run_id")
