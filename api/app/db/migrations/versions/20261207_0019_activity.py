"""What happened, and who did it (René v2 P4, ADR-064): `activity_event`.

One row per fact, written in the fact's own transaction: feedback ingested, a run started / finished /
failed / interrupted, a new ranking, a change applied or undone, a story approved or pushed, the backlog
changed, a setting changed, a generated batch loaded, the analysis reset. `id` is the sequence a
conversation remembers, so René's digest (« depuis ton dernier message… ») is one indexed query written by
code. `username` names the person (production: the gate's `Remote-User`; `local` without a gate), so the
same feed is the trace of who did what.

Kept by « Reset analysis » (the trace, not derived data); in `make demo-bake` (FORMAT 9). Additive.
Downgrade: drop the table.

Revision ID: 0019
Revises: 0018 (model per graph, question workbench)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TYPES = (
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
ACTORS = ("po", "rene", "pipeline", "system")


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "activity_event",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("type", _choice(TYPES, "type"), nullable=False),
        sa.Column("actor", _choice(ACTORS, "actor"), nullable=False),
        sa.Column("username", sa.String(length=64), server_default="local", nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=True),
        sa.Column("thread_id", sa.String(length=64), nullable=True),
        sa.Column("refs", jsonb, server_default="[]", nullable=False),
        sa.Column("data", jsonb, server_default="{}", nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"], ["run.id"], name=op.f("fk_activity_event_run_id_run"), ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_event")),
    )
    op.create_index(op.f("ix_activity_event_at"), "activity_event", ["at"])
    op.create_index(op.f("ix_activity_event_username_at"), "activity_event", ["username", "at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_activity_event_username_at"), table_name="activity_event")
    op.drop_index(op.f("ix_activity_event_at"), table_name="activity_event")
    op.drop_table("activity_event")
