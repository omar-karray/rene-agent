"""`/stories` on stories v2 (TV.1 S2): draft, list, read, decide and retry a push over HTTP, on the graph's
offline fakes (`tests/stories/test_graph.py`). The paths and the fields the web reads are v1's; v2 adds fields
(`push_error`, `plane_preview`, `problem`, …) and `POST /stories/{id}/push`."""

import asyncio
from collections.abc import Iterator, Sequence
from typing import Any, ClassVar

import httpx
import pytest
from fastapi.testclient import TestClient

from app.assistant.tools.live import StoriesDrafts
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import BacklogSnapshot, PlaneItem, PlaneUnavailable, SnapshotCache
from app.core.links import work_item_url
from app.core.llm import LLMRouter
from app.core.settings import get_settings
from app.main import app
from app.stories.basis.model import BacklogLink, StoryInput
from app.stories.drafting.draft import Drafted
from app.stories.review.critic import PROMPT as CRITIC_PROMPT
from app.stories.routes import get_stories_context
from tests.stories.support.graph import (
    PROBLEMS,
    QUOTE_11,
    STATEMENT_11,
    STATEMENT_12,
    StandInDrafter,
    World,
    answer,
    need,
    passing,
    request,
)
from tests.stories.support.review import critique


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


def draft(client: TestClient, request_id: int = 7) -> dict[str, Any]:
    response = client.post("/stories/draft", json={"request_id": request_id})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_a_draft_answers_201_and_waits_for_the_po(client: TestClient, world: World) -> None:
    body = draft(client)

    assert (body["status"], body["waiting"], body["story_id"], body["push_error"]) == ("draft", True, 1, None)
    assert body["story"]["evidence_ids"] == ["12", "11"]
    assert world.plane.items == []  # hard rule 4

    stored = client.get("/stories/1").json()
    assert (stored["status"], stored["waiting"], stored["request_id"]) == ("draft", True, 7)
    assert stored["problem"] == {"index": 1, "of": 2, "text": PROBLEMS[0]}
    assert (stored["ranking_run_id"], stored["rank"]) == (21, 2)


def test_a_story_shows_the_needs_it_cites_their_accounts_and_codes_counts(
    client: TestClient, world: World
) -> None:
    world.basis.accounts = {11: ("ACC-03", "Atelier Morvan"), 12: ("ACC-03", "Atelier Morvan")}
    draft(client)
    body = client.get("/stories/1").json()

    assert [(n["feedback_key"], n["statement"], n["channel"], n["account_name"]) for n in body["needs"]] == [
        ("FB-12", STATEMENT_12, "email", "Atelier Morvan"),
        ("FB-11", STATEMENT_11, "email", "Atelier Morvan"),
    ]  # in the order the story cites them
    assert body["needs"][1]["quotes"] == [QUOTE_11]
    assert body["counts"] == {
        "feedback": 2,
        "accounts": 1,
        "segments": {"smb": 1},
    }  # one account, counted once
    assert (body["new_since_draft"], body["new_feedback_ids"]) == (0, [])


def test_a_waiting_story_counts_the_retours_its_request_gained_since_the_draft(
    client: TestClient, world: World
) -> None:
    draft(client)
    gained = request(needs=(*request().needs, need(13, "Un nouveau besoin", "Un nouveau retour client.")))
    world.basis.requests[7] = gained
    body = client.get("/stories/1").json()
    assert (body["new_since_draft"], body["new_feedback_ids"]) == (1, [13])

    client.post("/stories/1/resume", json={"action": "approve"})
    assert client.get("/stories/1").json()["new_since_draft"] is None  # sent: Plane is the record


def test_a_waiting_story_shows_exactly_what_plane_will_receive(client: TestClient, world: World) -> None:
    draft(client)
    preview = client.get("/stories/1").json()["plane_preview"]

    assert preview["name"] == "Exporter le Gantt complet en PDF"
    assert (preview["labels"], preview["priority"], preview["parent_ref"]) == (
        ["rené", "gantt"],
        "high",
        None,
    )
    assert preview["external_id"] == "story-1" and QUOTE_11 not in preview["description_html"]
    assert world.plane.items == []  # a preview writes nothing

    client.post("/stories/1/resume", json={"action": "approve"})
    [created] = world.plane.created
    assert created.description_html == preview["description_html"] and created.priority == "high"
    assert client.get("/stories/1").json()["plane_preview"] is None  # decided: no preview


