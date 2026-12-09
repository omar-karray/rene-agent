"""The assistant's conversations, listed (owner, 2026-12-04): `chat_thread`.

One row per conversation (`chat-<uuid>`, the LangGraph thread id): title, origin (`product` | `console`, NULL
for a conversation older than this table), created and updated times, number of exchanges, and the text of
its questions and answers for the search (`text` as written, `search` folded with the title). Written by code
from the checkpoint at each turn (`app/assistant/threads.py`), never by a model.

The rows of the conversations that already exist are filled by `make migrate` after this schema step
(`app/db/migrate.py`, `backfill_chat_threads`): their text lives in LangGraph's checkpoints, serialised by
LangGraph, which plain SQL here cannot read. That step only inserts missing rows, so it is idempotent.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_thread",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=80), nullable=True),
        sa.Column(
            "origin",
            sa.Enum("product", "console", name="origin", native_enum=False, create_constraint=True),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("turns", sa.Integer(), server_default="0", nullable=False),
        sa.Column("text", sa.Text(), server_default="", nullable=False),
        sa.Column("search", sa.Text(), server_default="", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_thread")),
    )
    op.create_index(op.f("ix_chat_thread_updated_at"), "chat_thread", ["updated_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_chat_thread_updated_at"), table_name="chat_thread")
    op.drop_table("chat_thread")
