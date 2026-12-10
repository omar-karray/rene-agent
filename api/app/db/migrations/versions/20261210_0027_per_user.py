"""Rev 2 layer 1, LU (ADR-116): each person's own conversations, and a feedback claimed while it is analysed.

- `chat_thread.username`: the conversation's owner, the signed-in person. `local` (the person without a gate,
  as `activity_event.username`) is the default, so the local stack stays one user. Indexed with `updated_at`:
  the history lists a person's threads, newest first.
- The backfill (ADR-116 §6): a thread the activity feed can attribute gets the person of its first event
  that names one (`activity_event.thread_id` is recorded on change and story events). The rest keep `local`,
  unless the deploy names the owner's account in `BACKFILL_THREAD_OWNER`: then they are the owner's. Either
  way a reviewer never sees them (the safe side). Measure first, read-only, on the beta's data:
  `SELECT count(*) FILTER (WHERE e.thread_id IS NOT NULL), count(*) FROM chat_thread t LEFT JOIN (SELECT
  DISTINCT thread_id FROM activity_event) e ON e.thread_id = t.id`.
- `feedback_claim`: one row per feedback taken by a session (who, since when, last decision), deleted when
  released. Both times are written by code from the project's clock (rule 13), hence no server default.

Downgrade drops the claims and the owner column (the backfill is lost; up again redoes it).

Written by hand to match `app/db/models.py` (no database at hand to autogenerate; `alembic check` confirms it
on the stack). The bench branch also numbers a migration 0027: the lead renumbers whichever lands second.

Revision ID: 0027
Revises: 0026 (create operation)
Create Date: 2026-12-10
"""

import os
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LOCAL = "local"
USERNAME_CHARS = 64
OWNER_VARIABLE = "BACKFILL_THREAD_OWNER"

# The first event of each thread that names a person: change and story events carry the thread.
ATTRIBUTE = """
UPDATE chat_thread AS t SET username = e.username
FROM (
    SELECT DISTINCT ON (thread_id) thread_id, username
    FROM activity_event
    WHERE thread_id IS NOT NULL AND username NOT IN ('local', 'system')
    ORDER BY thread_id, id
) AS e
WHERE e.thread_id = t.id
"""


def owner() -> str | None:
    """The owner's account for the threads the feed cannot attribute, as the deploy names it; None: keep
    `local`. Cleaned as `activity.scope.clean_username` cleans the gate's header."""
    raw = os.environ.get(OWNER_VARIABLE, "")
    name = "".join(c for c in raw if c.isprintable()).strip()[:USERNAME_CHARS]
    return name or None


def upgrade() -> None:
    op.add_column(
        "chat_thread",
        sa.Column("username", sa.String(length=USERNAME_CHARS), server_default=LOCAL, nullable=False),
    )
    op.create_index(op.f("ix_chat_thread_username_updated_at"), "chat_thread", ["username", "updated_at"])
    op.execute(ATTRIBUTE)
    if (name := owner()) is not None:
        op.execute(
            sa.text("UPDATE chat_thread SET username = :owner WHERE username = :local").bindparams(
                owner=name, local=LOCAL
            )
        )

    op.create_table(
        "feedback_claim",
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=USERNAME_CHARS), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("active_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("active_at >= claimed_at", name=op.f("ck_feedback_claim_active_after_claim")),
        sa.ForeignKeyConstraint(
            ["feedback_id"],
            ["feedback.id"],
            name=op.f("fk_feedback_claim_feedback_id_feedback"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("feedback_id", name=op.f("pk_feedback_claim")),
    )
    op.create_index(op.f("ix_feedback_claim_username"), "feedback_claim", ["username"])


def downgrade() -> None:
    op.drop_index(op.f("ix_feedback_claim_username"), table_name="feedback_claim")
    op.drop_table("feedback_claim")
    op.drop_index(op.f("ix_chat_thread_username_updated_at"), table_name="chat_thread")
    op.drop_column("chat_thread", "username")
