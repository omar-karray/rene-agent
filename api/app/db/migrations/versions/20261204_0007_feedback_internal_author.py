"""Relayed feedback (TT.3, ADR-040): `feedback.internal_author`, written by Cadenza's own staff.

A sales rep relaying a customer (signal #8) writes from Cadenza's domain, which belongs to no account. The
ingest graph's `attribute_relayed` step marks such rows and links each to the one account its text names;
scoring reads the mark (`domain.scoring.Evidence.internal_author`: one account, or only staff, carrying a
request is single-account pressure). Existing rows default to false: the next ingest run marks them.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "feedback",
        sa.Column("internal_author", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("feedback", "internal_author")
