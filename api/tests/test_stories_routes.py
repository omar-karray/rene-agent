"""`/stories` (T6.4): draft, read, and the PO's decision over HTTP, on the graph's offline fakes."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.graphs.stories_store import FeatureForStory, FeatureNotFound
from app.main import app
from app.stories_routes import get_stories_context
from tests.test_stories_draft import answer
from tests.test_stories_graph import MemoryStore, World


class Missing(MemoryStore):
    async def request(self, feature_request_id: int) -> FeatureForStory:
        raise FeatureNotFound(f"feature request {feature_request_id} does not exist")


@pytest.fixture
def world() -> World:
    return World(answer(), answer(title="Exporter le planning Gantt en PDF"))


@pytest.fixture
def client(world: World) -> Iterator[TestClient]:
    app.dependency_overrides[get_stories_context] = world.context
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def draft(client: TestClient) -> dict[str, Any]:
    response = client.post("/stories/draft", json={"feature_request_id": 7})
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def test_a_draft_answers_201_and_waits_for_the_po(client: TestClient, world: World) -> None:
    body = draft(client)

    assert (body["status"], body["waiting"], body["story_id"]) == ("draft", True, 1)
    assert body["story"]["evidence_ids"] == ["12", "11"]
    assert world.plane.items == []  # hard rule 4

    stored = client.get("/stories/1").json()
    assert (stored["status"], stored["waiting"], stored["feature_request_id"]) == ("draft", True, 7)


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
    assert client.post("/stories/draft", json={"feature_request_id": 99}).status_code == 404


def test_a_bug_cluster_is_a_422(client: TestClient, world: World) -> None:
    world.store = MemoryStore(bugs=True)
    response = client.post("/stories/draft", json={"feature_request_id": 2})
    assert response.status_code == 422 and "triage" in response.json()["detail"]
