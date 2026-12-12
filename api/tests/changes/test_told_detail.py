"""What a change's activity event keeps for the open chat's « after » line (rev 2 layer 4b, L7): keys, counts,
the PO's choice and priority codes, never a title, a need's words or the PO's note (rule 11)."""

from datetime import UTC, datetime
from typing import Any

from app.changes.ops.delete import OPERATION as DELETE
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import OPERATION as MERGE
from app.changes.ops.merge import MergeArgs
from app.changes.service import change_event, told_detail
from app.changes.store import EntryRow
from tests.changes.support.ops import world

AT = datetime(2026, 12, 1, tzinfo=UTC)


def entry(operation: Any, draft: Any, **facts: Any) -> EntryRow:
    return EntryRow(
        id=1,
        at=AT,
        actor="po",
        via="screen",
        operation=operation,
        targets=list(draft.targets),
        before=draft.before,
        after=draft.after,
        inverse=None,
        **facts,
    )


def test_a_merge_keeps_both_keys_the_needs_moved_and_the_kept_requests_total() -> None:
    merged = entry("merge", MERGE.change(MergeArgs(absorbed=35, into=34), world()))
    assert told_detail(merged) == {"subject": "REQ-35", "destination": "REQ-34", "needs": 1, "total": 3}
    assert change_event(merged).data["detail"] == told_detail(merged)


def test_a_delete_keeps_the_pos_choice_for_its_needs() -> None:
    deleted = entry("delete", DELETE.change(DeleteArgs(request=34, choice="later"), world()))
    assert told_detail(deleted) == {"subject": "REQ-34", "needs": 2, "choice": "later"}


def test_a_priority_keeps_its_codes_without_the_pos_note() -> None:
    key = "REQ-34"
    reprioritized = EntryRow(
        id=2,
        at=AT,
        actor="po",
        via="screen",
        operation="reprioritize",
        targets=[key],
        before={key: {"title": "Export PDF du Gantt", "override": {}}},
        after={key: {"title": "Export PDF du Gantt", "override": {"moscow": "must", "note": "client clé"}}},
        inverse=None,
    )
    told = told_detail(reprioritized)
    assert told == {"subject": key, "priority_before": {}, "priority_after": {"moscow": "must"}}
    assert "client clé" not in str(change_event(reprioritized).data)
    assert "Export PDF" not in str(change_event(reprioritized).data)


def test_an_entry_it_cannot_read_keeps_no_detail() -> None:
    broken = EntryRow(
        id=3,
        at=AT,
        actor="po",
        via="screen",
        operation="merge",
        targets=[],
        before={},
        after={},
        inverse=None,
    )
    assert told_detail(broken) is None and "detail" not in change_event(broken).data
