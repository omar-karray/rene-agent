"""What a bug sheet tells (plan LB.2, LB.3, ADR-123): the `story.*` events of kind `bug` with the bug request
as their only key (`store.sheet_event`), read back as « fiche du bug REQ-34 … » in René's activity feed
(`domain/activity.py`) and as the open chat's « after » line (`activity/heard.py`: `kind`, `priority`; the
words are the web's, `web/lib/bug-lines.test.ts`). A sheet's runs write no run event (`QUIET_GRAPHS`)."""

import pytest

from app.activity.heard import heard_of
from app.bugs.store import GRAPH_NAME, sheet_event
from app.domain.activity import QUIET_GRAPHS, facts, is_bug_sheet, short
from tests.activity.support.fakes import event

PO = "alice"


def test_a_sheet_event_keys_the_bug_request_and_says_it_is_a_bug() -> None:
    told = sheet_event("pushed", 101, 34, data={"plane_ref": "CAD-31", "priority": "urgent"})
    assert (told.type, told.actor, told.refs) == ("story.pushed", "po", ("REQ-34",))
    assert told.data == {"kind": "bug", "sheet_id": 101, "plane_ref": "CAD-31", "priority": "urgent"}
    assert sheet_event("drafted", 101, 34, actor="rene").actor == "rene"


def bug(id: int, kind: str, *refs: str, **data: object) -> object:
    return event(id, kind, "po", username=PO, refs=refs or ("REQ-34",), kind="bug", sheet_id=100 + id, **data)


@pytest.mark.parametrize(
    ("kind", "line"),
    [
        ("story.drafted", "fiche du bug REQ-34 rédigée par René"),
        ("story.approved", "fiche du bug REQ-34 validée par la PO"),
        ("story.pushed", "fiche du bug REQ-34 envoyée dans Plane"),
        ("story.rejected", "fiche du bug REQ-34 rejetée par la PO"),
        ("story.edited", "fiche du bug REQ-34 modifiée par la PO"),
        ("story.deleted", "fiche du bug REQ-34 supprimée par la PO"),
        ("story.restored", "fiche du bug REQ-34 remise par la PO"),
        ("story.push_failed", "fiche du bug REQ-34 non envoyée dans Plane"),
    ],
)
def test_the_feed_says_bug_never_story(kind: str, line: str) -> None:
    told = bug(1, kind)
    assert is_bug_sheet(told)  # type: ignore[arg-type]
    assert [short(f) for f in facts([told], {})] == [line]  # type: ignore[list-item]


def test_two_sheets_sent_together_are_one_line_and_a_story_stays_apart() -> None:
    newest_first = [
        bug(3, "story.pushed", "REQ-35"),
        bug(2, "story.pushed", "REQ-34"),
        event(1, "story.pushed", "po", username=PO, refs=("US-7", "REQ-12")),
    ]
    lines = [short(f) for f in facts(newest_first, {})]  # type: ignore[arg-type]
    assert "fiches des bugs REQ-35, REQ-34 envoyées dans Plane" in lines  # newest first, as stories
    assert "story US-7 envoyée dans Plane (REQ-12)" in lines


def test_the_after_line_carries_the_kind_and_the_priority_sent() -> None:
    sent = heard_of(bug(7, "story.pushed", plane_ref="CAD-31", priority="urgent"), PO, "chat")  # type: ignore[arg-type]
    assert sent is not None and (sent.kind, sent.priority, sent.plane_ref) == ("bug", "urgent", "CAD-31")
    story = heard_of(event(8, "story.pushed", "po", username=PO, plane_ref="CAD-12"), PO, "chat")
    assert story is not None and (story.kind, story.priority) == ("story", None)


def test_a_sheets_runs_are_quiet() -> None:
    assert GRAPH_NAME in QUIET_GRAPHS