def test_a_matched_request_previews_and_pushes_its_parent(world: World, backlog: Backlog) -> None:
    world.basis.requests[7] = request(backlog=BacklogLink(work_item_id="wi-backlog-7", ref="CAD-7"))
    world.category = None  # no plan yet: priority none
    app.dependency_overrides[get_stories_context] = world.context
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(backlog)
    with TestClient(app) as client:
        draft(client)
        preview = client.get("/stories/1").json()["plane_preview"]
        client.post("/stories/1/resume", json={"action": "approve"})
    app.dependency_overrides.clear()

    assert (preview["parent_ref"], preview["priority"]) == ("CAD-7", "none")
    assert world.plane.created[0].parent == "wi-backlog-7"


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

    again = client.post("/stories/1/resume", json={"action": "set_aside"})
    assert again.status_code == 409
    assert len(world.plane.created) == 1


def test_a_failed_push_answers_approved_with_its_error_and_the_retry_pushes_once(
    client: TestClient, world: World
) -> None:
    world.plane.fail_next = 1
    draft(client)
    failed = client.post("/stories/1/resume", json={"action": "approve"})

    assert failed.status_code == 200
    body = failed.json()
    assert (body["status"], body["waiting"], body["plane_ref"]) == ("approved", False, None)
    assert "502" in body["push_error"]
    [row] = client.get("/stories", params={"status": "approved"}).json()
    assert row["push_error"] == body["push_error"]  # « Validée, envoi à reprendre »
    assert client.get("/stories/1").json()["push_error"] == body["push_error"]
    assert client.post("/stories/1/resume", json={"action": "approve"}).status_code == 409

    retried = client.post("/stories/1/push")
    assert retried.status_code == 200
    assert (retried.json()["status"], retried.json()["plane_ref"], retried.json()["push_error"]) == (
        "pushed",
        "CAD-31",
        None,
    )
    assert len(world.plane.created) == 1
    assert client.post("/stories/1/push").status_code == 409  # nothing left to retry
    assert client.post("/stories/404/push").status_code == 404


def test_a_retry_is_never_an_approval(client: TestClient, world: World) -> None:
    draft(client)
    assert client.post("/stories/1/push").status_code == 409  # waiting for the PO: rule 4
    assert world.plane.items == []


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


def test_edits_come_with_approve_or_edit_only(client: TestClient) -> None:
    story = draft(client)["story"]
    assert client.post("/stories/1/resume", json={"action": "set_aside", "story": story}).status_code == 422
    assert client.post("/stories/1/resume", json={"action": "take_back", "points": 8}).status_code == 422
    assert client.post("/stories/1/resume", json={"action": "edit"}).status_code == 422


def test_an_edit_saves_the_pos_words_and_the_story_waits_again(client: TestClient, world: World) -> None:
    story = draft(client)["story"]
    body = client.post(
        "/stories/1/resume", json={"action": "edit", "story": {**story, "title": "Le Gantt en A3"}}
    )

    assert body.status_code == 200, body.text
    assert (body.json()["status"], body.json()["waiting"]) == ("draft", True)
    stored = client.get("/stories/1").json()
    assert (stored["story"]["title"], stored["waiting"]) == ("Le Gantt en A3", True)
    assert stored["plane_preview"]["name"] == "Le Gantt en A3"  # what an approval would now send
    assert world.plane.items == []


def test_another_draft_beside_the_waiting_one(client: TestClient) -> None:
    draft(client)
    assert draft(client)["story_id"] == 1  # handed back
    another = client.post("/stories/draft", json={"request_id": 7, "another": True})
    assert another.status_code == 201 and another.json()["story_id"] == 2
    assert [r["story_id"] for r in client.get("/stories", params={"request_id": 7}).json()] == [2, 1]


