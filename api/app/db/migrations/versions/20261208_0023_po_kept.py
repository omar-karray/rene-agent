"""P6a: what the PO shaped survives « Reset analysis » (ADR-065, `docs/reviews/p6-p7-grounding.md` §3).

Four facts, one nullable timestamp each, written only by the PO's changes (`app/changes/`) and cleared only by
a reset that forgets the PO's decisions:

- `request.po_kept_at`, `theme.po_kept_at`: the PO shaped this row (renamed it, merged into it, moved it,
  placed a need in it); a reset keeps it with its id, its texts and its needs.
- `feedback_need.excluded_at`: « Pas une demande »: the need is never grouped again.
- `feedback.reading_frozen_at`: the reading of this feedback is the PO's: the reading never replaces it and a
  reset of the readings keeps it.

The cascade (a kept theme keeps its requests, a kept request its needs, a kept need freezes its feedback's
reading) is derived by code (`app/changes/keep.py`), not stored. Additive: no row is rewritten. Downgrade
drops the four columns.

Revision ID: 0023
Revises: 0022 (TV.1 contract)
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = (
    ("request", "po_kept_at"),
    ("theme", "po_kept_at"),
    ("feedback_need", "excluded_at"),
    ("feedback", "reading_frozen_at"),
)


def upgrade() -> None:
    for table, column in COLUMNS:
        op.add_column(table, sa.Column(column, sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for table, column in reversed(COLUMNS):
        op.drop_column(table, column)
