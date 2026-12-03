"""Initial schema: ARCHITECTURE §5 (T1.3).

The `vector` extension is also created by infra/postgres/init.sql on a fresh volume; repeating it here keeps
the migration self-sufficient on any Postgres with pgvector installed.

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "account",
        sa.Column("id", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "segment",
            sa.Enum("smb", "mid", "enterprise", name="segment", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column("plan", sa.String(length=32), nullable=False),
        sa.Column("mrr", sa.Integer(), nullable=False),
        sa.Column("seats", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account")),
    )
    op.create_table(
        "run",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("graph", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stats", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_run")),
    )
    op.create_table(
        "feedback",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "channel",
            sa.Enum(
                "email",
                "intake",
                "comment",
                "inapp",
                name="channel",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("source_ref", sa.String(length=255), nullable=False),
        sa.Column("account_id", sa.String(length=16), nullable=True),
        sa.Column("author", sa.String(length=255), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column(
            "kind",
            sa.Enum(
                "bug",
                "feature_request",
                "ux",
                "question",
                "praise",
                "churn_risk",
                name="kind",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=True,
        ),
        sa.Column("sentiment", sa.Double(), nullable=True),
        sa.Column("urgency", sa.SmallInteger(), nullable=True),
        sa.Column("key_quote", sa.Text(), nullable=True),
        sa.Column("language", sa.String(length=8), nullable=True),
        sa.Column("embedding", Vector(dim=768), nullable=True),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("sentiment BETWEEN -1 AND 1", name=op.f("ck_feedback_sentiment_range")),
        sa.CheckConstraint("urgency BETWEEN 1 AND 3", name=op.f("ck_feedback_urgency_range")),
        sa.ForeignKeyConstraint(["account_id"], ["account.id"], name=op.f("fk_feedback_account_id_account")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback")),
        sa.UniqueConstraint("channel", "source_ref", name=op.f("uq_feedback_channel_source_ref")),
    )
    op.create_index(
        "ix_feedback_embedding_hnsw",
        "feedback",
        ["embedding"],
        unique=False,
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_table(
        "theme",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("user_problem", sa.Text(), nullable=False),
        sa.Column("centroid", Vector(dim=768), nullable=False),
        sa.Column("first_run_id", sa.Integer(), nullable=False),
        sa.Column("last_run_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["first_run_id"], ["run.id"], name=op.f("fk_theme_first_run_id_run")),
        sa.ForeignKeyConstraint(["last_run_id"], ["run.id"], name=op.f("fk_theme_last_run_id_run")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_theme")),
    )
    op.create_table(
        "feature_request",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("theme_id", sa.Integer(), nullable=True),
        sa.Column("plane_issue_id", sa.String(length=64), nullable=True),
        sa.Column(
            "status",
            sa.Enum("new", "matched", "in_backlog", name="status", native_enum=False, create_constraint=True),
            server_default="new",
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["theme_id"], ["theme.id"], name=op.f("fk_feature_request_theme_id_theme")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feature_request")),
    )
    op.create_table(
        "feedback_theme",
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column("theme_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["feedback_id"],
            ["feedback.id"],
            name=op.f("fk_feedback_theme_feedback_id_feedback"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["theme_id"], ["theme.id"], name=op.f("fk_feedback_theme_theme_id_theme"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("feedback_id", "theme_id", name=op.f("pk_feedback_theme")),
    )
    op.create_index(op.f("ix_feedback_theme_theme_id"), "feedback_theme", ["theme_id"], unique=False)
    op.create_table(
        "evidence",
        sa.Column("feature_request_id", sa.Integer(), nullable=False),
        sa.Column("feedback_id", sa.Integer(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["feature_request_id"],
            ["feature_request.id"],
            name=op.f("fk_evidence_feature_request_id_feature_request"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["feedback_id"], ["feedback.id"], name=op.f("fk_evidence_feedback_id_feedback")
        ),
        sa.PrimaryKeyConstraint("feature_request_id", "feedback_id", name=op.f("pk_evidence")),
    )
    op.create_index(op.f("ix_evidence_feedback_id"), "evidence", ["feedback_id"], unique=False)
    op.create_table(
        "score",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feature_request_id", sa.Integer(), nullable=False),
        sa.Column(
            "framework",
            sa.Enum(
                "rice", "moscow", "value_effort", name="framework", native_enum=False, create_constraint=True
            ),
            nullable=False,
        ),
        sa.Column("reach", sa.Double(), nullable=True),
        sa.Column("impact", sa.Double(), nullable=True),
        sa.Column("confidence", sa.Double(), nullable=True),
        sa.Column("effort", sa.Double(), nullable=True),
        sa.Column("value", sa.Double(), nullable=True),
        sa.Column(
            "moscow",
            sa.Enum(
                "must", "should", "could", "wont", name="moscow", native_enum=False, create_constraint=True
            ),
            nullable=True,
        ),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column(
            "source",
            sa.Enum("agent", "po", name="source", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column("provider", sa.String(length=16), nullable=True),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["feature_request_id"],
            ["feature_request.id"],
            name=op.f("fk_score_feature_request_id_feature_request"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_score")),
    )
    op.create_index(op.f("ix_score_feature_request_id"), "score", ["feature_request_id"], unique=False)
    op.create_table(
        "story",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("feature_request_id", sa.Integer(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.Column("invest", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "status",
            sa.Enum("draft", "approved", "pushed", name="status", native_enum=False, create_constraint=True),
            server_default="draft",
            nullable=False,
        ),
        sa.Column("plane_issue_id", sa.String(length=64), nullable=True),
        sa.Column("thread_id", sa.String(length=64), nullable=True),
        sa.ForeignKeyConstraint(
            ["feature_request_id"],
            ["feature_request.id"],
            name=op.f("fk_story_feature_request_id_feature_request"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_story")),
        sa.UniqueConstraint("thread_id", name=op.f("uq_story_thread_id")),
    )
    op.create_index(op.f("ix_story_feature_request_id"), "story", ["feature_request_id"], unique=False)


def downgrade() -> None:  # the extension stays: other databases or tools may use it
    op.drop_index(op.f("ix_story_feature_request_id"), table_name="story")
    op.drop_table("story")
    op.drop_index(op.f("ix_score_feature_request_id"), table_name="score")
    op.drop_table("score")
    op.drop_index(op.f("ix_evidence_feedback_id"), table_name="evidence")
    op.drop_table("evidence")
    op.drop_index(op.f("ix_feedback_theme_theme_id"), table_name="feedback_theme")
    op.drop_table("feedback_theme")
    op.drop_table("feature_request")
    op.drop_table("theme")
    op.drop_index(
        "ix_feedback_embedding_hnsw",
        table_name="feedback",
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.drop_table("feedback")
    op.drop_table("run")
    op.drop_table("account")