def test_delete_and_restore_a_draft(client: TestClient, world: World) -> None:
    draft(client)
    deleted = client.delete("/stories/1")
    assert deleted.status_code == 200 and deleted.json()["deleted_at"] is not None
    assert client.get("/stories").json() == []
    stored = client.get("/stories/1").json()  # read by id, marked: it waits for nothing
    assert (stored["waiting"], stored["plane_preview"], stored["request_id"]) == (False, None, 7)
    assert stored["deleted_at"] is not None
    assert client.post("/stories/1/resume", json={"action": "approve"}).status_code == 409

    restored = client.post("/stories/1/restore")
    assert restored.status_code == 200 and restored.json()["deleted_at"] is None
    assert [(r["story_id"], r["waiting"]) for r in client.get("/stories").json()] == [(1, True)]
    assert world.plane.items == []


def test_a_sent_story_is_refused_deletion_with_the_reason(client: TestClient) -> None:
    draft(client)
    client.post("/stories/1/resume", json={"action": "approve"})
    refused = client.delete("/stories/1")
    assert refused.status_code == 409 and "Plane" in refused.json()["detail"]
    assert client.delete("/stories/404").status_code == 404
    assert client.post("/stories/404/restore").status_code == 404


def test_a_deleted_story_without_its_request_reads_sans_demande(client: TestClient, world: World) -> None:
    draft(client)
    client.delete("/stories/1")
    world.store.request_gone(7)

    stored = client.get("/stories/1")
    assert stored.status_code == 200 and stored.json()["request_id"] is None
    assert client.post("/stories/1/restore").status_code == 409


def test_regenerate_then_set_aside(client: TestClient, world: World) -> None:
    draft(client)
    again = client.post("/stories/1/resume", json={"action": "regenerate"}).json()
    assert (again["status"], again["waiting"]) == ("draft", True)
    assert again["story"]["title"] == "Exporter le planning Gantt en PDF"
    assert again["generated_by"]["run_id"] == 2  # the new text's run

    aside = client.post("/stories/1/resume", json={"action": "set_aside"}).json()
    assert (aside["status"], aside["waiting"]) == ("set_aside", False)
    assert aside["generated_by"]["run_id"] == 2  # setting it aside wrote no text
    assert world.plane.items == [] and world.exports.files == {}


def test_unknown_story_or_request_is_a_404(client: TestClient) -> None:
    assert client.get("/stories/404").status_code == 404
    assert client.post("/stories/404/resume", json={"action": "approve"}).status_code == 404
    assert client.post("/stories/draft", json={"request_id": 99}).status_code == 404


def test_a_bug_request_is_a_422(client: TestClient, world: World) -> None:
    world.basis.requests[2] = request(2, kind="bug")
    response = client.post("/stories/draft", json={"request_id": 2})
    assert response.status_code == 422 and "bug" in response.json()["detail"]


def test_a_request_of_flagged_needs_only_is_a_422(client: TestClient, world: World) -> None:
    flagged = request(3).needs[0]  # the injection, flagged: never shown to the model (hard rule 11)
    world.basis.requests[3] = request(3, needs=(flagged,))
    response = client.post("/stories/draft", json={"request_id": 3})
    assert response.status_code == 422


def test_a_draft_carries_the_verdict_and_the_estimate(client: TestClient) -> None:
    body = draft(client)
    assert (body["invest"]["passed"], body["invest"]["prompt"]) == (True, CRITIC_PROMPT.ref)
    assert body["estimate"]["points"] == 5
    stored = client.get("/stories/1").json()
    assert (stored["invest"], stored["estimate"]) == (body["invest"], body["estimate"])


def test_a_failed_step_shows_why_and_the_story_still_waits(client: TestClient, world: World) -> None:
    bad = critique(testable={"level": "ko", "reason": "Un critère ne se vérifie pas.", "fix": None})
    world.model.messages = iter([answer(), bad, bad])  # then no answer left for the estimate
    body = draft(client)

    assert body["waiting"] is True
    assert body["invest"] is None and body["invest_failure"].startswith("LLMOutputError")
    assert body["estimate"] is None and body["estimate_failure"].startswith("LLMUnavailable")


