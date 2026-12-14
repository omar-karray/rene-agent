"""The two-step analysis (ADR-127 (3)): the PO's verdict on a need is an operation of its own, `judge_need`.

- `change_log.operation`, `change_proposal.operation` (VARCHAR + CHECK): `judge_need`, the PO's verdict over
  grounding's (`feedback_need.resolution`), logged and undoable like every change. It fits the columns' 12
  characters (`create_theme`'s width, since 0028).

No new column: the verdict is `feedback_need.resolution`, as grounding writes it; who judged last is the
change log's. Downgrade puts the check back: it refuses while an entry or a proposal holds `judge_need`.

Revision ID: 0039
Revises: 0038 (the stories lane: a story set aside)
Create Date: 2026-12-14
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0039"
down_revision: str | None = "0038"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPERATIONS_BEFORE = (
    "rename",
    "merge",
    "move",
    "delete",
    "place",
    "reanalyse",
    "reprioritize",
    "create",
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
OPERATIONS = (*OPERATIONS_BEFORE, "judge_need")
CHANGE_TABLES = ("change_log", "change_proposal")


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def upgrade() -> None:
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS)


def downgrade() -> None:
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS_BEFORE)
