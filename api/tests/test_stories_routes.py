"""`/stories` (T6.2 to T6.4): draft, list, read and decide over HTTP, on the graph's offline fakes."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog_routes import get_snapshot_cache
from app.backlog_snapshot import BacklogSnapshot, PlaneItem, PlaneUnavailable, SnapshotCache
from app.core.links import work_item_url
from app.core.settings import get_settings
from app.graphs.stories_store import RequestForStory, RequestNotFound
from app.main import app
from app.stories_routes import get_stories_context
from tests.test_stories_critic import critique
from tests.test_stories_draft import answer
from tests.test_stories_estimate import estimate_answer
from tests.test_stories_graph import REVISED, MemoryStore, World, passing


class Missing(MemoryStore):
    async def request(self, request_id: int) -> RequestForStory:
        raise RequestNotFound(f"request {request_id} does not exist")


@pytest.fixture
def world() -> World:
    return World(*passing(), *passing(title="Exporter le planning Gantt en PDF"))


class Backlog:
    """The backlog snapshot as Flux reads it, from the fake Plane the pushes write to; counts its reads."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.down = False
        self.reads = 0

    async def __call__(self) -> BacklogSnapshot:
        self.reads += 1
        if self.down:
            raise PlaneUnavailable("unreachable", "ConnectError")
        items = (
            PlaneItem(
                id=w.id,
                sequence_id=w.sequence_id,
                ref=f"CAD-{w.sequence_id}",
                title=w.name,
                state="",
                group="",
            )
            for w in self.world.plane.items
        )
        return BacklogSnapshot(project="CAD", items=tuple(items))


@pytest.fixture
def backlog(world: World) -> Backlog:
    return Backlog(world)


@pytest.fixture
def client(world: World, backlog: Backlog) -> Iterator[TestClient]:
    app.dependency_overrides[get_stories_context] = world.context
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(backlog)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def draft(client: TestClient) -> dict[str, Any]:
    response = client.post("/stories/draft", json={"request_id": 7})
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def test_a_draft_answers_201_and_waits_for_the_po(client: TestClient, world: World) -> None:
    body = draft(client)

    assert (body["status"], body["waiting"], body["story_id"]) == ("draft", True, 1)
    assert body["story"]["evidence_ids"] == ["12", "11"]
    assert world.plane.items == []  # hard rule 4

    stored = client.get("/stories/1").json()
    assert (stored["status"], stored["waiting"], stored["request_id"]) == ("draft", True, 7)


def test_approve_pushes_once_and_a_second_decision_is_a_conflict(client: TestClient, world: World) -> None:
    draft(client)
    approved = client.post("/stories/1/resume", json={"action": "approve"})

    assert approved.status_code == 200
    body = approved.json()
    assert (body["status"], body["plane_ref"], body["export_key"]) == (
        "pushed",
        "CAD-31",
        "exports/stories/story-1.md",
    )
    assert client.get("/stories/1").json()["waiting"] is False

    again = client.post("/stories/1/resume", json={"action": "reject"})
    assert again.status_code == 409
    assert len(world.plane.created) == 1


def test_the_pos_edits_are_pushed_with_the_drafted_evidence(client: TestClient, world: World) -> None:
    story = draft(client)["story"] | {"title": "Exporter tout le Gantt en PDF A3", "evidence_ids": ["99"]}
    body = client.post("/stories/1/resume", json={"action": "approve", "story": story}).json()

    assert body["story"]["title"] == "Exporter tout le Gantt en PDF A3"
    assert body["story"]["evidence_ids"] == ["12", "11"]
    assert world.plane.created[0].name == "Exporter tout le Gantt en PDF A3"


def test_an_unknown_persona_is_a_422_and_the_story_still_waits(client: TestClient, world: World) -> None:
    story = draft(client)["story"] | {"persona_id": "pdg"}
    refused = client.post("/stories/1/resume", json={"action": "approve", "story": story})

    assert refused.status_code == 422 and "unknown persona" in refused.json()["detail"]
    assert client.get("/stories/1").json()["waiting"] is True
    assert world.plane.items == []


def test_edits_come_with_approve_only(client: TestClient) -> None:
    story = draft(client)["story"]
    assert client.post("/stories/1/resume", json={"action": "reject", "story": story}).status_code == 422


