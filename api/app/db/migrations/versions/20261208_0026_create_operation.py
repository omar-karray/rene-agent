"""P7 (ADR-065, amended): `create`, a new request René wrote in the guided analysis, the PO's to accept.

`change_log.operation` and `change_proposal.operation` gain `create`: the guided analysis (`app/analysis/
guided/`) proposes each new request as a change, applied only on the PO's decision, logged and undoable like
the other operations. The column is long enough already (12 characters, 0022). Downgrade restores the CHECKs
(it refuses while a row holds `create`).

Written by hand to match `app/db/models.py::ChangeOperation` (no database at hand to autogenerate; `alembic
check` confirms it on the stack). The lead re-chains it after the migrations merged before it.

Revision ID: 0026
Revises: 0025 (bench error kind)
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPERATIONS_BEFORE = ("rename", "merge", "move", "delete", "place", "reanalyse", "reprioritize")
OPERATIONS = (*OPERATIONS_BEFORE, "create")
CHANGE_TABLES = ("change_log", "change_proposal")


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, f"{column} IN ({', '.join(repr(v) for v in values)})")


def upgrade() -> None:
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS)


def downgrade() -> None:
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS_BEFORE)
