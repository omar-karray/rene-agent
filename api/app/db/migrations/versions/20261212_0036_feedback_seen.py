"""The PO's « ouvert » mark on a feedback (Flux as the PO's inbox, design-2/flux/spec.md § 6): one new table.

- `feedback_seen`: one row per (person, feedback) the person opened; `person` is the acting user (String(64),
  the username ADR-116's claims hold), `feedback_id` cascades with its feedback, `seen_at` is written by code
  from the project's clock (rule 13), hence no server default. The primary key `(person, feedback_id)` serves
  every read (one person's marks among a page's ids, the « À lire » view's NOT EXISTS).

No data step: nobody has opened anything yet, so every feedback starts « non ouvert ». Written by hand to
match `app/db/models.py::FeedbackSeen` (no database at hand to autogenerate; `alembic check` confirms it on
the stack). Downgrade drops the table.

Revision ID: 0036
Revises: 0035 (René signs people in himself)
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0036"
down_revision: str | None = "0035"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "feedback_seen",
        sa.Column("person", sa.String(length=64), nullable=False),
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["feedback_id"],
            ["feedback.id"],
            name=op.f("fk_feedback_seen_feedback_id_feedback"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("person", "feedback_id", name=op.f("pk_feedback_seen")),
    )


def downgrade() -> None:
    op.drop_table("feedback_seen")
