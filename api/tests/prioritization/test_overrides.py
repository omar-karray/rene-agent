"""The PO's overrides through the change log (TV.1 V3): the `reprioritize` operation (pure), the changes
service applying, undoing and proposing it on the in-memory store, the plan reading what it wrote, René's
proposal with its code-computed moves, and the v2 routes.

The plan's requests (`tests/prioritization/test_ranking.py`): REQ-1 SMS, REQ-2 EXPORT, REQ-3 LABELS, REQ-4
(only a flagged need), REQ-5 a bug. The change log's fake holds the same ids.
"""

import asyncio
from collections.abc import Iterator
from dataclasses import dataclass, replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.changes.ops.reprioritize import OPERATION as REPRIORITIZE
from app.changes.ops.reprioritize import ReprioritizeArgs, override_line
from app.changes.routes import get_changes
from app.changes.service import Changes, Decision, UndoRefused
from app.domain.changes import (
    Inverse,
    Keep,
    OperationRefused,
    SetPriority,
    Target,
    TargetNotFound,
    undo_refusal,
    write_json,
    write_of,
)
from app.main import app
from app.prioritization import ranking
from app.prioritization.context import PrioritizationContext
from app.prioritization.graphs.runner import run_prioritization
from app.prioritization.overrides.model import Override
from app.prioritization.overrides.service import NotAFeature, Overrides
from app.prioritization.overrides.store import waiting_of
from app.prioritization.routes import get_prioritization_context
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_batch_runner,
    get_prioritize_runner,
    get_reset_runner,
)
from tests.analysis.support.fakes import StoredRequest
from tests.changes.support.fakes import AXIS, MemoryChangeStore, Tables
from tests.changes.support.ops import request as request_state
from tests.changes.support.ops import world
from tests.prioritization.support.ranking import setup

THREAD = "chat-priorites"
REQ34 = Target("request", 34)
MASSIVE = Override(impact_level="massive", effort_points=2)


# ── The operation, pure ─────────────────────────────────────────────────────────────────────────────


def test_an_override_writes_the_po_row_and_the_keep_mark_and_its_inverse_writes_the_previous_state() -> None:
    change = REPRIORITIZE.change(ReprioritizeArgs(request=34, override=MASSIVE), world())
    assert change.writes == (SetPriority(34, MASSIVE), Keep(REQ34))
    assert change.targets == ["REQ-34"]
    assert change.before["REQ-34"] == {"title": "Export PDF du Gantt", "override": Override().model_dump()}
    assert change.after["REQ-34"]["override"] == MASSIVE.model_dump()
    assert change.inverse is not None
    inverse = Inverse.of(change.inverse)
    assert inverse.writes == (SetPriority(34, Override()),)

    applied = world(
        req_34=request_state(34, "Export PDF du Gantt", (1, 2), 12).model_copy(update={"override": MASSIVE})
    )
    assert undo_refusal(inverse, False, applied) is None  # the request holds what the entry set
    later = MASSIVE.model_copy(update={"moscow": "must"})
    changed = world(
        req_34=request_state(34, "Export PDF du Gantt", (1, 2), 12).model_copy(update={"override": later})
    )
    assert undo_refusal(inverse, False, changed) == "changed_since"  # undo newest first
    assert undo_refusal(inverse, False, world(req_34=None)) == "target_gone"


def test_a_bug_an_unknown_request_and_the_current_state_are_refused() -> None:
    bug = request_state(34, "Plantage", (1,), 12)
    bug = bug.model_copy(update={"row": bug.row.model_copy(update={"kind": "bug"})})
    with pytest.raises(OperationRefused) as refused:
        REPRIORITIZE.change(ReprioritizeArgs(request=34, override=MASSIVE), world(req_34=bug))
    assert refused.value.reason == "is_bug"
    with pytest.raises(TargetNotFound):
        REPRIORITIZE.change(ReprioritizeArgs(request=99, override=MASSIVE), world())
    with pytest.raises(OperationRefused) as same:
        REPRIORITIZE.change(ReprioritizeArgs(request=34, override=Override()), world())
    assert same.value.reason == "same_priority"


