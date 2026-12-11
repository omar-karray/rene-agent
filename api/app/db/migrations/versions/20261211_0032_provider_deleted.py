"""A provider or a model deleted from the console (ADR-121, the providers seal pass): `activity_event.type`
takes `provider.deleted` and `model.deleted`.

The console deletes a provider it added (never an environment one) with its models and its sealed key, in one
transaction, once no graph is assigned one of its models; the feed records who did it, the provider's id and
how many models went with it (never a key's value). A model leaves the catalog once no graph is assigned it
and `.env` does not list it; the feed records who, the model's id and its provider.

Downgrade puts the CHECK back without the kinds: it refuses while an event of either kind is kept.

Revision ID: 0032
Revises: 0031 (the events René hears, layer 2)
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0032"
down_revision: str | None = "0031"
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
    "provider.added",
    "provider.key_set",
    "model.verified",
    "model.assigned",
    "story.restored",
)
TYPES = (*TYPES_BEFORE, "provider.deleted", "model.deleted")


def _set_types(values: tuple[str, ...]) -> None:
    name = op.f("ck_activity_event_type")
    op.drop_constraint(name, "activity_event", type_="check")
    op.create_check_constraint(name, "activity_event", f"type IN ({', '.join(repr(v) for v in values)})")


def upgrade() -> None:
    _set_types(TYPES)


def downgrade() -> None:
    _set_types(TYPES_BEFORE)