def test_reject_and_regenerate(client: TestClient, world: World) -> None:
    draft(client)
    again = client.post("/stories/1/resume", json={"action": "regenerate"}).json()
    assert (again["status"], again["waiting"]) == ("draft", True)
    assert again["story"]["title"] == "Exporter le planning Gantt en PDF"

    rejected = client.post("/stories/1/resume", json={"action": "reject"}).json()
    assert (rejected["status"], rejected["waiting"]) == ("rejected", False)
    assert world.plane.items == [] and world.exports.files == {}


def test_unknown_story_or_request_is_a_404(client: TestClient, world: World) -> None:
    assert client.get("/stories/404").status_code == 404
    assert client.post("/stories/404/resume", json={"action": "approve"}).status_code == 404

    world.store = Missing()
    assert client.post("/stories/draft", json={"request_id": 99}).status_code == 404


def test_a_bug_cluster_is_a_422(client: TestClient, world: World) -> None:
    world.store = MemoryStore(bugs=True)
    response = client.post("/stories/draft", json={"request_id": 2})
    assert response.status_code == 422 and "triage" in response.json()["detail"]


# ── The INVEST verdict and the estimate (T6.2, T6.3): the fields the stories screen reads ────────────


def test_a_draft_carries_the_verdict_and_the_estimate(client: TestClient) -> None:
    body = draft(client)

    invest = body["invest"]
    assert set(invest) == {
        "passed",
        "revisions",
        "max_revisions",
        "stale",
        "prompt",
        "criteria",
        "revise_failure",
    }
    assert (invest["passed"], invest["revisions"], invest["max_revisions"], invest["stale"]) == (
        True,
        0,
        2,
        False,
    )
    assert [c["key"] for c in invest["criteria"]] == [
        "independent",
        "negotiable",
        "valuable",
        "estimable",
        "small",
        "testable",
    ]
    assert set(invest["criteria"][0]) == {"key", "level", "reason", "fix"}

    estimate = body["estimate"]
    assert set(estimate) == {
        "points",
        "scale",
        "rationale",
        "stale",
        "prompt",
        "references_shown",
        "comparisons",
        "drivers",
        "split_suggested",
        "split_threshold",
        "split",
    }
    assert (estimate["points"], estimate["scale"], estimate["split_threshold"]) == (
        5,
        [1, 2, 3, 5, 8, 13, 21],
        13,
    )
    assert set(estimate["references_shown"][0]) == {"reference_id", "title", "points", "similarity"}
    assert set(estimate["comparisons"][0]) == {"reference_id", "title", "points", "relation", "why"}
    assert set(estimate["drivers"][0]) == {"area", "why"}
    assert (body["invest_failure"], body["estimate_failure"]) == (None, None)

    stored = client.get("/stories/1").json()
    assert (stored["invest"], stored["estimate"]) == (invest, estimate)


def test_a_failed_step_shows_why_and_the_story_still_waits(client: TestClient, world: World) -> None:
    bad = critique(testable={"level": "ko", "reason": "Un critère ne se vérifie pas.", "fix": None})
    world.model.messages = iter([answer(), bad, bad])  # then no answer left for the estimate
    body = draft(client)

    assert body["waiting"] is True
    assert body["invest"] is None and body["invest_failure"].startswith("LLMOutputError")
    assert body["estimate"] is None and body["estimate_failure"].startswith("LLMUnavailable")
    stored = client.get("/stories/1").json()
    assert (stored["invest"], stored["estimate"]) == (None, None)
    assert (stored["invest_failure"], stored["estimate_failure"]) == (
        body["invest_failure"],
        body["estimate_failure"],
    )


def test_the_story_list_newest_first_with_a_status_filter(client: TestClient) -> None:
    draft(client)
    draft(client)
    client.post("/stories/1/resume", json={"action": "approve"})

    rows = client.get("/stories").json()
    assert [(r["story_id"], r["status"], r["waiting"]) for r in rows] == [
        (2, "draft", True),
        (1, "pushed", False),
    ]
    assert set(rows[0]) == {
        "story_id",
        "request_id",
        "title",
        "status",
        "waiting",
        "points",
        "invest_passed",
    }
    assert (rows[0]["points"], rows[0]["invest_passed"]) == (5, True)
    assert [r["story_id"] for r in client.get("/stories", params={"status": "pushed"}).json()] == [1]
    assert client.get("/stories", params={"status": "done"}).status_code == 422


