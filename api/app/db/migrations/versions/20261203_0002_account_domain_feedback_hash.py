"""Ingest (T3.2): `account.domain` to match senders, `feedback.content_hash` to drop cross-channel duplicates.

Both columns are NOT NULL without a default: no code wrote either table before this revision (accounts are
loaded by `make seed T=accounts`, feedback by the ingest graph, both introduced with it).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("account", sa.Column("domain", sa.String(length=255), nullable=False))
    op.create_unique_constraint(op.f("uq_account_domain"), "account", ["domain"])
    op.add_column("feedback", sa.Column("content_hash", sa.String(length=64), nullable=False))
    op.create_index(op.f("ix_feedback_content_hash"), "feedback", ["content_hash"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_feedback_content_hash"), table_name="feedback")
    op.drop_column("feedback", "content_hash")
    op.drop_constraint(op.f("uq_account_domain"), "account", type_="unique")
    op.drop_column("account", "domain")
