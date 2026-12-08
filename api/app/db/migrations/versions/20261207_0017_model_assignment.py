"""One model per graph, chosen in the console (René v2 P2, ADR-062): `model_assignment`.

One row per graph the admin set: its provider (`local` | `mistral`). A graph with no row uses the default from
the environment. Additive. Downgrade: drop the table.

Revision ID: 0017
Revises: 0016 (the PO's changes)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROVIDERS = ("local", "mistral")


def upgrade() -> None:
    op.create_table(
        "model_assignment",
        sa.Column("graph", sa.String(length=32), nullable=False),
        sa.Column(
            "provider",
            sa.Enum(*PROVIDERS, name="provider", native_enum=False, create_constraint=True, length=7),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("graph", name=op.f("pk_model_assignment")),
    )


def downgrade() -> None:
    op.drop_table("model_assignment")
