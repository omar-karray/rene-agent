"""What the open chat hears outside a turn (rev 2 layer 2, L7.2, `app/activity/heard.py`), and the stream
that sends it (`GET /activity/stream`): one test per event kind and outcome, on the in-memory feed. The line
itself is the web's, in French and English (`web/lib/heard.test.ts`)."""

import asyncio
import json

import pytest

from app.activity.heard import HEARD_TYPES, heard_of
from app.activity.routes import Listener, notices, told_to
from tests.activity.support.fakes import FakeActivityLog, event

PO = "alice"
CHAT = "chat-open"


@pytest.mark.parametrize(
    ("kind", "actor", "data", "expected"),
    [
        ("change.applied", "po", {"operation": "rename", "via": "screen"}, {"operation": "rename"}),
        (
            "change.applied",
            "rene",
            {"operation": "place", "proposal_id": 4},
            {"proposed": True, "proposal_id": 4},
        ),
        ("change.undone", "po", {"operation": "merge", "undoes_id": 3}, {"operation": "merge"}),
        (
            "proposal.decided",
            "po",
            {"status": "rejected", "operation": "place", "proposal_id": 5},
            {"status": "rejected", "proposal_id": 5},
        ),
        ("proposal.decided", "po", {"status": "stale", "operation": "rename"}, {"status": "stale"}),
        ("story.drafted", "rene", {}, {}),
        ("story.drafted", "rene", {"again": True}, {"again": True}),
        ("story.rejected", "po", {}, {}),
        ("story.pushed", "po", {"plane_issue_id": "w-1", "plane_ref": "CAD-12"}, {"plane_ref": "CAD-12"}),
        ("story.push_failed", "po", {}, {}),
        ("story.edited", "po", {}, {}),
        ("story.edited", "po", {"fields": ["title", "points", 3]}, {"fields": ["title", "points"]}),
        ("story.set_aside", "po", {}, {}),
        ("story.taken_back", "po", {}, {}),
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
    assert len(HEARD_TYPES) == 13 and "story.approved" not in HEARD_TYPES  # its send tells it
    assert "run.finished" in HEARD_TYPES  # its S1 alarms only (the tests below)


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


# ── The S1 alarm (rev 2 layer 4b, plan LB.5): a run's end that made a bug S1 ─────────────────────────
ALARMS = [{"request": "REQ-34", "feedback": "FB-29"}, {"request": "REQ-36", "feedback": "FB-51"}]


def test_a_run_s_s1_alarm_is_heard_by_who_ran_it_even_in_the_conversation_that_drove_it() -> None:
    for thread in (None, CHAT):  # the analysis page, or a guided step driven from this chat
        ended = event(9, "run.finished", username=PO, run_id=4, thread_id=thread, alarms=ALARMS)
        heard = heard_of(ended, PO, CHAT)
        assert heard is not None and (heard.type, heard.refs, heard.kind) == (
            "run.finished",
            ["REQ-34", "REQ-36"],
            "bug",
        )
        assert [a.model_dump() for a in heard.alarms] == ALARMS


@pytest.mark.parametrize(
    ("told", "why"),
    [
        (event(1, "run.finished", username=PO, run_id=4, graph="analyze"), "no alarm: the notice tells it"),
        (event(2, "run.finished", username="bob", run_id=4, graph="analyze", alarms=ALARMS), "another's run"),
        (event(3, "run.failed", username=PO, run_id=4, graph="analyze", alarms=ALARMS), "a failed run"),
        (event(4, "run.finished", username=PO, run_id=4, alarms=[{"request": 34}]), "a malformed alarm"),
    ],
)
def test_a_run_s_end_without_an_alarm_of_theirs_is_not_heard(told: object, why: str) -> None:
    assert heard_of(told, PO, CHAT) is None, why  # type: ignore[arg-type]


def test_an_event_without_an_alarm_keeps_its_payload() -> None:
    heard = heard_of(event(7, "story.deleted", "po", username=PO, refs=("US-8",)), PO, CHAT)
    assert heard is not None and not {"alarms", "proposal_id"} & set(heard.model_dump(mode="json"))


def test_the_stream_tells_an_analysis_that_made_a_bug_s1_as_its_notice_then_its_alarm() -> None:
    log = FakeActivityLog(
        events=[event(3, "run.finished", username=PO, run_id=9, graph="analyze", alarms=ALARMS[:1])]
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

    notice, alarm = asyncio.run(take(2))
    assert notice.startswith("id: 3\nevent: notice\n")
    assert alarm.startswith("id: 3\nevent: after\n")
    assert json.loads(alarm.split("data: ", 1)[1])["alarms"] == ALARMS[:1]


# ── The page's refresh (owner, 2026-12-14): every change, whoever made it ─────────────────────────────


def test_the_pages_stream_sends_every_change_no_after_line_carries_as_changed() -> None:
    log = FakeActivityLog(
        events=[
            event(2, "change.applied", "po", username=PO, operation="place"),  # theirs: an « after » line
            event(3, "change.applied", "pipeline", username=PO, operation="create"),  # a run's writes
            event(4, "change.undone", "po", username="bob", operation="merge"),  # another person's
            event(5, "story.drafted", "pipeline", username=PO, refs=("US-9", "REQ-34")),  # a batch's draft
            event(6, "proposal.decided", "po", username="bob", status="rejected"),  # no row changed
        ]
    )

    async def take(count: int) -> list[str]:
        sent: list[str] = []

        async def sleep(_: float) -> None:
            return None

        async for chunk in notices(log, 1, Listener(PO), poll=1.0, heartbeat=60.0, sleep=sleep):
            sent.append(chunk)
            if len(sent) == count:
                break
        return sent

    mine, run_wrote, other, drafted = asyncio.run(take(4))
    assert mine.startswith("id: 2\nevent: after\n")
    assert run_wrote.startswith("id: 3\nevent: changed\n")
    assert json.loads(run_wrote.split("data: ", 1)[1])["operation"] == "create"
    assert other.startswith("id: 4\nevent: changed\n") and drafted.startswith("id: 5\nevent: changed\n")


def test_a_conversations_stream_sends_no_refresh() -> None:
    told = told_to(
        event(3, "change.applied", "pipeline", username=PO, operation="create"), Listener(PO, CHAT)
    )
    assert told == ()
