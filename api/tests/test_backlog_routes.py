"""`GET /backlog` and the feedback ↔ work item join (T7.6), on a fake Plane snapshot and fake link rows."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog_links import BacklogIndex, LinkedRequest, LinkRows, PlaneSourced, assemble_rows
from app.backlog_links import get_link_reader as links_dependency
from app.backlog_routes import get_snapshot_cache, story_id
from app.backlog_snapshot import BacklogSnapshot, PlaneItem, PlaneUnavailable, SnapshotCache
from app.core.links import work_item_url
from app.core.settings import Settings
from app.main import app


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
    )
    assert [(r.id, r.kind, r.feedback_ids, r.stories) for r in rows.requests] == [
        (10, "feature", (1, 2), ()),
        (11, "bug", (4,), ((5, "w-2"),)),
    ]
    assert rows.sourced == (PlaneSourced(feedback_id=3, channel="comment", source_ref="c-1"),)


def test_only_po_copilot_items_named_story_n_are_renes() -> None:
    assert story_id(item(1, external_source="po-copilot", external_id="story-42")) == 42
    assert story_id(item(1, external_source="cadenza-seed", external_id="story-42")) is None
    assert story_id(item(1, external_source="po-copilot", external_id="spike-135109")) is None
    assert story_id(item(1)) is None


def test_the_work_item_url_is_built_in_one_place_from_the_public_host() -> None:
    settings = Settings(plane_public_url="http://plane.localhost/", plane_workspace_slug="cadenza")
    assert work_item_url("CAD-12", settings) == "http://plane.localhost/cadenza/browse/CAD-12/"


# ── GET /backlog ────────────────────────────────────────────────────────────────────────────────────


class FakeLinks:
    def __init__(self, rows: LinkRows) -> None:
        self.rows = rows

    async def link_rows(self) -> LinkRows:
        return self.rows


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
