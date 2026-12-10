"""The feed's endpoints (ADR-064, `app/activity/routes.py`): the console's « Activity » page and the chat's
notices, on the in-memory feed."""

import asyncio
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.activity.log import get_activity_log
from app.activity.routes import notice_of, notices, resume_mark, router
from app.core.settings import Settings, get_settings
from tests.activity.support.fakes import FakeActivityLog, event


def client(log: FakeActivityLog) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_activity_log] = lambda: log
    app.dependency_overrides[get_settings] = lambda: Settings(demo_timezone="Europe/Paris")
    return TestClient(app)


def test_the_console_page_lists_newest_first_with_its_filters_vocabularies() -> None:
    log = FakeActivityLog(
        events=[
            event(1, "batch.loaded", "po", username="alice", written=3),
            event(2, "run.finished", run_id=4, graph="ingest"),
            event(3, "change.applied", "po", username="bob", refs=("REQ-1",), operation="rename"),
        ]
    )
    page = client(log).get("/console/activity").json()
    assert [e["id"] for e in page["events"]] == [3, 2, 1]
    assert page["usernames"] == ["alice", "bob", "local"] and page["next_before"] is None
    assert "run.failed" in page["types"] and page["actors"] == ["po", "rene", "pipeline", "system"]


def test_the_console_filters_by_person_type_and_day_in_the_pos_time_zone() -> None:
    log = FakeActivityLog()
    response = client(log).get(
        "/console/activity",
        params={
            "username": "alice",
            "type": ["run.failed", "story.pushed"],
            "since": "2026-12-07",
            "until": "2026-12-07",
        },
    )
    assert response.status_code == 200
    (window,) = log.windows
    assert window.usernames == ("alice",) and window.types == ("run.failed", "story.pushed")
    assert window.since == datetime(2026, 12, 6, 23, 0, tzinfo=UTC)  # midnight in Paris
    assert window.until == datetime(2026, 12, 7, 23, 0, tzinfo=UTC)  # the day after, exclusive


def test_a_full_page_says_where_the_next_one_starts() -> None:
    log = FakeActivityLog(events=[event(n, "batch.loaded", "po", written=1) for n in range(1, 6)])
    page = client(log).get("/console/activity", params={"limit": 2}).json()
    assert [e["id"] for e in page["events"]] == [5, 4] and page["next_before"] == 4
    more = client(log).get("/console/activity", params={"limit": 2, "before": 4}).json()
    assert [e["id"] for e in more["events"]] == [3, 2]
    assert client(log).get("/console/activity", params={"type": "nope"}).status_code == 422


def test_the_chat_is_told_only_the_end_of_an_ingest_an_analysis_or_a_prioritize() -> None:
    told = notice_of(event(7, "run.failed", run_id=281, graph="analyze", error="TimeoutError"))
    assert told is not None and (told.graph, told.type, told.ref, told.run_id) == (
        "analyze",
        "run.failed",
        "RUN-281",
        281,
    )
    assert notice_of(event(8, "run.started", run_id=282, graph="analyze")) is None
    assert notice_of(event(9, "run.finished", run_id=283, graph="stories")) is None
    assert notice_of(event(10, "batch.loaded", "po", written=1)) is None


def test_the_stream_sends_each_run_end_once_oldest_first_and_keeps_alive() -> None:
    log = FakeActivityLog(
        events=[
            event(1, "run.finished", run_id=1, graph="ingest"),  # before the mark
            event(2, "run.finished", run_id=2, graph="ingest"),
            event(3, "run.finished", run_id=3, graph="stories"),  # not told
            event(4, "run.interrupted", "system", run_id=4, graph="prioritize"),
        ]
    )

    async def take(count: int) -> list[str]:
        sent: list[str] = []

        async def sleep(_: float) -> None:
            return None

        async for chunk in notices(log, 1, poll=1.0, heartbeat=2.0, sleep=sleep):
            sent.append(chunk)
            if len(sent) == count:
                break
        return sent

    first, second, keepalive = asyncio.run(take(3))
    assert first.startswith("id: 2\nevent: notice\ndata: ") and '"ref": "RUN-2"' in first
    assert second.startswith("id: 4\n") and '"type": "run.interrupted"' in second
    assert keepalive == ": keepalive\n\n"  # nothing new for `heartbeat` seconds


def test_a_reconnect_resumes_after_the_last_event_it_got() -> None:
    assert resume_mark("41", None) == 41
    assert resume_mark(None, 7) == 7
    assert resume_mark("garbage", 7) == 7
    assert resume_mark(None, None) is None  # the newest: no backlog
