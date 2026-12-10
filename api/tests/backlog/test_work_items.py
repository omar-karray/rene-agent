"""A Plane work item as an object page links it (TU.3): the stored match, the snapshot's references, one URL
shape (`core.links.work_item_url`)."""

import pytest

from app.backlog.snapshot import BacklogSnapshot, PlaneUnavailable, SnapshotCache
from app.backlog.work_items import matched_work_item, snapshot_refs, work_item_link
from app.core.links import work_item_url
from app.core.settings import Settings
from tests.backlog.support.routes import SNAPSHOT
from tests.screens.support.catalog import CAD_7

pytestmark = pytest.mark.anyio
SETTINGS = Settings(plane_public_url="http://plane.test/", plane_workspace_slug="cadenza")


class Plane:
    def __init__(self, *, down: bool = False) -> None:
        self.down = down
        self.reads = 0

    async def __call__(self) -> BacklogSnapshot:
        self.reads += 1
        if self.down:
            raise PlaneUnavailable("unreachable", "ConnectError")
        return SNAPSHOT


def test_a_link_carries_the_page_only_with_a_reference() -> None:
    assert work_item_link("w-7", "CAD-7", SETTINGS).model_dump() == {
        "id": "w-7",
        "ref": "CAD-7",
        "url": work_item_url("CAD-7", SETTINGS),
    }
    assert work_item_link("w-7", None, SETTINGS).model_dump() == {"id": "w-7", "ref": None, "url": None}
    assert work_item_url("CAD-7", SETTINGS) == "http://plane.test/cadenza/browse/CAD-7/"


def test_a_requests_match_is_read_from_what_the_backlog_check_stored() -> None:
    linked = matched_work_item(CAD_7, SETTINGS)
    assert linked is not None and (linked.id, linked.ref) == ("w-7", "CAD-7")
    assert matched_work_item(None, SETTINGS) is None  # never checked
    assert matched_work_item(CAD_7 | {"work_item_id": None}, SETTINGS) is None  # a new need
    unnamed = matched_work_item(CAD_7 | {"shortlist": []}, SETTINGS)  # stored without its reference
    assert unnamed is not None and (unnamed.id, unnamed.ref, unnamed.url) == ("w-7", None, None)


async def test_references_come_from_the_snapshot_and_plane_is_read_only_when_asked() -> None:
    plane = Plane()
    cache = SnapshotCache(plane)

    assert await snapshot_refs(cache, []) == {}
    assert plane.reads == 0  # nothing pushed: Plane is not read
    assert await snapshot_refs(cache, {"w-2", "w-gone"}) == {"w-2": "CAD-2"}  # an item Plane no longer lists


async def test_without_plane_no_reference_is_known() -> None:
    assert await snapshot_refs(SnapshotCache(Plane(down=True)), {"w-2"}) == {}
