"""`GET /backlog` and the feedback ↔ work item join (T7.6), on a fake Plane snapshot and fake link rows."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog.links import BacklogIndex, LinkedRequest, LinkRows, PlaneSourced, assemble_rows
from app.backlog.links import get_link_reader as links_dependency
from app.backlog.routes import get_snapshot_cache, story_id
from app.backlog.snapshot import BacklogSnapshot, PlaneUnavailable, SnapshotCache
from app.main import app
from tests.backlog.support.routes import MATCH_1, ROWS, SNAPSHOT, FakeLinks, item

# ── The join ────────────────────────────────────────────────────────────────────────────────────────


def test_every_link_counts_a_feedback_once_with_its_reasons() -> None:
    index = BacklogIndex(SNAPSHOT, ROWS)

    assert index.feedback_of("w-1") == {1, 2, 3}
    assert index.feedback_of("w-2") == {2, 4}
    assert index.feedback_of("w-3") == {6}
    assert index.feedback_of("w-4") == set()
    assert [(r.ref, r.via) for r in index.refs_of(2)] == [("CAD-1", ["request"]), ("CAD-2", ["story"])]
    assert [(r.ref, r.title, r.via) for r in index.refs_of(3)] == [("CAD-1", "Ticket 1", ["comment"])]
    assert index.refs_of(7) == [] and index.refs_of(8) == []
    assert index.feedback_of("w-99") == set()  # a pending intake ticket leads nowhere until accepted


def test_requests_on_an_item_carry_the_judges_verdict_or_the_story() -> None:
    index = BacklogIndex(SNAPSHOT, ROWS)

    [matched] = index.requests_on("w-1")
    assert (matched.id, matched.matched, matched.verdict, matched.story_id) == (10, True, "meme_besoin", None)
    [pushed] = index.requests_on("w-2")
    assert (pushed.id, pushed.matched, pushed.verdict, pushed.story_id) == (11, False, None, 5)


def test_a_request_matched_and_pushed_to_the_same_item_is_one_request_with_both_links() -> None:
    both = LinkedRequest(
        id=12, title="Export", kind="feature", plane_issue_id="w-1", stories=((8, "w-1"),), feedback_ids=(9,)
    )
    index = BacklogIndex(SNAPSHOT, LinkRows(requests=(both,)))

    [request] = index.requests_on("w-1")
    assert (request.matched, request.story_id) == (True, 8)
    assert [r.via for r in index.refs_of(9)] == [["request", "story"]]


def test_a_bug_s_sent_sheet_links_its_request_s_feedback_to_its_work_item() -> None:
    """A bug's sheet sent to Plane is no story (ADR-123): its own « bug » link, its own id on the request."""
    bug = LinkedRequest(
        id=14,
        title="Page blanche",
        kind="bug",
        plane_issue_id=None,
        sheets=((101, "w-4"),),
        feedback_ids=(21, 22),
    )
    index = BacklogIndex(SNAPSHOT, LinkRows(requests=(bug,)))

    assert index.feedback_of("w-4") == {21, 22}
    assert [(r.ref, r.via) for r in index.refs_of(21)] == [("CAD-4", ["bug"])]
    [request] = index.requests_on("w-4")
    assert (request.id, request.matched, request.story_id, request.sheet_id) == (14, False, None, 101)
    # matched by the backlog check too: one request, both links
    both = bug.model_copy(update={"plane_issue_id": "w-4"})
    assert [r.via for r in BacklogIndex(SNAPSHOT, LinkRows(requests=(both,))).refs_of(22)] == [
        ["request", "bug"]
    ]


def test_without_plane_the_database_links_remain_with_the_stored_reference() -> None:
    index = BacklogIndex(None, ROWS)

    assert [(r.id, r.ref, r.title, r.via) for r in index.refs_of(1)] == [("w-1", "CAD-1", None, ["request"])]
    assert [(r.id, r.ref) for r in index.refs_of(4)] == [("w-2", None)]  # a story: no stored reference
    assert index.refs_of(3) == [] and index.refs_of(6) == []  # comment and intake links need Plane


def test_the_readers_tuples_become_typed_rows() -> None:
    rows = assemble_rows(
        requests=[(10, "Export PDF", "feature", "w-1", MATCH_1), (11, "Push", "bug", None, None)],
        evidence=[(10, 2), (10, 1), (11, 4)],
        stories=[(5, 11, "w-2")],
        sourced=[(3, "comment", "c-1")],
        sheets=[(101, 11, "w-4")],
    )
    assert [(r.id, r.kind, r.feedback_ids, r.stories, r.sheets) for r in rows.requests] == [
        (10, "feature", (1, 2), (), ()),
        (11, "bug", (4,), ((5, "w-2"),), ((101, "w-4"),)),
    ]
    assert rows.sourced == (PlaneSourced(feedback_id=3, channel="comment", source_ref="c-1"),)


def test_only_po_copilot_items_named_story_n_are_renes() -> None:
    assert story_id(item(1, external_source="po-copilot", external_id="story-42")) == 42
    assert story_id(item(1, external_source="cadenza-seed", external_id="story-42")) is None
    assert story_id(item(1, external_source="po-copilot", external_id="spike-135109")) is None
    assert story_id(item(1)) is None


# ── GET /backlog ────────────────────────────────────────────────────────────────────────────────────


class Loader:
    def __init__(self) -> None:
        self.reads = 0
        self.down = False

    async def __call__(self) -> BacklogSnapshot:
        self.reads += 1
        if self.down:
            raise PlaneUnavailable("unreachable", "GET /projects/: ConnectError")
        return SNAPSHOT


@pytest.fixture
def plane() -> Iterator[Loader]:
    loader = Loader()
    cache = SnapshotCache(loader)
    app.dependency_overrides[get_snapshot_cache] = lambda: cache
    app.dependency_overrides[links_dependency] = lambda: FakeLinks(ROWS)
    yield loader
    for dependency in (get_snapshot_cache, links_dependency):
        app.dependency_overrides.pop(dependency, None)


def get(path: str, status: int = 200) -> Any:
    response = TestClient(app).get(path)
    assert response.status_code == status, response.text
    return response.json()


def test_the_backlog_lists_the_most_backed_items_first_then_by_sequence(plane: Loader) -> None:
    body = get("/backlog")

    assert body["project"] == "CAD"
    assert [(i["ref"], i["feedback_count"]) for i in body["items"]] == [
        ("CAD-1", 3),
        ("CAD-2", 2),
        ("CAD-3", 1),
        ("CAD-4", 0),
    ]
    first, pushed = body["items"][0], body["items"][1]
    assert first["requests"] == [
        {
            "id": 10,
            "title": "Export PDF",
            "kind": "feature",
            "matched": True,
            "verdict": "meme_besoin",
            "story_id": None,
            "sheet_id": None,
        }
    ]
    assert (first["by_rene"], first["story_id"]) == (False, None)
    assert (pushed["by_rene"], pushed["story_id"]) == (True, 5)
    assert pushed["state"] == {"name": "Todo", "group": "unstarted"}
    assert first["url"].endswith("/browse/CAD-1/")


def test_the_backlog_is_cached_and_a_refresh_reads_plane_again(plane: Loader) -> None:
    get("/backlog")
    get("/backlog")
    assert plane.reads == 1
    get("/backlog?refresh=true")
    assert plane.reads == 2


def test_an_unreachable_plane_is_a_typed_503(plane: Loader) -> None:
    plane.down = True
    body = get("/backlog", 503)
    assert body == {"reason": "unreachable", "detail": "GET /projects/: ConnectError"}
