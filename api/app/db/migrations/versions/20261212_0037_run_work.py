"""The run work log (R7, ADR-126): what each step of a run did to each object, in one new table.

- `run_work`: one row per object as a graph step begins on it (`phase` `start`) and as it finishes it (`end`,
  `fail`). `id` (bigint) is the live stream's sequence; `at` the database's clock; `run_id` cascades with its
  run (the run's own record); `graph` and `step` name what worked (String(32), String(64)); `kind` closed
  (`feedback` | `need` | `request` | `theme` | `story` | `bug`); `object_id` the object's id, null only for a
  request or theme not saved yet, whose run-local key is `draft` (String(32)); `outcome` JSONB written by code
  (codes, numbers, ids, René's own titles; never customer text); `call_seq` the `llm_call.seq` that served it.
  Indexed by `(run_id, id)` (a run told whole) and `(kind, object_id, id)` (one object's latest work).

No data step: the log starts empty, runs before it recorded nothing. Written by hand to match
`app/db/models.py::RunWork` (no database at hand to autogenerate; `alembic check` confirms it on the stack).
Downgrade drops the table.

Revision ID: 0037
Revises: 0036 (the PO's « ouvert » mark on a feedback)
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0037"
down_revision: str | None = "0036"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KINDS = ("feedback", "need", "request", "theme", "story", "bug")  # `WorkKind`
PHASES = ("start", "end", "fail")  # `WorkPhase`


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    """A closed vocabulary as `app/db/models.py::choice` writes it: VARCHAR + CHECK `ck_<table>_<name>`."""
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    op.create_table(
        "run_work",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("graph", sa.String(length=32), nullable=False),
        sa.Column("step", sa.String(length=64), nullable=False),
        sa.Column("kind", _choice(KINDS, "kind"), nullable=False),
        sa.Column("object_id", sa.Integer(), nullable=True),
        sa.Column("draft", sa.String(length=32), nullable=True),
        sa.Column("phase", _choice(PHASES, "phase"), nullable=False),
        sa.Column("outcome", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("call_seq", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["run_id"], ["run.id"], name=op.f("fk_run_work_run_id_run"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_run_work")),
    )
    op.create_index(op.f("ix_run_work_run_id_id"), "run_work", ["run_id", "id"])
    op.create_index(op.f("ix_run_work_kind_object_id_id"), "run_work", ["kind", "object_id", "id"])


def downgrade() -> None:
    op.drop_table("run_work")
