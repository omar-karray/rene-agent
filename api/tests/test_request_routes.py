"""`GET /requests/{id}` (TU.3): a request with its theme, its backlog match, its rank or its severity and its
stories, offline on the fakes of the screens it shares its sources with (catalog, ranking, triage, stories,
backlog snapshot)."""

import asyncio
from collections.abc import Iterator
from functools import partial
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog_routes import get_snapshot_cache
from app.backlog_snapshot import BacklogSnapshot, PlaneUnavailable, SnapshotCache
from app.catalog_routes import get_catalog_reader, get_now
from app.core.links import work_item_url
from app.core.settings import get_settings
from app.domain.triage import TriageRules
from app.graphs.prioritize_ranking import Ranking
from app.graphs.stories_store import Status, StoryRow
from app.main import app
from app.prioritize_routes import RankingSources, current_ranking, get_ranking_sources
from app.request_routes import RequestSources, build_request_detail, feature_priority, get_story_rows
from app.triage_routes import get_triage_reader, get_triage_rules
from tests import test_catalog_routes as catalog
from tests import test_triage_routes as triage
from tests.test_backlog_routes import item
from tests.test_prioritize_graph import WORLD, MemoryStore, candidate
from tests.test_prioritize_ranking import SOURCES, judged

# The catalog's requests: 1 a feature of theme 1 matched to CAD-7, 2 a bug of theme 2, 3 a feature in no
# theme; and two more the ranking cannot place: 5 has no analysed evidence, 6 was saved after the run.
CATALOG_EXTRA = [catalog.request_row(5, None, evidence_count=0), catalog.request_row(6, None)]
LATE = candidate("fr-6", "Import Jira", [("j1", "M2", "mid", "email")])
RULES = TriageRules(blocking_accounts=2, large_accounts=5)


def story(story_id: int, request: int, status: Status, plane_issue_id: str | None = None) -> StoryRow:
    return StoryRow(
        id=story_id,
        request_id=request,
        thread_id=f"t-{story_id}",
        title=f"Story {story_id}",
        status=status,
        points=None,
        invest_passed=None,
        plane_issue_id=plane_issue_id,
    )


class FakeStories:
    def __init__(self) -> None:
        self.rows = [story(3, 1, "draft"), story(2, 3, "rejected"), story(1, 1, "pushed", "w-31")]

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        return [
            r
            for r in self.rows
            if (status is None or r.status == status) and (request_id is None or r.request_id == request_id)
        ]


class Plane:
    def __init__(self) -> None:
        self.down = False
        self.reads = 0

    async def __call__(self) -> BacklogSnapshot:
        self.reads += 1
        if self.down:
            raise PlaneUnavailable("unreachable", "ConnectError")
        return BacklogSnapshot(project="CAD", items=(item(7), item(31, id="w-31")))


@pytest.fixture(scope="module")
def sources() -> RankingSources:
    _, scores = asyncio.run(judged(*SOURCES))  # one prioritize run on fr-1..fr-4, offline
    return RankingSources(MemoryStore([*SOURCES, LATE]), scores, WORLD)


@pytest.fixture
def plane(sources: RankingSources) -> Iterator[Plane]:
    reader = catalog.FakeReader()
    reader.request_rows += CATALOG_EXTRA
    fake_plane = Plane()
    app.dependency_overrides[get_catalog_reader] = lambda: reader
    app.dependency_overrides[get_ranking_sources] = lambda: sources
    app.dependency_overrides[get_triage_reader] = triage.FakeReader
    app.dependency_overrides[get_triage_rules] = lambda: RULES
    app.dependency_overrides[get_now] = lambda: triage.NOW
    app.dependency_overrides[get_story_rows] = FakeStories
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(fake_plane)
    yield fake_plane
    app.dependency_overrides.clear()


def get(path: str, status: int = 200, **params: Any) -> Any:
    response = TestClient(app).get(path, params=params)
    assert response.status_code == status, response.text
    return response.json()


def url(ref: str) -> str:
    return work_item_url(ref, get_settings())


# ── A feature ───────────────────────────────────────────────────────────────────────────────────────


def test_a_request_is_its_row_in_the_list_with_its_neighbours(plane: Plane) -> None:
    body = get("/requests/1")
    listed = next(f for f in get("/requests") if f["id"] == 1)

    assert {k: body[k] for k in listed} == listed  # the list's fields, unchanged
    assert body["theme"] == {"id": 1, "label": "Export PDF du Gantt"}
    assert body["backlog_match"] == {"id": "w-7", "ref": "CAD-7", "url": url("CAD-7")}
    assert body["generated_by"]["prompts"] == ["write_requests"]


def test_a_feature_says_which_bug_reports_it_sets_aside_and_the_line_they_stayed_below(plane: Plane) -> None:
    """TU.8: one account's bug reports inside a feature theme stay with its request, unranked; the page says
    so with the counts and the PO's threshold (`triage.bug_request_min_accounts`)."""
    assert get("/requests/1")["bugs_aside"] is None  # none in its evidence
    assert get("/requests/2")["bugs_aside"] is None  # a bug request: its reports are what it is

    app.dependency_overrides[get_triage_rules] = lambda: RULES.model_copy(
        update={"bug_request_min_accounts": 3}
    )
    reader = catalog.FakeReader()
    reader.request_rows[0] = catalog.request_row(
        1, 1, status="matched", backlog_match=catalog.CAD_7, bug_reports=3, bug_accounts=1
    )
    app.dependency_overrides[get_catalog_reader] = lambda: reader

    body = get("/requests/1")
    assert body["bugs_aside"] == {"reports": 3, "accounts": 1, "min_accounts": 3}
    assert (body["bug_reports"], body["bug_accounts"]) == (3, 1)


