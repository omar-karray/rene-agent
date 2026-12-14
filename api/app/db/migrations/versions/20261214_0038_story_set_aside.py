"""Stories lose « Rejeter » for « Laisser de côté » (ADR-127, the owner's picks of 2026-12-14, board 7 A).

- `story.status`: `rejected` becomes `set_aside`. A story set aside is kept and stays editable; « Reprendre »
  takes it back to the PO's review. Every `rejected` row is moved (a bug's sheet too: the table is shared,
  `kind = bug`, ADR-119). The column grows from 8 to 9 characters (`set_aside`), and `ck_story_status` holds
  the new set.
- `ck_story_deleted_unsent`: a draft or a set-aside story may still be soft-deleted, never one approved or
  sent (the rule of 0029, on the new name).
- `activity_event.type` takes `story.set_aside` and `story.taken_back`. `story.rejected` stays in the CHECK:
  the feed keeps its old rows as they were written, and the screens still read them.

A story's LangGraph thread is not a table of ours: a thread rejected before this revision ended at its
`reject` node. The runner reopens such a thread at the review the first time the PO edits it or takes it
back (`stories/graphs/runner.reopen`), so no data step touches the checkpoints.

Downgrade moves every `set_aside` row back to `rejected` (its old meaning: decided, nothing sent), puts the
8-character column and the old checks back, and turns `story.set_aside` events into `story.rejected`. It
refuses while a `story.taken_back` event is kept: the old vocabulary has no word for it (as 0032 refuses).

Revision ID: 0038
Revises: 0037 (the run work log)
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0038"
down_revision: str | None = "0037"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUSES_BEFORE = ("draft", "approved", "pushed", "rejected")
STATUSES = ("draft", "approved", "pushed", "set_aside")  # `StoryStatus`
UNSENT_BEFORE = "deleted_at IS NULL OR status IN ('draft', 'rejected')"
UNSENT = "deleted_at IS NULL OR status IN ('draft', 'set_aside')"

TYPES_BEFORE = (
    "feedback.ingested",
    "run.started",
    "run.finished",
    "run.failed",
    "run.interrupted",
    "ranking.updated",
    "change.applied",
    "change.undone",
    "story.drafted",
    "story.rejected",
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
    "proposal.decided",
    "story.edited",
    "story.deleted",
    "story.push_failed",
    "provider.added",
    "provider.key_set",
    "model.verified",
    "model.assigned",
    "story.restored",
    "provider.deleted",
    "model.deleted",
)
TYPES = (*TYPES_BEFORE, "story.set_aside", "story.taken_back")


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, name: str, condition: str) -> None:
    constraint = op.f(f"ck_{table}_{name}")
    op.drop_constraint(constraint, table, type_="check")
    op.create_check_constraint(constraint, table, condition)


def _story_status(before: str, after: str, *, length: int) -> None:
    """Both checks dropped, the rows moved, the column sized, the checks put back on the new set. The column
    grows before the rows take the longer word and shrinks only after they gave it back (Postgres refuses a
    value longer than the column: `set_aside` is 9 characters, the column 8)."""
    op.drop_constraint(op.f("ck_story_status"), "story", type_="check")
    op.drop_constraint(op.f("ck_story_deleted_unsent"), "story", type_="check")

    def move() -> None:
        op.execute(sa.text(f"UPDATE story SET status = '{after}' WHERE status = '{before}'"))

    def size() -> None:
        op.alter_column("story", "status", type_=sa.String(length=length), existing_nullable=False)

    for step in (size, move) if len(after) > len(before) else (move, size):
        step()


def upgrade() -> None:
    _story_status("rejected", "set_aside", length=9)
    op.create_check_constraint(op.f("ck_story_status"), "story", in_list("status", STATUSES))
    op.create_check_constraint(op.f("ck_story_deleted_unsent"), "story", UNSENT)
    _set_check("activity_event", "type", in_list("type", TYPES))


def downgrade() -> None:
    op.execute(sa.text("UPDATE activity_event SET type = 'story.rejected' WHERE type = 'story.set_aside'"))
    _set_check("activity_event", "type", in_list("type", TYPES_BEFORE))  # refuses a kept `story.taken_back`
    _story_status("set_aside", "rejected", length=8)
    op.create_check_constraint(op.f("ck_story_status"), "story", in_list("status", STATUSES_BEFORE))
    op.create_check_constraint(op.f("ck_story_deleted_unsent"), "story", UNSENT_BEFORE)
