"""One feedback, one request: `evidence.feedback_id` is unique (ADR-037, amended 2026-12-04).

A feedback item backs at most one feature request: Reach counts a request's accounts, so an item backing two
would count its account twice. `domain.feature_requests.gather` already kept an item where it was gathered
first, except when a new theme took a re-clustered residual item (analyze run 34: the Teams e-mail, request
17 since run 25, became evidence of request 19 « plates-formes de gestion de code » too). The upgrade first
deletes such second rows, keeping each item with its oldest request, then makes the index unique so the rule
is the database's too.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "DELETE FROM evidence e USING evidence first "
        "WHERE e.feedback_id = first.feedback_id AND e.feature_request_id > first.feature_request_id"
    )
    op.drop_index("ix_evidence_feedback_id", table_name="evidence")
    op.create_index("ix_evidence_feedback_id", "evidence", ["feedback_id"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_evidence_feedback_id", table_name="evidence")
    op.create_index("ix_evidence_feedback_id", "evidence", ["feedback_id"])
