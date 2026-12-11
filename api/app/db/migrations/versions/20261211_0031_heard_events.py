"""Rev 2 layer 2, L7 (ADR-115, ADR-117 (5)): what René hears, two closed vocabularies widened.

- `activity_event.type` (VARCHAR + CHECK, as 0030): `story.restored`, a deleted story put back (« Annuler » on
  its delete); it fits the column's 17 characters.
- `change_proposal.status` (VARCHAR + CHECK): `done`, a card whose change the PO made on a page meanwhile: it
  closes « déjà fait par vous », never « périmée », and can no longer be applied; it fits the column's 7.

Downgrade puts both checks back: it refuses while an event or a proposal holds one of the new values.

Revision ID: 0031
Revises: 0030 (the provider catalog)
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0031"
down_revision: str | None = "0030"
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
    "story.approved",
    "story.pushed",
    "backlog.changed",
    "settings.changed",
    "batch.loaded",
    "analysis.reset",
    "story.drafted",
    "story.rejected",
    "proposal.decided",
    "story.edited",
    "story.deleted",
    "story.push_failed",
    # the provider platform (0030, ADR-121)
    "provider.added",
    "provider.key_set",
    "model.verified",
    "model.assigned",
)
TYPES = (*TYPES_BEFORE, "story.restored")
STATUSES_BEFORE = ("waiting", "applied", "rejected", "stale")
STATUSES = (*STATUSES_BEFORE, "done")


def in_list(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _set_check(table: str, column: str, values: tuple[str, ...]) -> None:
    name = op.f(f"ck_{table}_{column}")
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, in_list(column, values))


def upgrade() -> None:
    _set_check("activity_event", "type", TYPES)
    _set_check("change_proposal", "status", STATUSES)


def downgrade() -> None:
    _set_check("change_proposal", "status", STATUSES_BEFORE)
    _set_check("activity_event", "type", TYPES_BEFORE)
