"""The provider platform (ADR-121, `docs/PROVIDERS_PLAN.md` §5): providers, their encrypted keys, and the
model catalog.

- `provider`: a protocol (`openai_compatible` | `mistral`), a base URL, a privacy class (`self_hosted` |
  `third_party`, rule 12: masking follows it), a concurrency, a source (`env` | `console`), enabled, the
  `.env` name of its key (`key_env`, never a value), who added it. The environment's providers are imported
  by the API on first need (`kit/llm/environment.py`), not here: a migration does not read `.env`.
- `provider_secret`: one row per provider whose key was set in the console, AES-GCM ciphertext and nonce, the
  master key's version (`make secrets-rotate` re-seals every row), who set it and when.
- `model`: the catalog, `provider/served_id`: label, context, max output, capabilities, default parameters,
  quirks, price per million tokens in and out, currency, scope (`product` | `lab`), enabled, and the probe's
  last verification.
- `model_assignment.provider` and `eval_run.provider` lose their CHECK (`AssignedProvider`) and hold any
  catalog id as VARCHAR(16), like `run.provider`; `local` and `mistral` stay valid ids. The model stays the
  served id beside its provider: the pair is the catalog id, and no row is rewritten.
- `activity_event.type` (VARCHAR + CHECK, as 0029): `provider.added`, `provider.key_set`, `model.verified`,
  `model.assigned`.

TODO(bench merge): `bench_answer.provider` keeps its `AssignedProvider` CHECK, and the bench lane's
`bench_session` gains its model column in its own migration. When the lead renumbers that migration after
this one, it also lifts `ck_bench_answer_provider` (or `bench_session`'s) the way this one lifts
`ck_model_assignment_provider`, so a bench session may run on any catalog model.

Downgrade drops the three tables and puts the CHECKs back: it refuses while an assignment, an eval run or an
event holds a value the old vocabularies did not know.

Revision ID: 0030
Revises: 0029 (stories and bugs)
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0030"
down_revision: str | None = "0029"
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
)
TYPES = (*TYPES_BEFORE, "provider.added", "provider.key_set", "model.verified", "model.assigned")
ENV_PROVIDERS = ("local", "mistral")  # `AssignedProvider`, the CHECK the two columns held
PROTOCOLS = ("openai_compatible", "mistral")
PRIVACY = ("self_hosted", "third_party")
SOURCES = ("env", "console")
SCOPES = ("product", "lab")
OPEN_PROVIDER = (("model_assignment", False), ("eval_run", True))  # (table, nullable)
OLD, NEW = sa.String(length=7), sa.String(length=16)  # `AssignedProvider`'s width, then a catalog id's


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(map(len, values))
    )


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def upgrade() -> None:
    jsonb = postgresql.JSONB(astext_type=sa.Text())
    now = sa.func.now()
    op.create_table(
        "provider",
        sa.Column("id", sa.String(length=16), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=False),
        sa.Column("protocol", _choice(PROTOCOLS, "protocol"), nullable=False),
        sa.Column("base_url", sa.String(length=300), nullable=False),
        sa.Column("privacy", _choice(PRIVACY, "privacy"), server_default="third_party", nullable=False),
        sa.Column("concurrency", sa.SmallInteger(), server_default="1", nullable=False),
        sa.Column("source", _choice(SOURCES, "source"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("key_env", sa.String(length=64), nullable=True),
        sa.Column("created_by", sa.String(length=64), server_default="local", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider")),
    )
    op.create_table(
        "provider_secret",
        sa.Column("provider_id", sa.String(length=16), nullable=False),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column("key_version", sa.SmallInteger(), nullable=False),
        sa.Column("set_by", sa.String(length=64), nullable=False),
        sa.Column("set_at", sa.DateTime(timezone=True), server_default=now, nullable=False),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["provider.id"],
            name=op.f("fk_provider_secret_provider_id_provider"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("provider_id", name=op.f("pk_provider_secret")),
    )
    op.create_table(
        "model",
        sa.Column("id", sa.String(length=200), nullable=False),
        sa.Column("provider_id", sa.String(length=16), nullable=False),
        sa.Column("served_id", sa.String(length=180), nullable=False),
        sa.Column("label", sa.String(length=120), server_default="", nullable=False),
        sa.Column("context", sa.Integer(), nullable=True),
        sa.Column("max_output", sa.Integer(), nullable=True),
        sa.Column("capabilities", jsonb, server_default="[]", nullable=False),
        sa.Column("params", jsonb, server_default="{}", nullable=False),
        sa.Column("quirks", jsonb, server_default="[]", nullable=False),
        sa.Column("price_in", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("price_out", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default="USD", nullable=False),
        sa.Column("scope", _choice(SCOPES, "scope"), server_default="product", nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verification", jsonb, nullable=True),
        sa.ForeignKeyConstraint(
            ["provider_id"], ["provider.id"], name=op.f("fk_model_provider_id_provider"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model")),
        sa.UniqueConstraint("provider_id", "served_id", name=op.f("uq_model_provider_id_served_id")),
    )

    for table, nullable in OPEN_PROVIDER:
        op.drop_constraint(op.f(f"ck_{table}_provider"), table, type_="check")
        op.alter_column(
            table,
            "provider",
            existing_type=sa.String(length=7),
            type_=sa.String(length=16),
            nullable=nullable,
        )

    _set_check("activity_event", "type", TYPES)


def downgrade() -> None:
    _set_check("activity_event", "type", TYPES_BEFORE)

    for table, nullable in OPEN_PROVIDER:
        op.alter_column(
            table,
            "provider",
            existing_type=sa.String(length=16),
            type_=sa.String(length=7),
            nullable=nullable,
        )
        op.create_check_constraint(op.f(f"ck_{table}_provider"), table, in_list("provider", ENV_PROVIDERS))

    op.drop_table("model")
    op.drop_table("provider_secret")
    op.drop_table("provider")
