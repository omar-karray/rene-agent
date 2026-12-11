"""The `changes` graph and the PO's endpoints (ADR-063), offline: the in-memory store and LangGraph's memory
checkpointer. A proposal pauses at `await_decision`; only the decision endpoint resumes it; a second decision
answers the first; renames on screen, undo and history through the API."""

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from app.changes.graph import GRAPH, ChangesContext, NotWaiting, open_review, resume_review, thread_of
from app.changes.routes import get_changes, get_changes_context
from app.changes.service import Changes, Decision
from app.domain.changes import Naming, Target
from app.main import app
from tests.changes.support.fakes import MemoryChangeStore

REQ = Target("request", 34)
TH = Target("theme", 12)
THREAD = "chat-abc"


class World:
    def __init__(self) -> None:
        self.store = MemoryChangeStore(
            {REQ: Naming("Export PDF du Gantt"), TH: Naming("Exports et impressions")}, threads=[THREAD]
        )
        self.changes = Changes(self.store)
        self.context = ChangesContext(changes=self.changes, checkpointer=InMemorySaver())

    async def propose(self, title: str = "Export PDF et PNG") -> int:
        view = await self.changes.propose_rename(REQ, title, thread_id=THREAD)
        await open_review(self.context, view.id)
        return view.id


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def rename(target: str, title: str) -> dict[str, str]:
    """The page's rename: `POST /changes` like every operation (the alias routes are gone, owner
    2026-12-10)."""
    return {"operation": "rename", "target": target, "title": title}


@pytest.fixture
def world() -> Iterator[World]:
    w = World()
    app.dependency_overrides[get_changes] = lambda: w.changes
    app.dependency_overrides[get_changes_context] = lambda: w.context
    yield w
    app.dependency_overrides.pop(get_changes, None)
    app.dependency_overrides.pop(get_changes_context, None)


def test_the_graph_is_propose_interrupt_apply() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert edges == {
        ("__start__", "load_proposal"),
        ("load_proposal", "await_decision"),
        ("await_decision", "apply_decision"),
        ("apply_decision", "__end__"),
    }


def test_a_proposal_waits_at_the_interrupt_with_its_card(world: World) -> None:
    async def scenario() -> Any:
        proposal_id = await world.propose()
        graph = GRAPH.copy(update={"checkpointer": world.context.checkpointer})
        return proposal_id, await graph.aget_state({"configurable": {"thread_id": thread_of(proposal_id)}})

    proposal_id, snapshot = run(scenario())
    (waiting,) = snapshot.interrupts
    assert waiting.value["id"] == proposal_id and waiting.value["after"] == "Export PDF et PNG"
    assert snapshot.next == ("await_decision",)
    assert world.store.naming(REQ).own is None  # nothing applied while it waits


def test_opening_twice_leaves_the_paused_graph(world: World) -> None:
    async def scenario() -> None:
        proposal_id = await world.propose()
        await open_review(world.context, proposal_id)
        view = await resume_review(world.context, proposal_id, Decision(action="apply"))
        assert view.status == "applied"

    run(scenario())
    assert len(world.store.entries) == 1


def test_the_decision_endpoint_applies_once(world: World) -> None:
    proposal_id = run(world.propose())
    client = TestClient(app)
    assert client.get(f"/proposals/{proposal_id}").json()["status"] == "waiting"
    first = client.post(f"/proposals/{proposal_id}/decision", json={"action": "apply"})
    again = client.post(f"/proposals/{proposal_id}/decision", json={"action": "reject"})
    assert first.status_code == again.status_code == 200
    assert first.json() == again.json()
    assert first.json()["status"] == "applied" and first.json()["applied"] == "Export PDF et PNG"
    (entry,) = world.store.entries
    assert (entry.actor, entry.via, entry.proposal_id) == ("rene", "chat", proposal_id)


def test_an_edited_decision_and_its_refusals(world: World) -> None:
    proposal_id = run(world.propose())
    client = TestClient(app)
    assert client.post(f"/proposals/{proposal_id}/decision", json={"action": "edit"}).status_code == 422
    unchanged = {"action": "edit", "title": "Export PDF du Gantt"}
    assert client.post(f"/proposals/{proposal_id}/decision", json=unchanged).status_code == 422
    assert client.post("/proposals/99/decision", json={"action": "apply"}).status_code == 404
    # « Plus tard » / « Sans suite » on a card that takes no such choice: refused under the same prefix as
    # the preview and the apply routes, so the card tells it by its prefix, never by its words
    chosen = client.post(f"/proposals/{proposal_id}/decision", json={"action": "apply", "choice": "later"})
    assert chosen.status_code == 422 and chosen.json()["detail"].startswith("choice: ")
    edited = client.post(
        f"/proposals/{proposal_id}/decision", json={"action": "edit", "title": "Exports PDF"}
    )
    assert edited.json()["applied"] == "Exports PDF"
    assert world.store.naming(REQ).own == "Exports PDF"


