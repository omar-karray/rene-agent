"""Rev 2 layer 4a, L4.5 (ADR-113, the owner's decision 4 of 2026-12-11): a guided card « remplacée ».

- `change_proposal.status` (VARCHAR + CHECK): `replaced`, the guided analysis's card the PO disagreed with,
  closed when René proposed his own for that need: never applied, no longer decidable. It fits the column's 8
  characters (`rejected`'s width, since 0016).

No activity kind: René's own card is told by its own `proposal.decided`; the one it closes is said in the
conversation. Downgrade puts the check back: it refuses while a proposal holds `replaced`.

Revision ID: 0033
Revises: 0032 (a provider deleted)
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES_BEFORE = ("waiting", "applied", "rejected", "stale", "done")
STATUSES = (*STATUSES_BEFORE, "replaced")


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def upgrade() -> None:
    _set_check("change_proposal", "status", STATUSES)


def downgrade() -> None:
    _set_check("change_proposal", "status", STATUSES_BEFORE)
