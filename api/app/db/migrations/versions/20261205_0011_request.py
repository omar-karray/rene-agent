"""Requests in the standard PM vocabulary, and up to two per theme (TU.8, ADR-051).

- The table `feature_request` becomes `request` (« Demande », a customer request as Linear calls it), its id
  sequence follows, and every `feature_request_id` column becomes `request_id` (`evidence`, `score`,
  `story`). Every constraint and index named after the old table is renamed to the name the models' naming
  convention gives it now, so `alembic check` (`make db-check`) finds nothing to change. Rows are untouched:
  ids, evidence, scores, stories and the Plane links keep their values.
- A theme may hold one request per kind: `uq_feature_request_theme_id (theme_id)` becomes
  `uq_request_theme_id_kind (theme_id, kind)`. A theme's bug reports make a bug request of their own beside
  its feature request (`domain/requests.py`); each feedback still backs one request at most
  (`ix_evidence_feedback_id`, unique since 0008).

Downgrade: the reverse, and it fails while a theme holds two requests (the old unique constraint cannot hold
them, and guessing which one to drop would lose evidence): reset the analysis first (`make reanalyze`).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD, NEW = "feature_request", "request"
COLUMN_OLD, COLUMN_NEW = "feature_request_id", "request_id"
# The constraints of the table itself (0001, 0005), named after it.
OWN = ("pk_{t}", "ck_{t}_kind", "ck_{t}_status", "fk_{t}_theme_id_theme", "fk_{t}_first_run_id_run")
# The tables that point at it: their foreign key, and the index of the column where there is one.
POINTING = {"evidence": False, "score": True, "story": True}


def _rename(table_old: str, table_new: str, column_old: str, column_new: str) -> None:
    op.rename_table(table_old, table_new)
    op.execute(f"ALTER SEQUENCE {table_old}_id_seq RENAME TO {table_new}_id_seq")
    for name in OWN:
        before, after = name.format(t=table_old), name.format(t=table_new)
        op.execute(f"ALTER TABLE {table_new} RENAME CONSTRAINT {before} TO {after}")
    for table, indexed in POINTING.items():
        op.alter_column(table, column_old, new_column_name=column_new)
        op.execute(
            f"ALTER TABLE {table} RENAME CONSTRAINT fk_{table}_{column_old}_{table_old} "
            f"TO fk_{table}_{column_new}_{table_new}"
        )
        if indexed:
            op.execute(f"ALTER INDEX ix_{table}_{column_old} RENAME TO ix_{table}_{column_new}")


def upgrade() -> None:
    _rename(OLD, NEW, COLUMN_OLD, COLUMN_NEW)
    op.drop_constraint("uq_feature_request_theme_id", NEW, type_="unique")
    op.create_unique_constraint("uq_request_theme_id_kind", NEW, ["theme_id", "kind"])


def downgrade() -> None:
    op.drop_constraint("uq_request_theme_id_kind", NEW, type_="unique")
    op.create_unique_constraint("uq_feature_request_theme_id", NEW, ["theme_id"])
    _rename(NEW, OLD, COLUMN_NEW, COLUMN_OLD)
