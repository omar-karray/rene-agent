"""LB.4, a bug's life read from the Plane mirror (`domain/bugs.py`), on recorded Plane responses: no Plane
call.

The recorded work items (Plane v1.5.1, `tests/fixtures/plane/work_items_page.json`) are René's two pushed
items, both in the backlog with no `completed_at`; the « fixed » one below is that recording with the done
state and its date, as Plane writes them when the team closes the item.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from app.connectors.plane import WorkItem
from app.domain.bugs import SentItem, bug_life
from tests.support import paths

FIXTURES = paths.FIXTURES / "plane"
FIXED_AT = datetime(2026, 12, 8, 16, 30, tzinfo=UTC)


def recorded() -> list[dict[str, Any]]:
    page = json.loads((FIXTURES / "work_items_page.json").read_text(encoding="utf-8"))
    return list(page["results"])


def groups() -> dict[str, str]:
    states = json.loads((FIXTURES / "states.json").read_text(encoding="utf-8"))
    return {s["id"]: s["group"] for s in states["results"]}


def sent(raw: dict[str, Any]) -> SentItem:
    item = WorkItem.model_validate(raw)
    return SentItem(group=groups().get(item.state or "", ""), completed_at=item.completed_at)


def done(raw: dict[str, Any]) -> dict[str, Any]:
    completed = next(i for i, g in groups().items() if g == "completed")
    return raw | {"state": completed, "completed_at": FIXED_AT.isoformat()}


def test_a_recorded_item_in_the_backlog_is_sent() -> None:
    life = bug_life(sent(recorded()[0]), reports=[FIXED_AT])
    assert life is not None and life.stage == "sent" and life.fixed_at is None


def test_a_bug_never_sent_has_no_life_yet() -> None:
    assert bug_life(None, reports=[FIXED_AT]) is None


def test_an_item_done_in_plane_is_fixed_until_a_customer_reports_it_again() -> None:
    item = sent(done(recorded()[0]))
    assert item.completed_at == FIXED_AT
    before = [FIXED_AT - timedelta(days=3), FIXED_AT]
    fixed = bug_life(item, reports=before)
    assert fixed is not None and (fixed.stage, fixed.fixed_at, fixed.new_reports) == ("fixed", FIXED_AT, 0)
    again = bug_life(item, reports=[*before, FIXED_AT + timedelta(hours=2), FIXED_AT + timedelta(days=1)])
    assert again is not None and (again.stage, again.new_reports) == ("reopened", 2)


def test_a_done_item_without_its_date_is_fixed_and_a_cancelled_one_is_still_sent() -> None:
    undated = bug_life(SentItem(group="completed", completed_at=None), reports=[FIXED_AT])
    assert undated is not None and undated.stage == "fixed"
    cancelled = bug_life(SentItem(group="cancelled", completed_at=None), reports=[])
    # « ne sera pas corrigé » is the PO's decision, never read from Plane
    assert cancelled is not None and cancelled.stage == "sent"
