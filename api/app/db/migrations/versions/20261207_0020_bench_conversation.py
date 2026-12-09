"""The workbench asks in a conversation too (TC.17): `bench_answer.mode` and `bench_answer.turn`.

`mode`: `alone` (a fresh thread per question, chat and attempt, as before) or `conversation` (one thread per
chat, the questions asked in order in it, with the history and the focus as in the app). `turn`: the answer's
place in its thread (1 when asked alone). The conversation is the thread: its answers share `thread_id`.

Additive: existing rows read `alone`, turn 1. Downgrade: drop the two columns.

Revision ID: 0020
Revises: 0019 (activity)
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MODES = ("alone", "conversation")


def upgrade() -> None:
    op.add_column(
        "bench_answer",
        sa.Column(
            "mode",
            sa.Enum(*MODES, name="mode", native_enum=False, create_constraint=True, length=12),
            server_default="alone",
            nullable=False,
        ),
    )
    op.add_column("bench_answer", sa.Column("turn", sa.SmallInteger(), server_default="1", nullable=False))


def downgrade() -> None:
    op.drop_column("bench_answer", "turn")
    op.drop_column("bench_answer", "mode")