def test_a_history_line_shows_both_states_and_an_undo_tells_the_change_it_undid() -> None:
    change = REPRIORITIZE.change(ReprioritizeArgs(request=34, override=MASSIVE), world())
    line = REPRIORITIZE.detail(change.before, change.after, undo=False)
    assert (line.before, line.after) == ("", "Impact massive · Effort 2")
    assert (line.override_before, line.override_after) == (Override(), MASSIVE)
    assert line.subject is not None and line.subject.key == "REQ-34"
    undone = REPRIORITIZE.detail(change.after, change.before, undo=True)  # an undo logs after → before
    assert (undone.override_before, undone.override_after) == (Override(), MASSIVE)
    assert override_line(Override(moscow="wont", note="pas ce trimestre")) == "Won't"


def test_the_priority_write_reads_back_from_its_json() -> None:
    write = SetPriority(34, MASSIVE.model_copy(update={"note": "décidé en comité"}))
    assert write_of(write_json(write)) == write


def test_a_proposal_is_current_while_the_override_it_saw_holds() -> None:
    draft = REPRIORITIZE.proposal(ReprioritizeArgs(request=34, override=MASSIVE), world())
    assert draft.expected == {"REQ-34": {"priority": Override().model_dump()}}
    grown = request_state(34, "Export PDF du Gantt", (1, 2, 7), 12)  # a need joined: still current
    assert REPRIORITIZE.is_current(draft.expected, world(req_34=grown))
    overridden = grown.model_copy(update={"override": Override(moscow="could")})
    assert not REPRIORITIZE.is_current(draft.expected, world(req_34=overridden))
    assert not REPRIORITIZE.is_current(draft.expected, world(req_34=None))


def test_a_pin_is_part_of_the_override_and_the_same_pin_is_refused() -> None:
    pinned = Override(sprint="in")
    change = REPRIORITIZE.change(ReprioritizeArgs(request=34, override=pinned), world())
    assert change.writes == (SetPriority(34, pinned), Keep(REQ34))
    line = REPRIORITIZE.detail(change.before, change.after, undo=False)
    assert (line.before, line.after) == ("", "Prochain sprint")
    assert override_line(Override(moscow="must", sprint="out")) == "Must · Pas ce sprint"
    assert not pinned.empty and Override(sprint="out").model_dump(mode="json")["sprint"] == "out"

    held = world(
        req_34=request_state(34, "Export PDF du Gantt", (1, 2), 12).model_copy(update={"override": pinned})
    )
    with pytest.raises(OperationRefused) as same:
        REPRIORITIZE.change(ReprioritizeArgs(request=34, override=pinned), held)
    assert same.value.reason == "same_priority"
    unpinned = REPRIORITIZE.change(ReprioritizeArgs(request=34, override=Override()), held)
    assert unpinned.writes[0] == SetPriority(34, Override())  # « Retirer l'épingle »


def test_an_override_written_before_the_pin_still_loads_and_still_matches() -> None:
    """An override without a pin dumps as before the pin existed, so an older entry's `expect` and an older
    proposal's `expected` (JSON) still match the request's state, and an older row loads with no pin."""
    legacy = {"impact_level": None, "effort_points": None, "moscow": "must", "note": "comité"}
    assert Override.model_validate(legacy) == Override(moscow="must", note="comité")
    assert Override(moscow="must", note="comité").model_dump(mode="json") == legacy
    inverse = Inverse.of(
        {
            "operation": "reprioritize",
            "expect": [{"ref": "REQ-34", "exists": True, "facts": {"priority": legacy}}],
            "writes": [{"op": "priority", "request": 34, "override": Override().model_dump(mode="json")}],
        }
    )
    held = request_state(34, "Export PDF du Gantt", (1, 2), 12).model_copy(
        update={"override": Override.model_validate(legacy)}
    )
    assert undo_refusal(inverse, False, world(req_34=held)) is None
    assert REPRIORITIZE.is_current({"REQ-34": {"priority": legacy}}, world(req_34=held))


