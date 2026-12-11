"""What the open chat hears outside a turn (rev 2 layer 2, L7.2, `app/activity/heard.py`), and the stream
that sends it (`GET /activity/stream`): one test per event kind and outcome, on the in-memory feed. The line
itself is the web's, in French and English (`web/lib/heard.test.ts`)."""

import asyncio
import json

import pytest

from app.activity.heard import HEARD_TYPES, heard_of
from app.activity.routes import Listener, notices
from tests.activity.support.fakes import FakeActivityLog, event

PO = "alice"
CHAT = "chat-open"


@pytest.mark.parametrize(
    ("kind", "actor", "data", "expected"),
    [
        ("change.applied", "po", {"operation": "rename", "via": "screen"}, {"operation": "rename"}),
        ("change.applied", "rene", {"operation": "place", "proposal_id": 4}, {"proposed": True}),
        ("change.undone", "po", {"operation": "merge", "undoes_id": 3}, {"operation": "merge"}),
        ("proposal.decided", "po", {"status": "rejected", "operation": "place"}, {"status": "rejected"}),
        ("proposal.decided", "po", {"status": "stale", "operation": "rename"}, {"status": "stale"}),
        ("story.drafted", "rene", {}, {}),
        ("story.rejected", "po", {}, {}),
        ("story.pushed", "po", {"plane_issue_id": "w-1", "plane_ref": "CAD-12"}, {"plane_ref": "CAD-12"}),
        ("story.push_failed", "po", {}, {}),
        ("story.edited", "po", {}, {}),
        ("story.deleted", "po", {}, {}),
        ("story.restored", "po", {}, {}),
    ],
)
def test_each_kind_the_po_did_elsewhere_is_heard_with_its_keys_and_outcome(
    kind: str, actor: str, data: dict[str, object], expected: dict[str, object]
) -> None:
    heard = heard_of(event(7, kind, actor, username=PO, refs=("US-7", "REQ-34"), **data), PO, CHAT)
    assert heard is not None and (heard.id, heard.type, heard.refs) == (7, kind, ["US-7", "REQ-34"])
    assert heard.model_dump(include=set(expected)) == expected


def test_every_heard_kind_has_its_case() -> None:
    assert len(HEARD_TYPES) == 10 and "story.approved" not in HEARD_TYPES  # its send tells it


@pytest.mark.parametrize(
    ("told", "why"),
    [
        (event(1, "change.applied", "po", username=PO, thread_id=CHAT, operation="rename"), "this chat's"),
        (event(2, "change.applied", "po", username="bob", operation="rename"), "another person's"),
        (event(3, "story.drafted", "pipeline", username=PO), "a batch's draft"),
        (event(4, "story.approved", "po", username=PO), "its send tells it"),
        (event(5, "proposal.decided", "po", username=PO, status="applied"), "its change tells it"),
        (event(6, "proposal.decided", "po", username=PO, status="done"), "the page's change tells it"),
        (event(7, "settings.changed", "po", username=PO, setting="model"), "not a kind René follows"),
        (event(8, "backlog.changed", "system", username=PO, added=1), "not the PO's hand"),
    ],
)
def test_what_is_not_heard(told: object, why: str) -> None:
    assert heard_of(told, PO, CHAT) is None, why  # type: ignore[arg-type]


def test_a_card_decided_elsewhere_than_the_open_chat_is_heard() -> None:
    """Decided on the Flux panel (no conversation) or in another conversation of the PO's."""
    panel = event(1, "proposal.decided", "po", username=PO, status="rejected")
    other = event(2, "proposal.decided", "po", username=PO, thread_id="chat-other", status="stale")
    assert heard_of(panel, PO, CHAT) is not None and heard_of(other, PO, CHAT) is not None


def test_the_stream_sends_the_after_lines_beside_the_notices_oldest_first() -> None:
    """The done-when of L7: a story sent from the Stories page reaches the open chat, as its own event."""
    log = FakeActivityLog(
        events=[
            event(2, "story.pushed", "po", username=PO, refs=("US-7", "REQ-34"), plane_ref="CAD-12"),
            event(3, "run.finished", run_id=9, graph="analyze"),
            event(4, "change.applied", "po", username=PO, thread_id=CHAT, operation="rename"),  # not told
            event(5, "story.deleted", "po", username=PO, refs=("US-8", "REQ-35")),
        ]
    )

    async def take(count: int) -> list[str]:
        sent: list[str] = []

        async def sleep(_: float) -> None:
            return None

        async for chunk in notices(log, 1, Listener(PO, CHAT), poll=1.0, heartbeat=60.0, sleep=sleep):
            sent.append(chunk)
            if len(sent) == count:
                break
        return sent

    pushed, ended, deleted = asyncio.run(take(3))
    assert pushed.startswith("id: 2\nevent: after\ndata: ")
    assert json.loads(pushed.split("data: ", 1)[1])["plane_ref"] == "CAD-12"
    assert ended.startswith("id: 3\nevent: notice\n")
    assert deleted.startswith("id: 5\nevent: after\n") and '"story.deleted"' in deleted


def test_without_a_listener_the_stream_tells_run_ends_only() -> None:
    log = FakeActivityLog(events=[event(2, "story.pushed", "po", refs=("US-7",))])
    windows: list[tuple[str, ...]] = []

    async def first() -> None:
        async def sleep(_: float) -> None:
            raise asyncio.CancelledError

        try:
            async for _ in notices(log, 1, sleep=sleep):
                pass
        except asyncio.CancelledError:
            windows.extend(w.types for w in log.windows)

    asyncio.run(first())
    assert windows and all("story.pushed" not in types for types in windows)
