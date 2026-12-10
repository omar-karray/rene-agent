"""Rev 2 layer 1, L5, LB and L7 (ADR-114, ADR-115, ADR-117, ADR-119): stories deleted softly, bugs as full
objects, and what René hears.

- `story.deleted_at`: a draft or a rejected story deleted softly, never one approved or sent
  (`deleted_unsent`); « Annuler » clears it.
- `story.request_id` becomes `ON DELETE SET NULL`, nullable: a deleted story no longer holds its request, so
  the request may be merged or deleted after it, and the story keeps its row with no request. Only a deleted
  story may hold no request (`live_has_request`): every live story stays traced to its request (rule 5). The
  undo of the request's delete links the story back (`domain.changes.LinkStories`). Chosen over keeping a
  deleted request as a tombstone, which every reader of requests would have to skip (ADR-114, decided here).
- `story.kind`: `story`, or `bug` for a bug sheet on the story graph's pattern (ADR-119); every row so far is
  a story. No per-request rule to lift: the store never had one (several drafts per request, ADR-114).
- `request.bug_status`, `request.po_severity`, `request.po_severity_note`: the PO's decisions on a bug; a
  CHECK holds them to bug requests (`bug_facts`) and a note to its severity (`severity_note`).
- `activity_event.type` (VARCHAR + CHECK, as 0022): `proposal.decided`, `story.edited`, `story.deleted`,
  `story.push_failed`; each fits the column's 17 characters.

Downgrade reverses each step: it refuses while a story has lost its request (NOT NULL), or an event holds one
of the new kinds, and loses the soft deletes, the kinds and the bugs' facts.

Revision ID: 0029
Revises: 0028 (analysis facts)
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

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
    "story.drafted",
    "story.rejected",
)
TYPES = (*TYPES_BEFORE, "proposal.decided", "story.edited", "story.deleted", "story.push_failed")
STORY_KINDS = ("story", "bug")
BUG_STATUSES = ("to_triage", "to_fix", "wont_fix")
SEVERITIES = ("S1", "S2", "S3")
STORY_FK = "fk_story_request_id_request"
STORY_CHECKS = (
    ("live_has_request", "request_id IS NOT NULL OR deleted_at IS NOT NULL"),
    ("deleted_unsent", "deleted_at IS NULL OR status IN ('draft', 'rejected')"),
)
REQUEST_CHECKS = (
    ("bug_facts", "kind = 'bug' OR (bug_status IS NULL AND po_severity IS NULL)"),
    ("severity_note", "po_severity_note IS NULL OR po_severity IS NOT NULL"),
)


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def _story_fk(ondelete: str | None) -> None:
    op.drop_constraint(op.f(STORY_FK), "story", type_="foreignkey")
    op.create_foreign_key(op.f(STORY_FK), "story", "request", ["request_id"], ["id"], ondelete=ondelete)


def upgrade() -> None:
    op.add_column("story", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("story", sa.Column("kind", sa.String(length=5), server_default="story", nullable=False))
    op.create_check_constraint(op.f("ck_story_kind"), "story", in_list("kind", STORY_KINDS))
    op.alter_column("story", "request_id", existing_type=sa.Integer(), nullable=True)
    _story_fk("SET NULL")
    for name, condition in STORY_CHECKS:
        op.create_check_constraint(op.f(f"ck_story_{name}"), "story", condition)

    op.add_column("request", sa.Column("bug_status", sa.String(length=9), nullable=True))
    op.add_column("request", sa.Column("po_severity", sa.String(length=2), nullable=True))
    op.add_column("request", sa.Column("po_severity_note", sa.Text(), nullable=True))
    op.create_check_constraint(op.f("ck_request_bug_status"), "request", in_list("bug_status", BUG_STATUSES))
    op.create_check_constraint(op.f("ck_request_po_severity"), "request", in_list("po_severity", SEVERITIES))
    for name, condition in REQUEST_CHECKS:
        op.create_check_constraint(op.f(f"ck_request_{name}"), "request", condition)

    _set_check("activity_event", "type", TYPES)


def downgrade() -> None:
    _set_check("activity_event", "type", TYPES_BEFORE)

    for name, _ in reversed(REQUEST_CHECKS):
        op.drop_constraint(op.f(f"ck_request_{name}"), "request", type_="check")
    op.drop_constraint(op.f("ck_request_po_severity"), "request", type_="check")
    op.drop_constraint(op.f("ck_request_bug_status"), "request", type_="check")
    for column in ("po_severity_note", "po_severity", "bug_status"):
        op.drop_column("request", column)

    for name, _ in reversed(STORY_CHECKS):
        op.drop_constraint(op.f(f"ck_story_{name}"), "story", type_="check")
    _story_fk(None)
    op.alter_column("story", "request_id", existing_type=sa.Integer(), nullable=False)
    op.drop_constraint(op.f("ck_story_kind"), "story", type_="check")
    op.drop_column("story", "kind")
    op.drop_column("story", "deleted_at")
