"""Analyze (T4.2): keep the two extraction outputs the schema had no column for.

- `feedback.suspicious_instruction`: the injection flag (hard rule 11). Theme naming leaves flagged items out
  of what the model reads, and the scoring path (TT.2) excludes them: the flag must outlive the extraction.
- `feedback.feature_requests`: the capabilities the customer asks for, as the model wrote them (a JSON list of
  short French phrases). Backlog matching (T4.4) starts from them; without the column it would have to call
  the model again on every item.

Both nullable, like the other analysis columns: NULL until the `analyze` graph has processed the row.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("feedback", sa.Column("suspicious_instruction", sa.Boolean(), nullable=True))
    op.add_column(
        "feedback", sa.Column("feature_requests", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("feedback", "feature_requests")
    op.drop_column("feedback", "suspicious_instruction")