def test_waiting_proposals_are_read_per_request_newest_first() -> None:
    assert waiting_of([(4, ["REQ-3"]), (9, ["REQ-3"]), (6, ["REQ-2"]), (7, ["TH-1"])]) == {2: 6, 3: 9}


# ── Through the changes service, on the plan's requests ─────────────────────────────────────────────


@dataclass
class LoggedOverrides:
    """The plan's `OverrideStore` over the change log's fake: what the operation wrote is what the plan reads,
    as the SQL store reads the PO rows and the waiting proposals the changes service wrote."""

    tables: Tables

    async def current(self) -> dict[int, Override]:
        return {r: o for r, o in self.tables.overrides.items() if not o.empty}

    async def waiting(self) -> dict[int, int]:
        rows = [
            (p.id, p.targets)
            for p in self.tables.proposals.values()
            if p.operation == "reprioritize" and p.status == "waiting"
        ]
        return waiting_of(rows)


def change_log() -> MemoryChangeStore:
    """REQ-1..REQ-4 features, REQ-5 a bug, as the change log reads them."""
    memory = MemoryChangeStore(threads=[THREAD])
    for rid, kind, title in (
        (1, "feature", "Rappels par SMS"),
        (2, "feature", "Export comptable"),
        (3, "feature", "Étiquettes de chantier"),
        (4, "feature", "Thème personnalisé"),
        (5, "bug", "Plantage à l'export"),
    ):
        memory.tables.requests.rows.append(StoredRequest(rid, kind, title, f"{title}.", list(AXIS), None, 1))
    return memory


def wired() -> tuple[PrioritizationContext, Changes, Overrides, MemoryChangeStore]:
    memory = change_log()
    context = replace(setup(), overrides=LoggedOverrides(memory.tables))
    changes = Changes(memory)
    return context, changes, Overrides(changes, context), memory


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def test_the_screen_applies_an_override_the_plan_reads_it_and_annuler_puts_it_back() -> None:
    context, _, overrides, memory = wired()
    run(run_prioritization(context))

    entry = run(overrides.apply(3, MASSIVE))
    assert (entry.actor, entry.via, entry.key, entry.before, entry.after) == (
        "po",
        "screen",
        "REQ-3",
        Override(),
        MASSIVE,
    )
    assert memory.tables.overrides[3] == MASSIVE
    assert (
        next(r for r in memory.tables.requests.rows if r.id == 3).po_kept_at is not None
    )  # a reset keeps it
    assert [(e.type, e.data["operation"]) for e in memory.events] == [("change.applied", "reprioritize")]
    plan = run(ranking.plan_view(context))
    labels = next(f for f in plan.features if f.request_id == 3)
    assert labels.override == MASSIVE and labels.effort.source == "po"

    undone = run(overrides.undo(entry.id))
    assert (undone.undoes_id, undone.before, undone.after) == (entry.id, MASSIVE, Override())
    assert run(context.overrides.current()) == {}
    history = run(overrides.history(3))
    assert [h.id for h in history] == [undone.id, entry.id]
    assert history[1].undone_by == undone.id and not history[1].undo.possible


def test_undo_is_newest_first_and_a_bug_is_not_a_feature() -> None:
    _context, _, overrides, _ = wired()
    first = run(overrides.apply(2, Override(moscow="must")))
    run(overrides.apply(2, Override(moscow="must", effort_points=3)))
    with pytest.raises(UndoRefused) as refused:
        run(overrides.undo(first.id))
    assert refused.value.reason == "changed_since"
    with pytest.raises(NotAFeature):
        run(overrides.apply(5, MASSIVE))
    with pytest.raises(NotAFeature):
        run(overrides.apply(99, MASSIVE))
    with pytest.raises(OperationRefused):
        run(overrides.apply(2, Override(moscow="must", effort_points=3)))  # already the state


