"""`GET /requests/{id}` (TU.3): a request with its theme, its backlog match, its place in the plan or its
severity and its stories, offline on the fakes of the screens it shares its sources with (catalog, the v2
plan, triage, stories, backlog snapshot)."""

import asyncio
from collections.abc import Iterator
from functools import partial
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import BacklogSnapshot, PlaneUnavailable, SnapshotCache
from app.core.links import work_item_url
from app.core.settings import get_settings
from app.main import app
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.graphs.runner import run_prioritization
from app.prioritization.routes import get_prioritization_context
from app.prioritization.rules.triage import TriageRules
from app.prioritization.views import NotRanked
from app.screens.catalog import get_catalog_reader, get_now
from app.screens.requests import RequestSources, build_request_detail, feature_priority, get_story_rows
from app.screens.triage import get_triage_reader, get_triage_rules
from app.stories.store import Status, StoryRow
from tests.backlog.support.routes import item
from tests.prioritization.support.fakes import MemoryJudgmentStore, MemoryRunStore
from tests.prioritization.support.judging import ScriptedModel, context, need, report, request
from tests.screens.support import catalog, triage

# The catalog's requests: 1 a feature of theme 1 matched to CAD-7, 2 a bug of theme 2, 3 a feature in no
# theme; and two more the plan cannot place: 5 has no analysed evidence, 6 was saved after the run.
CATALOG_EXTRA = [catalog.request_row(5, None, evidence_count=0), catalog.request_row(6, None)]
GANTT = request(1, "Export PDF du Gantt", [need(1, 10, "A", "enterprise"), need(2, 11, "B", "mid")])
ANDROID = request(2, "Push Android", [], kind="bug")
JIRA = request(3, "Import Jira", [need(3, 12, "C", "smb")])
LATE = request(6, "Thème sombre", [need(4, 13, "D", "smb")])
REPORTS = {2: [report(20, "A", urgency=3), report(21, "C", "enterprise", urgency=3)]}
RULES = TriageRules(blocking_accounts=2, large_accounts=5)


def story(
    story_id: int, request: int, status: Status, plane_issue_id: str | None = None, *, po_title: bool = False
) -> StoryRow:
    return StoryRow(
        id=story_id,
        request_id=request,
        thread_id=f"t-{story_id}",
        title=f"Story {story_id}",
        status=status,
        points=None,
        invest_passed=None,
        plane_issue_id=plane_issue_id,
        title_by="po" if po_title else None,
    )


class FakeStories:
    def __init__(self) -> None:
        self.rows = [
            story(3, 1, "draft", po_title=True),
            story(2, 3, "set_aside"),
            story(1, 1, "pushed", "w-31"),
        ]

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
def plans() -> PrioritizationContext:
    """One v2 run on 1, 2 and 3, offline; then 6 arrives, not judged yet."""
    ctx = context(
        [GANTT, ANDROID, JIRA],
        ScriptedModel(),
        reports=REPORTS,
        judgments=MemoryJudgmentStore(),
        runs=MemoryRunStore(),
    )
    asyncio.run(run_prioritization(ctx))
    ctx.evidence.requests.append(LATE)  # type: ignore[attr-defined]  # the in-memory store
    return ctx


@pytest.fixture
def plane(plans: PrioritizationContext) -> Iterator[Plane]:
    reader = catalog.FakeReader()
    reader.request_rows += CATALOG_EXTRA
    fake_plane = Plane()
    app.dependency_overrides[get_catalog_reader] = lambda: reader
    app.dependency_overrides[get_prioritization_context] = lambda: plans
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


def test_a_planned_feature_carries_its_item_as_priorisation_shows_it(plane: Plane) -> None:
    plan = get("/prioritize")
    body = get("/requests/1")

    assert body["priority"]["state"] == "ranked"
    item = next(f for f in plan["features"] if f["request_id"] == 1)
    assert body["priority"]["item"] == item  # one source: the page agrees with Priorisation
    assert (body["priority"]["out_of"], body["priority"]["lens"]) == (len(plan["features"]), None)
    assert "bugs_aside" not in body  # v1's bug policy, gone with it (TV.1 W3)


