"""Rev 2 layer 1, L4, LT and LN (ADR-113, ADR-117, ADR-118): the analysis' new facts and operations.

- `feedback.excluded_at`: « hors analyse », the PO took the whole feedback out (`exclude` / `include`);
  distinct from `reading_frozen_at`, which keeps a reading the PO shaped.
- `feedback_need.later_at`: « Plus tard », the need waits and comes back in the next « analyse »
  (« Sans suite » stays `excluded_at`). A need is set aside one way at a time (`one_aside`) and only while it
  is in no request (`aside_open`): the beta's rows already hold it (every write of `excluded_at` opens the
  need, `app/changes/`), so the constraint checks them as they are.
- `feedback_need.po_statement`, `feedback_need.origin`: the PO's own sentence beside René's, and who found
  the need (`reading` for every row read so far, `po` for one the PO adds or splits off). Its id is its key's
  number, `BES-n`: nothing to add, ids are never reused.
- The operation vocabularies of `change_log` and `change_proposal` (VARCHAR + CHECK, as 0026) gain rev 2's
  operations; each name fits the column's 12 characters, so only the CHECK changes.

Downgrade restores the CHECKs and drops the columns: it refuses while a row holds one of rev 2's operations,
and loses « plus tard », « hors analyse » and the PO's sentences.

Revision ID: 0028
Revises: 0027 (per user)
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPERATIONS_BEFORE = ("rename", "merge", "move", "delete", "place", "reanalyse", "reprioritize", "create")
OPERATIONS = (
    *OPERATIONS_BEFORE,
    "exclude",
    "include",
    "release",
    "create_theme",
    "merge_theme",
    "delete_theme",
    "edit_need",
    "split_need",
    "merge_needs",
    "add_need",
    "delete_need",
    "bug_status",
    "bug_severity",
    "reclassify",
)
CHANGE_TABLES = ("change_log", "change_proposal")
ORIGINS = ("reading", "po")
NEED_CHECKS = (
    ("one_aside", "later_at IS NULL OR excluded_at IS NULL"),
    ("aside_open", "request_id IS NULL OR (later_at IS NULL AND excluded_at IS NULL)"),
)


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def upgrade() -> None:
    op.add_column("feedback", sa.Column("excluded_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column("feedback_need", sa.Column("later_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("feedback_need", sa.Column("po_statement", sa.Text(), nullable=True))
    op.add_column(
        "feedback_need",
        sa.Column("origin", sa.String(length=7), server_default=ORIGINS[0], nullable=False),
    )
    op.create_check_constraint(op.f("ck_feedback_need_origin"), "feedback_need", in_list("origin", ORIGINS))
    for name, condition in NEED_CHECKS:
        op.create_check_constraint(op.f(f"ck_feedback_need_{name}"), "feedback_need", condition)

    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS)


def downgrade() -> None:
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS_BEFORE)

    for name, _ in reversed(NEED_CHECKS):
        op.drop_constraint(op.f(f"ck_feedback_need_{name}"), "feedback_need", type_="check")
    op.drop_constraint(op.f("ck_feedback_need_origin"), "feedback_need", type_="check")
    for column in ("origin", "po_statement", "later_at"):
        op.drop_column("feedback_need", column)

    op.drop_column("feedback", "excluded_at")
