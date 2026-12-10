"""Helpers other test files import, moved out of `tests/test_backlog_routes.py` (TQ pass)."""

from typing import Any

from app.backlog.links import LinkedRequest, LinkRows, PlaneSourced
from app.backlog.snapshot import BacklogSnapshot, PlaneItem


def item(seq: int, **fields: Any) -> PlaneItem:
    values: dict[str, Any] = {
        "id": f"w-{seq}",
        "sequence_id": seq,
        "ref": f"CAD-{seq}",
        "title": f"Ticket {seq}",
        "state": "Backlog",
        "group": "backlog",
    }
    return PlaneItem.model_validate(values | fields)


# CAD-1 matched by request 10 (evidence 1, 2) and holds comment c-1 (feedback 3) under it;
# CAD-2 was pushed by René as story 5 of request 11 (evidence 2, 4); CAD-3 is the intake ticket of feedback 6;
# CAD-4 has nothing behind it.
SNAPSHOT = BacklogSnapshot(
    project="CAD",
    items=(
        item(1, comment_ids=("c-1", "c-team")),
        item(2, external_source="po-copilot", external_id="story-5", state="Todo", group="unstarted"),
        item(3),
        item(4, external_source="cadenza-seed", external_id="BL-04"),
    ),
    intake={"in-6": "w-3", "in-pending": "w-99"},
)


MATCH_1 = {
    "shortlist": [{"id": "w-1", "ref": "CAD-1", "external_id": None, "title": "Ticket 1", "similarity": 0.8}],
    "floor": 0.5,
    "work_item_id": "w-1",
    "reason": "Même besoin.",
    "relations": [{"id": "w-1", "relation": "meme_besoin", "justification": "Le même export."}],
}


ROWS = LinkRows(
    requests=(
        LinkedRequest(
            id=10,
            title="Export PDF",
            kind="feature",
            plane_issue_id="w-1",
            backlog_match=MATCH_1,
            feedback_ids=(1, 2),
        ),
        LinkedRequest(
            id=11,
            title="Push Android",
            kind="feature",
            plane_issue_id=None,
            stories=((5, "w-2"),),
            feedback_ids=(2, 4),
        ),
    ),
    sourced=(
        PlaneSourced(feedback_id=3, channel="comment", source_ref="c-1"),
        PlaneSourced(feedback_id=6, channel="intake", source_ref="in-6"),
        PlaneSourced(feedback_id=7, channel="comment", source_ref="c-unknown"),  # under no listed item
        PlaneSourced(feedback_id=8, channel="intake", source_ref="in-pending"),  # not accepted: not listed
    ),
)


class FakeLinks:
    def __init__(self, rows: LinkRows) -> None:
        self.rows = rows

    async def link_rows(self) -> LinkRows:
        return self.rows