def test_a_lens_places_the_request_as_priorisation_does_and_an_unknown_one_is_a_422(
    plane: Plane, plans: PrioritizationContext
) -> None:
    lens = plans.world.strategy.lenses[0].id
    planned = get("/prioritize", lens=lens)["features"]
    item = get("/requests/3", lens=lens)["priority"]["item"]
    assert item == next(i for i in planned if i["request_id"] == 3)
    get("/requests/3", 422, lens="nope")


def test_a_feature_outside_the_plan_says_why(plane: Plane) -> None:
    assert get("/requests/6")["priority"] == {"state": "unranked", "reason": "not_judged"}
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
    lane = next(b for b in get("/prioritize")["bugs"] if b["request_id"] == 2)
    assert body["priority"]["lane"] == lane  # its row in Priorisation's « Bugs » lane


def test_a_bug_reads_the_same_lane_under_any_lens(plane: Plane, plans: PrioritizationContext) -> None:
    lens = plans.world.strategy.lenses[0].id
    assert get("/requests/2", lens=lens)["priority"] == get("/requests/2")["priority"]


# ── Its stories ─────────────────────────────────────────────────────────────────────────────────────


def test_its_stories_come_newest_first_with_the_work_item_a_pushed_one_became(plane: Plane) -> None:
    """Each with who wrote its title (ADR-127 rule 5): « po » while the PO's edit stands, else René's
    draft."""
    stories = get("/requests/1")["stories"]

    assert stories == [
        {"story_id": 3, "title": "Story 3", "status": "draft", "plane": None, "title_by": "po"},
        {
            "story_id": 1,
            "title": "Story 1",
            "status": "pushed",
            "plane": {"id": "w-31", "ref": "CAD-31", "url": url("CAD-31")},
            "title_by": None,
        },
    ]


def test_without_plane_a_pushed_story_keeps_its_id_and_the_page_still_answers(plane: Plane) -> None:
    plane.down = True
    pushed = get("/requests/1")["stories"][1]
    assert pushed["plane"] == {"id": "w-31", "ref": None, "url": None}


def test_a_request_with_no_pushed_story_never_waits_on_plane(plane: Plane) -> None:
    assert [s["status"] for s in get("/requests/3")["stories"]] == ["set_aside"]
    assert plane.reads == 0


# ── Pure ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_request_the_plan_does_not_list_has_no_evidence_to_place(plans: PrioritizationContext) -> None:
    plan = asyncio.run(ranking.plan_view(plans, None))
    left = NotRanked(request_id=9, key="REQ-9", title="t", reason="no_scorable_evidence")
    empty = plan.model_copy(update={"features": [], "unscored": [left]})
    assert feature_priority(empty, 9).model_dump() == {"state": "unranked", "reason": "no_scorable_evidence"}
    assert feature_priority(empty, 10).model_dump() == {"state": "unranked", "reason": "no_evidence"}


# ── The shared builder: the page and René's chat read one request the same way (TU.4 lane A1) ─────────


def test_the_builder_the_chat_uses_gives_the_route_s_output_exactly(
    plane: Plane, plans: PrioritizationContext
) -> None:
    """`get_object("request:N")` reads `build_request_detail`; the route is a thin wrapper over it."""
    reader = catalog.FakeReader()
    reader.request_rows += CATALOG_EXTRA
    readers = RequestSources(
        catalog=reader,
        plan=partial(ranking.plan_view, plans),
        reports=triage.FakeReader(),
        thresholds=RULES,
        stories=FakeStories(),
        cache=SnapshotCache(plane),
        settings=get_settings(),
    )
    lens = plans.world.strategy.lenses[0].id
    for request_id, with_lens in [(1, None), (2, None), (3, lens), (5, None), (6, None)]:
        built = asyncio.run(build_request_detail(readers, request_id, with_lens, triage.NOW))
        assert built is not None
        params = {"lens": with_lens} if with_lens else {}
        assert built.model_dump(mode="json") == get(f"/requests/{request_id}", **params), request_id
    assert asyncio.run(build_request_detail(readers, 404, None, triage.NOW)) is None
    with pytest.raises(ValueError, match="lens"):
        asyncio.run(build_request_detail(readers, 1, "nope", triage.NOW))
