"""PlaneClient (T3.1) against responses recorded from the running Plane v1.5.1 (tests/fixtures/plane)."""

import json
from typing import Any

import httpx
import pytest
import respx

from app.connectors.plane import (
    MAX_RATE_LIMIT_WAIT_S,
    NewWorkItem,
    PlaneClient,
    PlaneConflict,
    PlaneError,
)
from tests.support import paths

pytestmark = pytest.mark.anyio

FIXTURES = paths.FIXTURES / "plane"
BASE = "http://plane.test"
WS = f"{BASE}/api/v1/workspaces/cadenza"
PID = "cf24222c-7621-4ac8-a78c-b8d17f758286"
ITEM = "43176742-5ef7-48be-bf11-521d4c01b3e1"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class Waits:
    """Records the waits instead of sleeping."""

    def __init__(self) -> None:
        self.seconds: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.seconds.append(seconds)


def client(waits: Waits | None = None, now: float = 1_000.0) -> PlaneClient:
    return PlaneClient(BASE, "test-key", "cadenza", sleep=waits or Waits(), clock=lambda: now)


@respx.mock
async def test_reads_projects_states_and_labels_with_the_api_key() -> None:
    projects = respx.get(f"{WS}/projects/").respond(json=fixture("projects"))
    respx.get(f"{WS}/projects/{PID}/states/").respond(json=fixture("states"))
    respx.get(f"{WS}/projects/{PID}/labels/").respond(json=fixture("labels"))
    async with client() as plane:
        assert [(p.identifier, p.intake_view) for p in await plane.projects()] == [("SPIKE", True)]
        assert [s.group for s in await plane.states(PID)] == [
            "backlog", "unstarted", "started", "completed", "cancelled"
        ]  # fmt: skip
        assert await plane.labels(PID) == []
    assert projects.calls[0].request.headers["X-API-Key"] == "test-key"


@respx.mock
async def test_lists_follow_the_cursor_until_the_last_page() -> None:
    first, last = fixture("work_items_page"), fixture("work_items_page")  # first page says more follow
    last |= {"next_page_results": False, "results": last["results"][:1]}
    route = respx.get(f"{WS}/projects/{PID}/work-items/").mock(
        side_effect=[httpx.Response(200, json=first), httpx.Response(200, json=last)]
    )
    async with client() as plane:
        items = await plane.work_items(PID)

    assert [i.sequence_id for i in items] == [7, 5, 7]
    assert "cursor" not in route.calls[0].request.url.params
    assert route.calls[1].request.url.params["cursor"] == first["next_cursor"]


@respx.mock
async def test_find_by_external_id_returns_the_item_or_none() -> None:
    route = respx.get(f"{WS}/projects/{PID}/work-items/")
    route.side_effect = [
        httpx.Response(200, json=fixture("work_item_lookup")),
        httpx.Response(404, json=fixture("not_found")),
    ]
    async with client() as plane:
        found = await plane.find_work_item(PID, "po-copilot", "spike-135109")
        missing = await plane.find_work_item(PID, "po-copilot", "nope-000")

    assert found is not None and (found.id, found.external_id) == (ITEM, "spike-135109")
    assert missing is None
    assert route.calls[0].request.url.params["external_source"] == "po-copilot"


@respx.mock
async def test_duplicate_external_id_is_a_conflict_carrying_the_existing_id() -> None:
    route = respx.post(f"{WS}/projects/{PID}/work-items/").respond(409, json=fixture("work_item_conflict"))
    item = NewWorkItem(name="Export Gantt en PDF", external_source="po-copilot", external_id="spike-135109")
    async with client() as plane:
        with pytest.raises(PlaneConflict) as raised:
            await plane.create_work_item(PID, item)

    assert raised.value.existing_id == ITEM
    sent = json.loads(route.calls[0].request.content)
    assert sent == {
        "name": "Export Gantt en PDF",
        "description_html": "<p></p>",  # Plane refuses a blank description
        "priority": "none",
        "labels": [],
        "external_source": "po-copilot",
        "external_id": "spike-135109",
    }  # no null fields: Plane would store them


@respx.mock
async def test_intake_item_gets_its_external_id_on_its_work_item() -> None:
    created = fixture("intake_page")["results"][0]
    detail = created["issue_detail"] | {"external_source": "seed", "external_id": "FB-0042"}
    post = respx.post(f"{WS}/projects/{PID}/intake-issues/").respond(201, json=created)
    patch = respx.patch(f"{WS}/projects/{PID}/work-items/{created['issue']}/").respond(json=detail)
    async with client() as plane:
        intake = await plane.create_intake_item(
            PID, "L'app ne notifie plus", "<p>texte</p>", external_source="seed", external_id="FB-0042"
        )

    assert json.loads(post.calls[0].request.content) == {
        "issue": {"name": "L'app ne notifie plus", "description_html": "<p>texte</p>"}
    }
    assert json.loads(patch.calls[0].request.content) == {"external_source": "seed", "external_id": "FB-0042"}
    assert intake.issue_detail.external_id == "FB-0042"


@respx.mock
async def test_reads_intake_and_comments() -> None:
    respx.get(f"{WS}/projects/{PID}/intake-issues/").respond(
        json=fixture("intake_page") | {"next_page_results": False}
    )
    respx.get(f"{WS}/projects/{PID}/work-items/{ITEM}/comments/").respond(json=fixture("comments_page"))
    async with client() as plane:
        intake = await plane.intake_items(PID)
        comments = await plane.comments(PID, ITEM)

    assert [i.status for i in intake] == [-2, -2]  # pending triage
    assert intake[0].issue_detail.description_stripped == ""
    assert [c.issue for c in comments] == [ITEM]
    assert comments[0].comment_html.startswith("<p>")