def test_a_rejected_proposal_writes_nothing(world: World) -> None:
    proposal_id = run(world.propose())
    body = TestClient(app).post(f"/proposals/{proposal_id}/decision", json={"action": "reject"}).json()
    assert body["status"] == "rejected"
    assert world.store.entries == [] and world.store.naming(REQ).own is None


def test_a_stale_proposal_is_not_applied(world: World) -> None:
    """The target changed by another card René wrote: « périmée », never applied."""
    proposal_id = run(world.propose())
    other = run(world.propose("Exports du Gantt"))
    client = TestClient(app)
    assert client.post(f"/proposals/{other}/decision", json={"action": "apply"}).json()["status"] == "applied"
    body = client.post(f"/proposals/{proposal_id}/decision", json={"action": "apply"}).json()
    assert body["status"] == "stale"
    assert world.store.naming(REQ).own == "Exports du Gantt"


def test_a_card_the_po_did_on_a_page_closes_done_and_refuses_a_decision(world: World) -> None:
    """ADR-117 (5): the page renames the card's request (her own title): the card closes « déjà fait par
    vous », not « périmée », in the page's transaction, and can no longer be applied."""
    proposal_id = run(world.propose())
    client = TestClient(app)
    assert client.post("/changes", json=rename("REQ-34", "Renommée sur la page")).status_code == 201
    assert client.get(f"/proposals/{proposal_id}").json()["status"] == "done"
    refused = client.post(f"/proposals/{proposal_id}/decision", json={"action": "apply"})
    assert refused.status_code == 409 and refused.json()["detail"]["reason"] == "done"
    assert world.store.naming(REQ).own == "Renommée sur la page"
    assert len(world.store.entries) == 1  # the page's own change, nothing from the card
    (decided,) = [e for e in world.store.events if e.type == "proposal.decided"]
    assert decided.data["status"] == "done" and decided.data["via"] == "screen" and decided.actor == "po"
    assert decided.thread_id is None  # a page: every conversation of the PO's hears it


def test_a_decision_on_the_card_is_heard_in_its_conversation(world: World) -> None:
    """L7.1: `proposal.decided` and `change.applied` name the conversation whose card the PO pressed."""
    proposal_id = run(world.propose())
    TestClient(app).post(f"/proposals/{proposal_id}/decision", json={"action": "apply"})
    heard = {e.type: e for e in world.store.events}
    assert heard["change.applied"].thread_id == heard["proposal.decided"].thread_id == THREAD
    assert heard["proposal.decided"].data == {
        "status": "applied",
        "operation": "rename",
        "proposal_id": proposal_id,
        "via": "chat",
        "entry_id": world.store.entries[0].id,
    }


def test_a_waiting_proposal_with_no_paused_graph_is_a_conflict(world: World) -> None:
    async def scenario() -> None:
        view = await world.changes.propose_rename(REQ, "Sans graphe", thread_id=THREAD)  # never opened
        with pytest.raises(NotWaiting):
            await resume_review(world.context, view.id, Decision(action="apply"))

    run(scenario())
    assert world.store.entries == []


def test_rename_undo_and_history_through_the_api(world: World) -> None:
    client = TestClient(app)
    renamed = client.post("/changes", json=rename("TH-12", "  Exports  "))
    assert renamed.status_code == 201
    entry = renamed.json()
    assert (entry["actor"], entry["via"], entry["before"], entry["after"]) == (
        "po",
        "screen",
        "Exports et impressions",
        "Exports",
    )
    assert client.post("/changes", json=rename("TH-12", "Exports")).status_code == 422
    assert client.post("/changes", json=rename("TH-99", "x")).status_code == 404
    assert client.post("/changes", json=rename("REQ-34", "x" * 301)).status_code == 422
    history = client.get("/changes", params={"target": "TH-12"}).json()
    assert [h["id"] for h in history] == [entry["id"]] and history[0]["undo"]["possible"]
    undone = client.post(f"/changes/{entry['id']}/undo", json={"via": "chat"})
    assert undone.status_code == 201 and undone.json()["via"] == "chat"
    assert world.store.naming(TH).own is None
    twice = client.post(f"/changes/{entry['id']}/undo")
    assert (twice.status_code, twice.json()["detail"]) == (409, "already_undone")
    assert client.post("/changes/99/undo").status_code == 404
    assert client.get("/changes", params={"target": "theme:12"}).status_code == 422
