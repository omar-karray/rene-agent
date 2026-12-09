"""A story keeps its relative estimate (T6.3, ADR-043): `story.estimate` (JSONB).

`story.points` and `story.invest` exist since 0001, unused until now. The stories graph fills the three:
- `invest`: the INVEST critic's last verdict (`domain.invest.InvestVerdict`), or `{"failure": …}` when the
  critique could not be made (the story still reaches the PO);
- `estimate`: the relative estimate (`domain.estimation.Estimate`: points, rationale, the references shown and
  the comparison with each, drivers, the split), or `{"failure": …}`;
- `points`: the estimate's points, which prioritize reads as Effort once the story is approved or pushed.
NULL in the three: a story drafted before T6.2/T6.3, or one being drafted again.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("story", sa.Column("estimate", postgresql.JSONB(astext_type=sa.Text()), nullable=True))


def downgrade() -> None:
    op.drop_column("story", "estimate")