@respx.mock
async def test_comment_sends_only_the_fields_given() -> None:
    created = fixture("comments_page")["results"][0]
    route = respx.post(f"{WS}/projects/{PID}/work-items/{ITEM}/comments/").respond(201, json=created)
    async with client() as plane:
        await plane.create_comment(PID, ITEM, "<p>+1</p>")
        await plane.create_comment(PID, ITEM, "<p>+1</p>", external_source="seed", external_id="FB-0101")

    assert json.loads(route.calls[0].request.content) == {"comment_html": "<p>+1</p>"}
    assert json.loads(route.calls[1].request.content)["external_id"] == "FB-0101"


# ── rate limit and failures ─────────────────────────────────────────────────────────────────────────


def limited(**headers: str) -> httpx.Response:
    return httpx.Response(429, json={"detail": "Request was throttled."}, headers=headers)


@respx.mock
async def test_rate_limit_waits_for_the_window_reset_then_retries() -> None:
    waits = Waits()
    respx.get(f"{WS}/projects/").mock(
        side_effect=[limited(**{"X-RateLimit-Reset": "1012"}), httpx.Response(200, json=fixture("projects"))]
    )
    async with client(waits, now=1_000.0) as plane:
        assert len(await plane.projects()) == 1
    assert waits.seconds == [12.0]


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Retry-After": "7", "X-RateLimit-Reset": "1050"}, 7.0),  # Retry-After wins
        ({"X-RateLimit-Reset": "999"}, 1.0),  # a reset already passed still waits a little
        ({"X-RateLimit-Reset": "5000"}, MAX_RATE_LIMIT_WAIT_S),  # never longer than Plane's window
        ({}, MAX_RATE_LIMIT_WAIT_S),
    ],
)
@respx.mock
async def test_rate_limit_wait_is_bounded(headers: dict[str, str], expected: float) -> None:
    waits = Waits()
    respx.get(f"{WS}/projects/").mock(
        side_effect=[limited(**headers), httpx.Response(200, json=fixture("projects"))]
    )
    async with client(waits, now=1_000.0) as plane:
        await plane.projects()
    assert waits.seconds == [expected]


@respx.mock
async def test_still_limited_after_the_retries_is_an_error() -> None:
    waits = Waits()
    respx.get(f"{WS}/projects/").mock(return_value=limited(**{"Retry-After": "1"}))
    async with client(waits) as plane:
        with pytest.raises(PlaneError) as raised:
            await plane.projects()
    assert (raised.value.status, len(waits.seconds)) == (429, 2)


@respx.mock
async def test_unreachable_plane_is_a_plane_error_without_httpx_leaking() -> None:
    respx.get(f"{WS}/projects/").mock(side_effect=httpx.ConnectError("refused"))
    async with client() as plane:
        with pytest.raises(PlaneError, match="ConnectError") as raised:
            await plane.projects()
    assert raised.value.status == 0


@respx.mock
async def test_a_refused_call_carries_planes_reason() -> None:
    respx.post(f"{WS}/projects/{PID}/work-items/").respond(400, json={"name": ["This field is required."]})
    async with client() as plane:
        with pytest.raises(PlaneError, match=r"HTTP 400: .*This field is required") as raised:
            await plane.create_work_item(PID, NewWorkItem(name=""))
    assert raised.value.status == 400


def test_a_blank_description_becomes_planes_empty_paragraph() -> None:
    assert NewWorkItem(name="Mode sombre", description_html="").description_html == "<p></p>"


@respx.mock
async def test_delete_work_item_answers_whether_it_existed() -> None:
    """G1's e2e takes back the stories an earlier run pushed: Plane answers 204, or 404 for a missing item."""
    route = respx.delete(f"{WS}/projects/{PID}/work-items/{ITEM}/").mock(
        side_effect=[httpx.Response(204), httpx.Response(404, json=fixture("not_found"))]
    )
    async with client() as plane:
        assert await plane.delete_work_item(PID, ITEM) is True
        assert await plane.delete_work_item(PID, ITEM) is False
    assert route.call_count == 2


@respx.mock
async def test_delete_comment_answers_whether_it_existed() -> None:
    """The fresh start deletes the comments under a seed item that are not the seed's."""
    comment = fixture("comments_page")["results"][0]
    route = respx.delete(f"{WS}/projects/{PID}/work-items/{ITEM}/comments/{comment['id']}/").mock(
        side_effect=[httpx.Response(204), httpx.Response(404, json=fixture("not_found"))]
    )
    async with client() as plane:
        assert await plane.delete_comment(PID, ITEM, comment["id"]) is True
        assert await plane.delete_comment(PID, ITEM, comment["id"]) is False
    assert route.call_count == 2


@respx.mock
async def test_delete_intake_item_is_addressed_by_its_work_items_id() -> None:
    """Plane v1.5.1 routes `intake-issues/<issue_id>/`: the ticket's work item, not the intake row's id."""
    ticket = fixture("intake_page")["results"][0]
    by_issue = respx.delete(f"{WS}/projects/{PID}/intake-issues/{ticket['issue']}/").respond(204)
    by_row = respx.delete(f"{WS}/projects/{PID}/intake-issues/{ticket['id']}/").respond(404)
    async with client() as plane:
        assert await plane.delete_intake_item(PID, ticket["issue"]) is True
    assert by_issue.called and not by_row.called
