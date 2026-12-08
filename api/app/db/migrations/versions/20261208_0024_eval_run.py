"""TC.32 (ADR-095): one record for the step evals, `eval_run`.

One row per run of a step eval (analysis reading, grounding, themes and sweep, backlog matching,
prioritization, stories), whoever started it: `make eval*` (the runner writes it), the console's Utilities
page (the API opens it, then launches the same runner), or `make eval-import` (a JSON run kept before this
table). It holds the kind, the provider and model, the prompt versions, the parameters, the status, the
summary, the per-case results and the usage the runner computed; `export` names the kept JSON file (unique:
an import loads a file once).

Written by hand to match `app/db/models.py::EvalRun` (no database at hand to autogenerate; `alembic check`
confirms it on the stack). The developer's records: « Reset analysis » never touches them, `make demo-bake`
keeps them (FORMAT 10). Additive. Downgrade drops the table.

Revision ID: 0024
Revises: 0023 (PO-kept rows)
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROVIDERS = ("local", "mistral")
SOURCES = ("make", "console", "import")
STATUSES = ("running", "done", "failed", "stopped", "interrupted")


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    op.create_table(
        "eval_run",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("provider", _choice(PROVIDERS, "provider"), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("prompts", jsonb, server_default="[]", nullable=False),
        sa.Column("params", jsonb, server_default="{}", nullable=False),
        sa.Column("source", _choice(SOURCES, "source"), nullable=False),
        sa.Column("status", _choice(STATUSES, "status"), server_default="running", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revision", sa.String(length=40), nullable=True),
        sa.Column("summary", jsonb, server_default="{}", nullable=False),
        sa.Column("results", jsonb, server_default="[]", nullable=False),
        sa.Column("usage", jsonb, server_default="{}", nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("export", sa.String(length=200), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eval_run")),
        sa.UniqueConstraint("export", name=op.f("uq_eval_run_export")),
    )
    op.create_index(op.f("ix_eval_run_kind_started_at"), "eval_run", ["kind", "started_at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_eval_run_kind_started_at"), table_name="eval_run")
    op.drop_table("eval_run")
