"""The demo clock (rule 13, ADR-022): time-relative code reads `now()`, never `datetime.now()`.

`DEMO_NOW` freezes it, so "the last 2 weeks" means the same thing on baking day and on demo day; empty = the
real clock.
"""

from datetime import UTC, datetime

from app.core.settings import Settings, get_settings


def now(settings: Settings | None = None) -> datetime:
    """An aware datetime: `DEMO_NOW` when set, else the real clock."""
    frozen = (settings or get_settings()).demo_now
    return frozen if frozen is not None else datetime.now(UTC)