def test_the_stories_of_one_request_and_none_for_an_unknown_one(client: TestClient) -> None:
    for request_id in (7, 8):
        assert client.post("/stories/draft", json={"request_id": request_id}).status_code == 201

    of_7 = client.get("/stories", params={"request_id": 7}).json()
    assert [(r["story_id"], r["request_id"]) for r in of_7] == [(1, 7)]
    both = client.get("/stories", params={"request_id": 8, "status": "draft"}).json()
    assert [r["story_id"] for r in both] == [2]
    assert client.get("/stories", params={"request_id": 404}).json() == []


# ── The work item a pushed story became (TU.3) ──────────────────────────────────────────────────────


def plane_fields(body: dict[str, Any]) -> tuple[Any, ...]:
    return body["plane_issue_id"], body["plane_ref"], body["plane_url"]


def test_a_pushed_story_names_its_work_item_and_links_it(client: TestClient, backlog: Backlog) -> None:
    draft(client)
    assert plane_fields(client.get("/stories/1").json()) == (None, None, None)
    assert backlog.reads == 0  # a story not pushed never waits on Plane

    approved = client.post("/stories/1/resume", json={"action": "approve"}).json()
    body = client.get("/stories/1").json()

    assert plane_fields(body) == ("wi-1", "CAD-31", work_item_url("CAD-31", get_settings()))
    assert body["plane_ref"] == approved["plane_ref"]  # reopened, it reads as the approve answered


def test_without_plane_a_pushed_story_keeps_its_id_and_no_link(client: TestClient, backlog: Backlog) -> None:
    draft(client)
    client.post("/stories/1/resume", json={"action": "approve"})
    backlog.down = True

    assert plane_fields(client.get("/stories/1").json()) == ("wi-1", None, None)


# ── Provenance: the « IA » chip on a story ──────────────────────────────────────────────────────────


def provenance(run_id: int, *prompts: str) -> dict[str, Any]:
    return {
        "provider": "local",
        "model": "gemma-test",
        "run_id": run_id,
        "at": "2026-12-03T09:00:00Z",  # the fake store's clock
        "prompts": list(prompts),
    }


def test_a_story_names_the_run_that_drafted_it_and_the_stored_prompt_refs(client: TestClient) -> None:
    body = draft(client)
    refs = (body["invest"]["prompt"], body["estimate"]["prompt"])
    assert refs[0].startswith("invest_critic v") and refs[1].startswith("estimate_story v")

    assert body["generated_by"] == provenance(1, "draft_story", *refs)
    assert client.get("/stories/1").json()["generated_by"] == body["generated_by"]


def test_approving_keeps_the_drafting_run_and_a_regenerate_takes_over(client: TestClient) -> None:
    draft(client)
    again = client.post("/stories/1/resume", json={"action": "regenerate"}).json()
    assert again["generated_by"]["run_id"] == 2  # the new text's run

    approved = client.post("/stories/1/resume", json={"action": "approve"}).json()
    assert approved["generated_by"]["run_id"] == 2  # run 3 approved and pushed: it wrote no text
    assert client.get("/stories/1").json()["generated_by"]["run_id"] == 2


def test_a_revised_story_credits_the_revise_prompt(client: TestClient, world: World) -> None:
    world.model.messages = iter(
        [answer(), critique(testable="ko"), answer(title=REVISED), critique(), estimate_answer(5)]
    )
    body = draft(client)
    assert body["invest"]["revisions"] == 1
    assert body["generated_by"]["prompts"] == [
        "draft_story",
        "revise_story",
        body["invest"]["prompt"],
        body["estimate"]["prompt"],
    ]


def test_a_failed_step_is_not_credited_and_no_run_means_no_provenance(
    client: TestClient, world: World
) -> None:
    bad = critique(testable={"level": "ko", "reason": "Un critère ne se vérifie pas.", "fix": None})
    world.model.messages = iter([answer(), bad, bad])  # no verdict, no estimate
    assert draft(client)["generated_by"]["prompts"] == ["draft_story"]

    world.store.runs.clear()  # the run log is gone: nothing is invented
    assert client.get("/stories/1").json()["generated_by"] is None
