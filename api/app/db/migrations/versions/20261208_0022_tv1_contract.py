"""TV.1 data contract: Prioritize v2 and Stories v2 (`docs/TV1_PLAN.md`).

What the two v2 stages need, written once by the lead before the builders start. Additive: no row is
rewritten.

- `score.fingerprint`, `score.facts` (agent rows): the hash of what the model judged, so a run re-judges only
  the requests whose needs or text changed; and the facts at run time (need and account ids, Reach,
  Confidence, RICE, rank, category, horizon), so code can tell a rationale that no longer matches today's
  figures.
- `story.drafted_run_id`, `story.batch_run_id`: the run that wrote the current text, and the batch that
  started it. `story.basis`: what the draft read (needs, the theme problem it solves, the ranking run and
  rank). `story.push_error`: the last failed push to Plane, so the PO can retry it. `story.parent_story_id`: a
  split's parent (used when splitting lands).
- `change_log.operation`, `change_proposal.operation`: `reprioritize`, a PO override of the ranking, logged
  and undoable like the analysis changes (ADR-063). The column grows from 9 to 12 characters.
- `activity_event.type`: `story.drafted`, `story.rejected`.

The run foreign keys are `ON DELETE SET NULL`: a story outlives the run that drafted it, as `activity_event`
does. Downgrade: drop the columns, restore the two CHECKs and the column length (it refuses while a row holds
a new value).

Revision ID: 0022
Revises: 0021 (account keys)
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OPERATIONS_BEFORE = ("rename", "merge", "move", "delete", "place", "reanalyse")
OPERATIONS = (*OPERATIONS_BEFORE, "reprioritize")
CHANGE_TABLES = ("change_log", "change_proposal")

TYPES_BEFORE = (
    "feedback.ingested",
    "run.started",
    "run.finished",
    "run.failed",
    "run.interrupted",
    "ranking.updated",
    "change.applied",
    "change.undone",
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
)
TYPES = (*TYPES_BEFORE, "story.drafted", "story.rejected")

STORY_RUN_KEYS = ("drafted_run_id", "batch_run_id")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, _in(column, values))


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())

    op.add_column("score", sa.Column("fingerprint", sa.String(length=64), nullable=True))
    op.add_column("score", sa.Column("facts", jsonb, nullable=True))

    op.add_column("story", sa.Column("drafted_run_id", sa.Integer(), nullable=True))
    op.add_column("story", sa.Column("batch_run_id", sa.Integer(), nullable=True))
    op.add_column("story", sa.Column("basis", jsonb, nullable=True))
    op.add_column("story", sa.Column("push_error", sa.Text(), nullable=True))
    op.add_column("story", sa.Column("parent_story_id", sa.Integer(), nullable=True))
    for key in STORY_RUN_KEYS:
        op.create_foreign_key(op.f(f"fk_story_{key}_run"), "story", "run", [key], ["id"], ondelete="SET NULL")
    op.create_foreign_key(
        op.f("fk_story_parent_story_id_story"),
        "story",
        "story",
        ["parent_story_id"],
        ["id"],
        ondelete="SET NULL",
    )

    for table in CHANGE_TABLES:
        op.alter_column(table, "operation", type_=sa.String(length=12), existing_type=sa.String(length=9))
        _set_check(table, "operation", OPERATIONS)
    _set_check("activity_event", "type", TYPES)


def downgrade() -> None:
    _set_check("activity_event", "type", TYPES_BEFORE)
    for table in CHANGE_TABLES:
        _set_check(table, "operation", OPERATIONS_BEFORE)
        op.alter_column(table, "operation", type_=sa.String(length=9), existing_type=sa.String(length=12))

    op.drop_constraint(op.f("fk_story_parent_story_id_story"), "story", type_="foreignkey")
    for key in STORY_RUN_KEYS:
        op.drop_constraint(op.f(f"fk_story_{key}_run"), "story", type_="foreignkey")
    for column in ("parent_story_id", "push_error", "basis", "batch_run_id", "drafted_run_id"):
        op.drop_column("story", column)

    op.drop_column("score", "facts")
    op.drop_column("score", "fingerprint")
