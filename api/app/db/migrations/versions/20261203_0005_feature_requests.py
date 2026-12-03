"""Feature requests (T4.4, ADR-037) and the story rejection of T6.4.

- `feature_request.kind` (feature | bug): a theme of bug reports becomes a request of kind `bug`, which
  prioritize sets aside for triage (`scoring.Candidate.kind`) instead of ranking it.
- `feature_request.backlog_match` (JSONB, NULL until checked): the backlog check, shortlist with similarities,
  verdict and reason, so the PO sees why a request is `matched` or `new` (hard rule 5).
- `feature_request.first_run_id`: the analyze run that created it, as themes keep theirs.
- `feature_request.theme_id` unique: at most one request per theme, so a re-run cannot duplicate it.
- `story.status` gains `rejected` (T6.4: the PO declined the draft at the interrupt). VARCHAR(8) already fits
  it; only the CHECK changes.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STORY_STATUSES = ("draft", "approved", "pushed")


def _in(column: str, values: Sequence[str]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column(
        "feature_request",
        sa.Column("kind", sa.String(length=7), server_default="feature", nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_feature_request_kind"), "feature_request", _in("kind", ("feature", "bug"))
    )
    op.add_column(
        "feature_request",
        sa.Column("backlog_match", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column("feature_request", sa.Column("first_run_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_feature_request_first_run_id_run"), "feature_request", "run", ["first_run_id"], ["id"]
    )
    op.create_unique_constraint(op.f("uq_feature_request_theme_id"), "feature_request", ["theme_id"])

    op.drop_constraint(op.f("ck_story_status"), "story", type_="check")
    op.create_check_constraint(op.f("ck_story_status"), "story", _in("status", (*STORY_STATUSES, "rejected")))


def downgrade() -> None:
    # Fails while a story is `rejected`: the old set cannot hold it, and guessing another status would lie.
    op.drop_constraint(op.f("ck_story_status"), "story", type_="check")
    op.create_check_constraint(op.f("ck_story_status"), "story", _in("status", STORY_STATUSES))

    op.drop_constraint(op.f("uq_feature_request_theme_id"), "feature_request", type_="unique")
    op.drop_constraint(op.f("fk_feature_request_first_run_id_run"), "feature_request", type_="foreignkey")
    op.drop_column("feature_request", "first_run_id")
    op.drop_column("feature_request", "backlog_match")
    op.drop_constraint(op.f("ck_feature_request_kind"), "feature_request", type_="check")
    op.drop_column("feature_request", "kind")