def test_a_reset_keeps_the_override_of_the_request_it_kept_unless_it_forgets_the_pos_decisions() -> None:
    _, _, overrides, memory = wired()
    run(overrides.apply(2, Override(moscow="must")))
    memory.reset()
    assert memory.tables.overrides == {2: Override(moscow="must")}
    assert [r.id for r in memory.tables.requests.rows] == [2]  # the others were René's, the reset clears them
    memory.reset(forget_po=True)
    assert memory.tables.overrides == {}


def test_rene_proposes_with_the_moves_code_computed_and_only_the_pos_decision_applies_it() -> None:
    context, changes, overrides, memory = wired()
    run(run_prioritization(context))

    proposal = run(overrides.propose(3, MASSIVE, "Trois chantiers le réclament", thread_id=THREAD))
    assert (proposal.status, proposal.key, proposal.title) == ("waiting", "REQ-3", "Étiquettes de chantier")
    assert proposal.before == Override()
    assert proposal.after == MASSIVE.model_copy(update={"note": "Trois chantiers le réclament"})
    assert [(m.request_id, m.before_position, m.after_position) for m in proposal.moves] == [
        (3, 3, 2),
        (2, 2, 3),
    ]
    assert (proposal.cut_line_before, proposal.cut_line_after) == (2, 3)
    assert memory.tables.overrides == {}  # nothing applied before the PO decides
    assert next(
        f for f in run(ranking.plan_view(context)).features if f.request_id == 3
    ).waiting_proposal_id == (proposal.id)
    again = run(overrides.propose(3, MASSIVE, "Trois chantiers le réclament", thread_id=THREAD))
    assert again.id == proposal.id  # the same proposal waiting is not written twice

    decided = run(changes.decide(proposal.id, Decision(action="apply")))
    assert decided.status == "applied" and decided.annex is not None
    assert memory.tables.overrides[3] == proposal.after
    history = run(overrides.history(3))
    assert (history[0].actor, history[0].via, history[0].proposal_id) == ("rene", "chat", proposal.id)
    assert run(context.overrides.waiting()) == {}


def test_the_screen_pins_a_feature_the_plan_moves_its_line_and_annuler_unpins_it() -> None:
    context, _, overrides, memory = wired()
    run(run_prioritization(context))
    before = run(ranking.plan_view(context))
    assert [(f.request_id, f.next_sprint) for f in before.features] == [(1, True), (2, True), (3, False)]

    entry = run(overrides.apply(3, Override(sprint="in", note="promis au client")))
    pinned = run(ranking.plan_view(context))
    assert [(f.request_id, f.next_sprint) for f in pinned.features] == [(3, True), (1, True), (2, False)]
    assert pinned.features[0].override == Override(sprint="in", note="promis au client")
    assert memory.tables.overrides[3].sprint == "in"

    run(overrides.undo(entry.id))
    assert [f.request_id for f in run(ranking.plan_view(context)).features] == [1, 2, 3]


def test_rene_proposes_a_pin_with_its_moves() -> None:
    context, _, overrides, _ = wired()
    run(run_prioritization(context))
    proposal = run(overrides.propose(3, Override(sprint="in"), "Promis à un client", thread_id=THREAD))

    assert proposal.after == Override(sprint="in", note="Promis à un client")
    assert {m.request_id: m.crossed for m in proposal.moves if m.crossed} == {
        3: "into_next_sprint",
        2: "out_of_next_sprint",
    }


def test_a_proposal_goes_stale_when_the_po_overrides_first() -> None:
    _context, changes, overrides, _ = wired()
    proposal = run(overrides.propose(2, Override(moscow="must"), "Le comité l'a demandé", thread_id=THREAD))
    run(overrides.apply(2, Override(moscow="could")))
    assert run(changes.decide(proposal.id, Decision(action="apply"))).status == "stale"
    with pytest.raises(NotAFeature):
        run(overrides.propose(5, Override(moscow="must"), "Urgent"))


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def client() -> Iterator[tuple[TestClient, PrioritizationContext, MemoryChangeStore]]:
    context, changes, _, memory = wired()
    runner = GraphRunner("prioritize")
    app.dependency_overrides[get_prioritization_context] = lambda: context
    app.dependency_overrides[get_changes] = lambda: changes
    app.dependency_overrides[get_prioritize_runner] = lambda: runner
    app.dependency_overrides[get_analysis_runner] = lambda: GraphRunner("analyze")
    app.dependency_overrides[get_reset_runner] = lambda: GraphRunner("reset")
    app.dependency_overrides[get_batch_runner] = lambda: GraphRunner("draft_stories")
    with TestClient(app) as test_client:  # one event loop for the request and the background run
        yield test_client, context, memory
    app.dependency_overrides.clear()


