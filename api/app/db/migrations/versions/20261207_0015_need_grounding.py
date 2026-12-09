"""A need grounded in the product's documentation (analysis v2, ADR-059): three columns on `feedback_need`.

- `resolution`: what the wiki says about the need (`exists` | `known_limit` | `shipped` | `defect` | `new`),
  NULL until grounded; a closed vocabulary (VARCHAR + CHECK `ck_feedback_need_resolution`).
- `grounding` (JSONB): the sections retrieved and cited, the reading's kind before grounding, whether code
  decided without a model call, the reason.
- `grounded_run_id`: the run that grounded it.

Additive, nullable: no row is touched; the next analysis grounds the needs. Downgrade: drop the three.

Revision ID: 0015
Revises: 0014 (the need is the unit)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RESOLUTIONS = ("exists", "known_limit", "shipped", "defect", "new")


def upgrade() -> None:
    op.add_column(
        "feedback_need",
        sa.Column(
            "resolution",
            sa.Enum(*RESOLUTIONS, name="resolution", native_enum=False, create_constraint=True, length=11),
            nullable=True,
        ),
    )
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.add_column("feedback_need", sa.Column("grounding", jsonb, nullable=True))
    op.add_column("feedback_need", sa.Column("grounded_run_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_feedback_need_grounded_run_id_run"), "feedback_need", "run", ["grounded_run_id"], ["id"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_feedback_need_grounded_run_id_run"), "feedback_need", type_="foreignkey")
    op.drop_column("feedback_need", "grounded_run_id")
    op.drop_column("feedback_need", "grounding")
    op.drop_column("feedback_need", "resolution")