def test_a_ranked_feature_carries_its_item_as_the_ranking_shows_it(plane: Plane) -> None:
    ranking = get("/prioritize")
    body = get("/requests/1")

    assert body["priority"]["state"] == "ranked"
    assert body["priority"]["item"] == ranking["items"][0]  # one source: the page agrees with Priorisation
    assert (body["priority"]["out_of"], body["priority"]["lens"]) == (3, None)
    assert body["priority"]["item"]["rank"] == 1


def test_a_lens_ranks_the_request_as_priorisation_does_and_an_unknown_one_is_a_422(plane: Plane) -> None:
    lens = WORLD.strategy.lenses[0].id
    ranked = get("/prioritize", lens=lens)["items"]
    item = get("/requests/3", lens=lens)["priority"]["item"]
    assert item == next(i for i in ranked if i["request_id"] == 3)
    get("/requests/3", 422, lens="nope")


def test_a_feature_with_no_rank_says_why(plane: Plane) -> None:
    assert get("/requests/6")["priority"] == {"state": "unranked", "reason": "not_assessed"}
    assert get("/requests/5")["priority"] == {"state": "unranked", "reason": "no_evidence"}


def test_a_request_in_no_theme_has_a_null_theme_and_a_new_need_no_match(plane: Plane) -> None:
    body = get("/requests/3")
    assert (body["theme"], body["theme_id"], body["backlog_match"]) == (None, None, None)
    assert body["priority"]["state"] == "ranked"  # a residual need is ranked like any feature


def test_an_unknown_request_is_a_404(plane: Plane) -> None:
    assert "request 404 does not exist" in get("/requests/404", 404)["detail"]


# ── A bug: a severity, never a rank (signal #9) ─────────────────────────────────────────────────────


def test_a_bug_carries_its_triage_and_never_a_rank(plane: Plane) -> None:
    body = get("/requests/2")
    listed = next(b for b in get("/triage") if b["request_id"] == 2)

    assert (body["kind"], body["priority"]["state"]) == ("bug", "triaged")
    assert "item" not in body["priority"] and "rank" not in str(body["priority"])
    triaged = body["priority"]["triage"]
    assert (triaged["request_id"], triaged["theme_id"], triaged["severity"]) == (2, 2, "S1")
    same = ("severity", "blocking", "large", "accounts", "reports", "suspicious_excluded", "trend")
    assert {k: triaged[k] for k in same} == {k: listed[k] for k in same}  # the facts `/triage` shows


# ── Its stories ─────────────────────────────────────────────────────────────────────────────────────


def test_its_stories_come_newest_first_with_the_work_item_a_pushed_one_became(plane: Plane) -> None:
    stories = get("/requests/1")["stories"]

    assert stories == [
        {"story_id": 3, "title": "Story 3", "status": "draft", "plane": None},
        {
            "story_id": 1,
            "title": "Story 1",
            "status": "pushed",
            "plane": {"id": "w-31", "ref": "CAD-31", "url": url("CAD-31")},
        },
    ]


def test_without_plane_a_pushed_story_keeps_its_id_and_the_page_still_answers(plane: Plane) -> None:
    plane.down = True
    pushed = get("/requests/1")["stories"][1]
    assert pushed["plane"] == {"id": "w-31", "ref": None, "url": None}


def test_a_request_with_no_pushed_story_never_waits_on_plane(plane: Plane) -> None:
    assert [s["status"] for s in get("/requests/3")["stories"]] == ["rejected"]
    assert plane.reads == 0


# ── Pure ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_request_the_ranking_does_not_list_has_no_evidence_to_rank() -> None:
    empty = Ranking.model_validate(
        {
            "run_id": None,
            "scored_at": None,
            "lens": None,
            "capacity": 20,
            "default_capacity": 20,
            "frameworks": {"value_effort": None, "moscow": []},
            "items": [],
            "excluded": [],
            "unscored": [{"request_id": 9, "title": "t", "reason": "no_scorable_evidence"}],
        }
    )
    assert feature_priority(empty, 9).model_dump() == {"state": "unranked", "reason": "no_scorable_evidence"}
    assert feature_priority(empty, 10).model_dump() == {"state": "unranked", "reason": "no_evidence"}


# ── The shared builder: the page and René's chat read one request the same way (TU.4 lane A1) ─────────


def test_the_builder_the_chat_uses_gives_the_route_s_output_exactly(
    plane: Plane, sources: RankingSources
) -> None:
    """`get_object("request:N")` reads `build_request_detail`; the route is a thin wrapper over it."""
    reader = catalog.FakeReader()
    reader.request_rows += CATALOG_EXTRA
    readers = RequestSources(
        catalog=reader,
        ranking=partial(current_ranking, sources),
        reports=triage.FakeReader(),
        thresholds=RULES,
        stories=FakeStories(),
        cache=SnapshotCache(plane),
        settings=get_settings(),
    )
    lens = WORLD.strategy.lenses[0].id
    for request_id, with_lens in [(1, None), (2, None), (3, lens), (5, None), (6, None)]:
        built = asyncio.run(build_request_detail(readers, request_id, with_lens, triage.NOW))
        assert built is not None
        params = {"lens": with_lens} if with_lens else {}
        assert built.model_dump(mode="json") == get(f"/requests/{request_id}", **params), request_id
    assert asyncio.run(build_request_detail(readers, 404, None, triage.NOW)) is None
    with pytest.raises(ValueError, match="unknown lens"):
        asyncio.run(build_request_detail(readers, 1, "nope", triage.NOW))