class BusyRunner(GraphRunner):
    busy = True  # type: ignore[assignment]  # a run that is still going


def test_a_run_is_refused_while_a_story_batch_drafts(
    client: tuple[TestClient, PrioritizationContext, MemoryChangeStore],
) -> None:
    test, _, _ = client
    app.dependency_overrides[get_batch_runner] = lambda: BusyRunner("draft_stories")
    refused = test.post("/prioritize/run")
    assert refused.status_code == 409 and "batch" in refused.json()["detail"]


def wait_for_the_run(test: TestClient) -> None:
    for _ in range(200):
        if not test.get("/prioritize/run").json()["running"]:
            return
        asyncio.run(asyncio.sleep(0.01))
    raise AssertionError("the run did not end")


def test_the_routes_answer_the_plan_a_run_the_what_if_and_an_explanation(
    client: tuple[TestClient, PrioritizationContext, MemoryChangeStore],
) -> None:
    test, _context, _ = client
    assert test.get("/prioritize").json()["features"] == []
    assert test.post("/prioritize/explain/1").status_code == 409  # not judged yet

    started = test.post("/prioritize/run")
    assert started.status_code == 202 and started.json() == {"run_id": 1}
    wait_for_the_run(test)
    assert test.get("/prioritize/run").json() == {"run_id": 1, "running": False}

    plan = test.get("/prioritize").json()
    assert [f["key"] for f in plan["features"]] == ["REQ-1", "REQ-2", "REQ-3"]
    assert test.get("/prioritize", params={"lens": "nope"}).status_code == 422
    assert test.get("/prioritize", params={"horizon_sprints": 13}).status_code == 422
    assert test.get("/prioritize", params={"horizon_sprints": 1}).json()["horizon"]["feature_points"] == 32

    body = {"changes": [{"request_id": 3, "impact_level": "massive", "effort_points": 2}]}
    moves = test.post("/prioritize/preview", json=body).json()["moves"]
    assert [m["key"] for m in moves] == ["REQ-3", "REQ-2"]

    explained = test.post("/prioritize/explain/3")
    assert explained.status_code == 200, explained.text
    assert explained.json()["text"] and explained.json()["stale"] is False
    assert test.post("/prioritize/explain/999").status_code == 404
    assert test.post("/prioritize/explain/5").status_code == 422  # a bug


def test_overrides_go_through_the_change_log_routes(
    client: tuple[TestClient, PrioritizationContext, MemoryChangeStore],
) -> None:
    test, _, memory = client
    bug = {"operation": "reprioritize", "request": 5, "override": {"moscow": "must"}}
    assert test.post("/changes/preview", json=bug).json()["refused"] == "is_bug"
    refused = test.post("/changes", json=bug)
    assert refused.status_code == 409 and refused.json()["detail"]["reason"] == "is_bug"

    body = {"operation": "reprioritize", "request": 2, "override": {"moscow": "must", "note": "comité"}}
    applied = test.post("/changes", json=body)
    assert applied.status_code == 201, applied.text
    assert applied.json()["detail"]["override_after"]["moscow"] == "must"
    assert memory.tables.overrides[2] == Override(moscow="must", note="comité")
    history = test.get("/changes", params={"target": "REQ-2"}).json()
    assert [h["operation"] for h in history] == ["reprioritize"]
    assert test.post(f"/changes/{applied.json()['id']}/undo").status_code == 201
    assert memory.tables.overrides[2] == Override()
