"""René signs people in himself (ADR-122): accounts, sessions and sign-in attempts, in three new tables.

- `auth_account`: a person who may sign in. `username` is unique and matches `^[A-Za-z0-9._@-]{1,64}$` (it
  travels in the `Remote-User` header: no comma, no space); `email` unique when given; `group_name` closed
  (`admins` | `reviewers`); `password_hash` an argon2id PHC string; `disabled`.
- `auth_session`: one signed-in browser, keyed by the SHA-256 of its cookie's token (the token itself is never
  stored); its account (cascade), `remember`, `created_at`, `last_seen_at`, `expires_at` (indexed: the sweep).
- `auth_attempt`: one sign-in attempt (`at`, `username`, `address`, `outcome` closed: `ok` | `invalid` |
  `locked` | `throttled`), indexed per username and per address for the regulation, and by time.

No data step: accounts come from `python -m app.auth.accounts` (`import` reads Authelia's users file), and
locally from `.env` (`make migrate`). Written by hand to match `app/db/models.py::AuthAccount`, `AuthSession`
and `AuthAttempt` (`alembic check` confirms it on the stack). Downgrade drops the three tables.

Revision ID: 0035
Revises: 0034 (a bench session is one model)
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0035"
down_revision: str | None = "0034"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

GROUPS = ("admins", "reviewers")  # `AuthGroup`
OUTCOMES = ("ok", "invalid", "locked", "throttled")  # `AttemptOutcome`
NOW = sa.text("now()")


def _choice(values: tuple[str, ...], name: str) -> sa.Enum:
    """A closed vocabulary as `app/db/models.py::choice` writes it: VARCHAR + CHECK `ck_<table>_<name>`."""
    return sa.Enum(
        *values, name=name, native_enum=False, create_constraint=True, length=max(len(v) for v in values)
    )


def upgrade() -> None:
    op.create_table(
        "auth_account",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=True),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("group_name", _choice(GROUPS, "group_name"), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("disabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=NOW, nullable=False),
        sa.CheckConstraint(r"username ~ '^[A-Za-z0-9._@-]{1,64}$'", name=op.f("ck_auth_account_username")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_account")),
        sa.UniqueConstraint("username", name=op.f("uq_auth_account_username")),
        sa.UniqueConstraint("email", name=op.f("uq_auth_account_email")),
    )
    op.create_table(
        "auth_session",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("remember", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["auth_account.id"],
            name=op.f("fk_auth_session_account_id_auth_account"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_auth_session")),
    )
    op.create_index(op.f("ix_auth_session_account_id"), "auth_session", ["account_id"])
    op.create_index(op.f("ix_auth_session_expires_at"), "auth_session", ["expires_at"])
    op.create_table(
        "auth_attempt",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("address", sa.String(length=64), nullable=False),
        sa.Column("outcome", _choice(OUTCOMES, "outcome"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_attempt")),
    )
    op.create_index(op.f("ix_auth_attempt_username_at"), "auth_attempt", ["username", "at"])
    op.create_index(op.f("ix_auth_attempt_address_at"), "auth_attempt", ["address", "at"])
    op.create_index(op.f("ix_auth_attempt_at"), "auth_attempt", ["at"])


def downgrade() -> None:
    op.drop_table("auth_attempt")
    op.drop_table("auth_session")
    op.drop_table("auth_account")
