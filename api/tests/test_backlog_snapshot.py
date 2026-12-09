"""The Plane snapshot behind the Flux page (T7.6): read from recorded Plane v1.5.1 responses, then cached."""

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from app.backlog.snapshot import (
    BacklogSnapshot,
    PlaneItem,
    PlaneUnavailable,
    SnapshotCache,
    read_snapshot,
)
from app.connectors.plane import PlaneClient

pytestmark = pytest.mark.anyio

FIXTURES = Path(__file__).parent / "fixtures" / "plane"
WS = "http://plane.test/api/v1/workspaces/cadenza"
PID = "cf24222c-7621-4ac8-a78c-b8d17f758286"
EXPORT_7 = "43176742-5ef7-48be-bf11-521d4c01b3e1"  # SPIKE-7, the one comment of the fixture sits under it
EXPORT_5 = "38a5bf4e-fdb2-4e1a-b8ca-a1c14e5f99f6"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def last_page(name: str) -> dict[str, Any]:
    return dict(fixture(name)) | {"next_page_results": False}


def empty_page() -> dict[str, Any]:
    return last_page("comments_page") | {"results": [], "count": 0}


def recorded_plane() -> None:
    respx.get(f"{WS}/projects/").respond(json=fixture("projects"))
    respx.get(f"{WS}/projects/{PID}/states/").respond(json=fixture("states"))
    respx.get(f"{WS}/projects/{PID}/work-items/").respond(json=last_page("work_items_page"))
    respx.get(f"{WS}/projects/{PID}/intake-issues/").respond(json=last_page("intake_page"))
    respx.get(f"{WS}/projects/{PID}/work-items/{EXPORT_7}/comments/").respond(json=fixture("comments_page"))
    respx.get(f"{WS}/projects/{PID}/work-items/{EXPORT_5}/comments/").respond(json=empty_page())


def plane() -> PlaneClient:
    return PlaneClient("http://plane.test", "test-key", "cadenza")


@respx.mock
async def test_a_snapshot_has_every_work_item_by_sequence_with_its_state_comments_and_the_intake() -> None:
    recorded_plane()
    async with plane() as client:
        snapshot = await read_snapshot(client, "SPIKE")

    assert [(i.ref, i.sequence_id, i.state, i.group) for i in snapshot.items] == [
        ("SPIKE-5", 5, "Backlog", "backlog"),
        ("SPIKE-7", 7, "Backlog", "backlog"),
    ]
    assert snapshot.items[1].title == "[spike 135109] Export Gantt en PDF"
    assert snapshot.items[1].external_source == "po-copilot"
    assert snapshot.items[0].comment_ids == ()
    comment = fixture("comments_page")["results"][0]["id"]
    assert snapshot.comment_parents() == {comment: EXPORT_7}
    assert snapshot.intake == {i["id"]: i["issue"] for i in fixture("intake_page")["results"]}


@respx.mock
async def test_a_missing_project_and_an_unreachable_plane_are_typed() -> None:
    respx.get(f"{WS}/projects/").respond(json=fixture("projects"))
    async with plane() as client:
        with pytest.raises(PlaneUnavailable, match="no project 'CAD'") as missing:
            await read_snapshot(client, "CAD")
    assert missing.value.reason == "no_project"

    respx.get(f"{WS}/projects/").mock(side_effect=httpx.ConnectError("refused"))
    async with plane() as client:
        with pytest.raises(PlaneUnavailable, match="ConnectError") as down:
            await read_snapshot(client, "SPIKE")
    assert down.value.reason == "unreachable"


# ── Cache ───────────────────────────────────────────────────────────────────────────────────────────

SNAPSHOT = BacklogSnapshot(
    project="CAD",
    items=(PlaneItem(id="w-1", sequence_id=1, ref="CAD-1", title="Export", state="Todo", group="unstarted"),),
)


class Loads:
    """A loader that counts its reads; `fail` makes the next reads raise, `gate` holds them."""

    def __init__(self) -> None:
        self.count = 0
        self.fail = False
        self.gate: asyncio.Event | None = None

    async def __call__(self) -> BacklogSnapshot:
        self.count += 1
        if self.gate is not None:
            await self.gate.wait()
        if self.fail:
            raise PlaneUnavailable("unreachable", "GET /projects/: ConnectError")
        return SNAPSHOT


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


async def test_a_snapshot_is_kept_for_its_ttl_and_a_refresh_reads_again() -> None:
    loads, clock = Loads(), Clock()
    cache = SnapshotCache(loads, ttl=60, failure_ttl=10, clock=clock)

    assert await cache.get() == SNAPSHOT
    clock.now = 59
    await cache.get()
    assert loads.count == 1
    await cache.get(refresh=True)
    assert loads.count == 2
    clock.now = 59 + 61
    await cache.get()
    assert loads.count == 3


async def test_a_failure_is_kept_briefly_so_a_down_plane_is_not_hammered() -> None:
    loads, clock = Loads(), Clock()
    loads.fail = True
    cache = SnapshotCache(loads, ttl=60, failure_ttl=10, clock=clock)

    for _ in range(2):
        with pytest.raises(PlaneUnavailable):
            await cache.get()
    assert loads.count == 1
    loads.fail, clock.now = False, 11
    assert await cache.get() == SNAPSHOT
    assert loads.count == 2


async def test_concurrent_readers_share_one_read() -> None:
    loads = Loads()
    loads.gate = asyncio.Event()
    cache = SnapshotCache(loads)

    waiting = [asyncio.ensure_future(cache.get()) for _ in range(3)]
    await asyncio.sleep(0)
    loads.gate.set()
    assert await asyncio.gather(*waiting) == [SNAPSHOT] * 3
    assert loads.count == 1


async def test_the_feed_waits_a_bounded_time_and_the_read_goes_on_for_the_next_caller() -> None:
    loads = Loads()
    loads.gate = asyncio.Event()
    cache = SnapshotCache(loads)

    assert await cache.within(0.01) is None  # Plane slow: the feed answers without it
    loads.gate.set()
    assert await cache.within(1) == SNAPSHOT
    assert loads.count == 1  # the first read finished and was kept

    loads.fail = True
    assert await SnapshotCache(loads).within(1) is None  # Plane down: None, not an error