def test_the_story_list_newest_first_with_a_status_filter(client: TestClient, world: World) -> None:
    world.basis.requests[8] = request(8)
    draft(client)
    draft(client, 8)
    client.post("/stories/1/resume", json={"action": "approve"})

    rows = client.get("/stories").json()
    assert [(r["story_id"], r["status"], r["waiting"]) for r in rows] == [
        (2, "draft", True),
        (1, "pushed", False),
    ]
    assert {"story_id", "request_id", "title", "status", "waiting", "points", "invest_passed"} <= set(rows[0])
    assert rows[0]["drafted_at"] is not None and rows[0]["split_suggested"] is False
    assert [r["story_id"] for r in client.get("/stories", params={"status": "pushed"}).json()] == [1]
    assert [r["story_id"] for r in client.get("/stories", params={"request_id": 8}).json()] == [2]
    assert client.get("/stories", params={"request_id": 404}).json() == []
    assert client.get("/stories", params={"status": "done"}).status_code == 422


def test_the_list_names_a_sent_storys_work_item_and_its_request(
    client: TestClient, world: World, backlog: Backlog
) -> None:
    world.store.request_titles[7] = "Export PDF du Gantt complet"
    draft(client)
    [waiting] = client.get("/stories").json()
    assert (waiting["request_title"], waiting["plane_ref"]) == ("Export PDF du Gantt complet", None)
    assert backlog.reads == 0  # nothing sent: the list never waits on Plane

    client.post("/stories/1/resume", json={"action": "approve"})
    [sent] = client.get("/stories").json()
    assert (sent["plane_issue_id"], sent["plane_ref"]) == ("wi-1", "CAD-31")
    backlog.down = True
    assert client.get("/stories").json()[0]["plane_ref"] is None  # Plane unreadable: the id only


def test_a_pushed_story_names_its_work_item_and_links_it(client: TestClient, backlog: Backlog) -> None:
    draft(client)
    assert client.get("/stories/1").json()["plane_url"] is None
    assert backlog.reads == 0  # a story not pushed never waits on Plane

    client.post("/stories/1/resume", json={"action": "approve"})
    body = client.get("/stories/1").json()
    assert (body["plane_issue_id"], body["plane_ref"], body["plane_url"]) == (
        "wi-1",
        "CAD-31",
        work_item_url("CAD-31", get_settings()),
    )
    backlog.down = True
    assert client.get("/stories/1").json()["plane_ref"] is None  # Plane unreadable: the id, no link


# ── One draft per request, from the page and from René at once (D7) ────────────────────────────────


class GatedDrafter(StandInDrafter):
    """Holds every draft until the test opens the gate, so the second ask arrives while the first runs."""

    gate: ClassVar[asyncio.Event | None] = None
    calls: ClassVar[list[int]] = []

    async def draft(self, router: LLMRouter, story_input: StoryInput) -> Drafted:
        GatedDrafter.calls.append(story_input.request_id)
        assert GatedDrafter.gate is not None
        await GatedDrafter.gate.wait()
        return await super().draft(router, story_input)


def test_the_page_and_rene_asking_at_once_make_one_draft(world: World) -> None:
    world.drafter = GatedDrafter()
    GatedDrafter.calls = []
    app.dependency_overrides[get_stories_context] = world.context
    steps: list[str] = []

    async def on_step(node: str) -> None:
        steps.append(node)

    async def both() -> Sequence[Any]:
        GatedDrafter.gate = asyncio.Event()
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as http:
            page = asyncio.create_task(http.post("/stories/draft", json={"request_id": 7}))
            rene = asyncio.create_task(StoriesDrafts(world.context()).draft(7, on_step))
            await asyncio.sleep(0.05)  # both have asked; the first draft is held at the gate
            GatedDrafter.gate.set()
            return await asyncio.gather(page, rene)

    try:
        response, card = asyncio.run(both())
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    assert response.json()["story_id"] == card.story_id == 1
    assert list(world.store.records) == [1] and GatedDrafter.calls == [7]  # one draft, one model draft call
