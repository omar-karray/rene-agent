"""`/bugs/sheets` (plan LB.2 to LB.4, ADR-123) over HTTP, on the graph's offline fakes
(`tests/bugs/support.py`): draft, read with code's facts and the preview, decide, retry a failed send,
delete and restore, and a sent bug's life read from the backlog mirror (fixed with the accounts to tell,
reopened)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import BacklogSnapshot, PlaneItem, PlaneUnavailable, SnapshotCache
from app.bugs.routes import get_bugs_context
from app.main import app
from tests.bugs.support import Lane, bug_request, facts, sheet_answer

FIXED_AT = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


class Mirror:
    """The backlog mirror from the fake Plane the sends write to; `done` marks its items fixed."""

    def __init__(self, lane: Lane) -> None:
        self.lane = lane
        self.done = False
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
                state="Done" if self.done else "Backlog",
                group="completed" if self.done else "backlog",
                external_source=w.external_source,
                external_id=w.external_id,
                completed_at=FIXED_AT if self.done else None,
            )
            for w in self.lane.plane.items
        )
        return BacklogSnapshot(project="CAD", items=tuple(items))


@pytest.fixture
def lane() -> Lane:
    return Lane(sheet_answer(), sheet_answer(title="Export PDF du Gantt : une page blanche au clic"))


@pytest.fixture
def mirror(lane: Lane) -> Mirror:
    return Mirror(lane)


@pytest.fixture
def client(lane: Lane, mirror: Mirror) -> Iterator[TestClient]:
    app.dependency_overrides[get_bugs_context] = lane.context
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(mirror)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def draft(client: TestClient, request_id: int = 34) -> dict[str, Any]:
    response = client.post("/bugs/sheets", json={"request_id": request_id})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_a_draft_answers_201_and_its_view_shows_the_facts_and_what_plane_would_receive(
    client: TestClient, lane: Lane
) -> None:
    sheet = draft(client)
    assert sheet["waiting"] and sheet["status"] == "draft"
    view = client.get(f"/bugs/sheets/{sheet['sheet_id']}").json()
    assert view["facts"]["severity"] == "S2" and view["facts"]["accounts"] == ["ACC-03", "ACC-07"]
    preview = view["preview"]
    assert preview["priority"] == "high" and preview["labels"] == ["Bug", "rené", "gantt"]
    assert preview["external_id"] == f"bug-{sheet['sheet_id']}"
    html = preview["description_html"]
    assert not [s["quote"] for s in sheet["sheet"]["steps"] if s["quote"] in html]  # no quote leaves René
    assert '<a href="http://rene.test/demandes?feedback=21">FB-21</a>' in html
    assert lane.plane.created == []
    listed = client.get("/bugs/sheets", params={"request_id": 34}).json()
    assert [(row["sheet_id"], row["waiting"]) for row in listed] == [(sheet["sheet_id"], True)]


def test_the_sheets_of_every_request_with_what_the_stories_list_shows(
    client: TestClient, lane: Lane, mirror: Mirror
) -> None:
    lane.basis.requests[35] = bug_request(35)
    lane.facts.known[35] = facts(request_id=35)
    first = draft(client)["sheet_id"]
    second = draft(client, 35)["sheet_id"]
    lane.store.po_severity[35] = "S1"
    assert mirror.reads == 0  # nothing sent: Plane is never read for the list

    rows = client.get("/bugs/sheets").json()
    assert [(r["sheet_id"], r["request_id"], r["waiting"]) for r in rows] == [
        (second, 35, True),
        (first, 34, True),
    ]
    newest = rows[0]
    assert (newest["severity"], newest["severity_po"], newest["accounts"]) == ("S2", "S1", 2)
    assert newest["drafted_at"] is not None and newest["plane_ref"] is None and newest["life"] is None

    client.post(f"/bugs/sheets/{first}/resume", json={"action": "approve"})
    sent = client.get("/bugs/sheets").json()[1]
    assert (sent["status"], sent["waiting"], sent["plane_ref"], sent["life"]["stage"]) == (
        "pushed",
        False,
        "CAD-31",
        "sent",
    )
    mirror.down = True  # Plane unreadable: the id, no reference, no life
    unread = client.get("/bugs/sheets").json()[1]
    assert (unread["plane_issue_id"], unread["plane_ref"], unread["life"]) == ("wi-1", None, None)


def test_the_draft_errors(client: TestClient) -> None:
    assert client.post("/bugs/sheets", json={"request_id": 404}).status_code == 404
    assert client.get("/bugs/sheets/999").status_code == 404


def test_a_feature_is_422() -> None:
    feature = Lane(requests=(bug_request(kind="feature"),), known=(facts(request_id=1),))
    app.dependency_overrides[get_bugs_context] = feature.context
    try:
        with TestClient(app) as test_client:
            assert test_client.post("/bugs/sheets", json={"request_id": 34}).status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_edit_regenerate_and_the_refused_edit(client: TestClient, lane: Lane) -> None:
    sheet = draft(client)
    sid = sheet["sheet_id"]
    words = {k: sheet["sheet"][k] for k in ("title", "impact", "expected", "actual", "module")}
    steps = sheet["sheet"]["steps"]
    edited = client.post(
        f"/bugs/sheets/{sid}/resume",
        json={"action": "edit", "sheet": words | {"title": "Le Gantt exporté est vide", "steps": steps}},
    )
    assert edited.status_code == 200 and edited.json()["sheet"]["title"] == "Le Gantt exporté est vide"

    rewritten = [steps[0] | {"quote": "le bouton ne marche pas du tout"}]
    refused = client.post(
        f"/bugs/sheets/{sid}/resume", json={"action": "edit", "sheet": words | {"steps": rewritten}}
    )
    assert refused.status_code == 422

    again = client.post(f"/bugs/sheets/{sid}/resume", json={"action": "regenerate"}).json()
    assert again["waiting"] and again["sheet"]["title"] == "Export PDF du Gantt : une page blanche au clic"
    assert lane.plane.created == []


def test_the_approval_sends_and_the_sent_bug_lives_in_the_mirror(
    client: TestClient, lane: Lane, mirror: Mirror
) -> None:
    sid = draft(client)["sheet_id"]
    sent = client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"}).json()
    assert (sent["status"], sent["priority"], sent["plane_ref"]) == ("pushed", "high", "CAD-31")
    assert client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"}).status_code == 409
    assert client.post("/bugs/sheets", json={"request_id": 34}).json()["plane_issue_id"] == "wi-1"  # 409

    view = client.get(f"/bugs/sheets/{sid}").json()
    assert (view["plane_ref"], view["preview"], view["life"]["stage"]) == ("CAD-31", None, "sent")
    assert view["life"]["accounts"] == []  # told once fixed

    mirror.done = True
    lane.facts.known[34] = facts(reported_at=(datetime(2026, 12, 10, tzinfo=UTC),))
    fixed = client.get(f"/bugs/sheets/{sid}").json()["life"]
    assert (fixed["stage"], fixed["accounts"]) == ("fixed", ["ACC-03", "ACC-07"])


def test_a_report_after_the_fix_reopens_the_bug(client: TestClient, lane: Lane, mirror: Mirror) -> None:
    sid = draft(client)["sheet_id"]
    client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"})
    mirror.done = True
    lane.facts.known[34] = facts(reported_at=(datetime(2026, 12, 12, tzinfo=UTC),))
    life = client.get(f"/bugs/sheets/{sid}").json()["life"]
    assert (life["stage"], life["new_reports"]) == ("reopened", 1)


def test_a_failed_send_answers_200_approved_and_the_retry_sends(client: TestClient, lane: Lane) -> None:
    lane.plane.fail_next = 1
    sid = draft(client)["sheet_id"]
    failed = client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"})
    assert failed.status_code == 200 and failed.json()["status"] == "approved"
    assert failed.json()["push_error"]
    retried = client.post(f"/bugs/sheets/{sid}/send")
    assert retried.status_code == 200 and retried.json()["status"] == "pushed"
    assert client.post(f"/bugs/sheets/{sid}/send").status_code == 409
    assert len(lane.plane.created) == 1


def test_delete_and_restore(client: TestClient, lane: Lane) -> None:
    sid = draft(client)["sheet_id"]
    deleted = client.delete(f"/bugs/sheets/{sid}").json()
    assert deleted["deleted_at"] is not None
    assert client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"}).status_code == 409
    assert client.post(f"/bugs/sheets/{sid}/restore").json()["deleted_at"] is None
    client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"})
    assert client.delete(f"/bugs/sheets/{sid}").status_code == 409  # sent: the team's now
    assert lane.told() == ["drafted", "deleted", "restored", "approved", "pushed"]


def test_set_aside_take_back_and_the_refused_moves(client: TestClient, lane: Lane) -> None:
    sid = draft(client)["sheet_id"]
    assert client.post(f"/bugs/sheets/{sid}/resume", json={"action": "reject"}).status_code == 422  # renamed
    aside = client.post(f"/bugs/sheets/{sid}/resume", json={"action": "set_aside"}).json()
    assert (aside["status"], aside["waiting"]) == ("set_aside", False)
    view = client.get(f"/bugs/sheets/{sid}").json()
    assert (view["status"], view["waiting"], view["preview"]) == ("set_aside", False, None)
    assert client.post(f"/bugs/sheets/{sid}/resume", json={"action": "approve"}).status_code == 409

    deleted = client.delete(f"/bugs/sheets/{sid}")  # a set-aside sheet is deleted, and comes back as it was
    assert deleted.status_code == 200 and deleted.json()["status"] == "set_aside"
    assert client.post(f"/bugs/sheets/{sid}/restore").json()["deleted_at"] is None

    back = client.post(f"/bugs/sheets/{sid}/resume", json={"action": "take_back"}).json()
    assert (back["status"], back["waiting"]) == ("draft", True)
    assert lane.told() == ["drafted", "set_aside", "deleted", "restored", "taken_back"]
    assert lane.plane.created == []


def test_a_set_aside_sheet_is_not_taken_back_while_another_holds_the_bug(client: TestClient) -> None:
    first = draft(client)["sheet_id"]
    client.post(f"/bugs/sheets/{first}/resume", json={"action": "set_aside"})
    second = draft(client)["sheet_id"]
    refused = client.post(f"/bugs/sheets/{first}/resume", json={"action": "take_back"})
    assert refused.status_code == 409
    assert f"sheet {second}" in refused.json()["detail"]
