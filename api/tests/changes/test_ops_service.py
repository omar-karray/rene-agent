"""The PO's operations through the service (ADR-065) on the in-memory store: preview writes nothing, apply
writes and logs once, the survivor's centroid and evidence follow its needs, a refusal writes nothing, undo
puts a deleted request back with its id, a proposal goes stale, and a removed request's fate is read from the
log; then the same through the API's routes."""

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.changes.ops.place import PlaceArgs
from app.changes.routes import get_changes
from app.changes.service import Changes, Decision, UndoRefused
from app.domain.changes import OperationRefused, Target, TargetNotFound
from app.main import app
from tests.analysis.support.fakes import MemoryRequestStore, MemoryThemeStore, StoredRequest, StoredTheme
from tests.changes.support.fakes import MemoryChangeStore, open_need

REQ34, REQ35, REQ36 = Target("request", 34), Target("request", 35), Target("request", 36)
TH12, TH13 = Target("theme", 12), Target("theme", 13)
THREAD = "chat-ops"


def store() -> MemoryChangeStore:
    """REQ-34 (needs 1, 2) and REQ-35 (need 3) in TH-12, REQ-36 (need 4) in TH-13, an open need 5."""
    requests = MemoryRequestStore()
    requests.needs = [
        open_need(1, 101, [1.0, 0.0, 0.0], 34, "exporter le Gantt en PDF"),
        open_need(2, 102, [1.0, 0.0, 0.0], 34, "imprimer le Gantt"),
        open_need(3, 103, [0.0, 1.0, 0.0], 35, "exporter en PNG"),
        open_need(4, 104, [0.0, 0.0, 1.0], 36, "importer depuis Jira"),
        open_need(5, 105, [0.0, 1.0, 0.0], None, "exporter une image"),
    ]
    for id, title, vector in (
        (34, "Export PDF du Gantt", [1.0, 0.0, 0.0]),
        (35, "Export PNG", [0.0, 1.0, 0.0]),
        (36, "Import Jira", [0.0, 0.0, 1.0]),
    ):
        requests.rows.append(StoredRequest(id, "feature", title, f"Demande : {title}.", vector, None, 1))
    themes = MemoryThemeStore(requests)
    themes.rows = [
        StoredTheme(12, "Exports", "", [], [1.0, 0.0, 0.0], 1, 1),
        StoredTheme(13, "Imports", "", [], [0.0, 0.0, 1.0], 1, 1),
    ]
    themes.theme_of = {34: 12, 35: 12, 36: 13}
    themes.members = {(101, 12), (102, 12), (103, 12), (104, 13)}
    return MemoryChangeStore(threads=[THREAD], requests=requests, themes=themes)


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def ids(memory: MemoryChangeStore) -> list[int]:
    return [r.id for r in memory.tables.requests.rows]


def test_a_preview_says_what_would_change_and_writes_nothing() -> None:
    memory = store()
    preview = run(Changes(memory).preview(MergeArgs(absorbed=35, into=34)))
    assert preview.refused is None and preview.detail is not None
    assert preview.detail.subject and preview.detail.subject.title == "Export PNG"
    assert ids(memory) == [34, 35, 36] and memory.entries == []


def test_a_preview_names_the_refusal_and_its_reason() -> None:
    memory = store()
    memory.tables.stories[35] = 1
    preview = run(Changes(memory).preview(MergeArgs(absorbed=35, into=34)))
    assert (preview.refused, preview.detail) == ("has_story", None)
    assert preview.reason and "story" in preview.reason
    with pytest.raises(TargetNotFound):
        run(Changes(memory).preview(MoveArgs(request=99, theme=12)))


def test_a_merge_moves_the_needs_refreshes_the_survivor_and_logs_once() -> None:
    memory = store()
    view = run(Changes(memory).apply_now(MergeArgs(absorbed=35, into=34)))
    assert (view.operation, view.actor, view.via, view.target.key) == ("merge", "po", "screen", "REQ-34")
    assert ids(memory) == [34, 36]
    requests = memory.tables.requests
    assert requests.needs_of(34) == [1, 2, 3]
    assert {e.feedback_id for e in requests.evidence if e.request_id == 34} == {101, 102, 103}
    assert requests.row(34).centroid != [1.0, 0.0, 0.0]  # the mean of its three needs now
    assert requests.row(34).po_kept_at is not None and len(memory.entries) == 1
    assert [(e.type, e.refs) for e in memory.events] == [("change.applied", ("REQ-34", "REQ-35"))]


def test_a_refused_operation_writes_nothing() -> None:
    memory = store()
    memory.tables.po_priorities.add(34)
    with pytest.raises(OperationRefused) as refused:
        run(Changes(memory).apply_now(DeleteArgs(request=34)))
    assert refused.value.reason == "has_po_priority"
    assert ids(memory) == [34, 35, 36] and memory.entries == [] and memory.tables.requests.excluded == set()


def test_undoing_a_merge_puts_the_request_back_with_its_id_title_and_needs() -> None:
    memory = store()
    changes = Changes(memory)
    entry = run(changes.apply_now(MergeArgs(absorbed=35, into=34))).id
    run(changes.undo(entry))
    requests = memory.tables.requests
    assert ids(memory) == [34, 35, 36] and requests.row(35).title == "Export PNG"
    assert requests.needs_of(35) == [3] and requests.needs_of(34) == [1, 2]
    assert {e.feedback_id for e in requests.evidence if e.request_id == 35} == {103}
    assert memory.tables.themes.theme_of[35] == 12
    with pytest.raises(UndoRefused) as again:
        run(changes.undo(entry))
    assert again.value.reason == "already_undone"


def test_an_undo_is_refused_once_a_need_it_would_move_back_was_placed_elsewhere() -> None:
    memory = store()
    changes = Changes(memory)
    merged = run(changes.apply_now(MergeArgs(absorbed=35, into=34))).id
    run(changes.apply_now(PlaceArgs(need=3, request=36)))
    with pytest.raises(UndoRefused) as refused:
        run(changes.undo(merged))
    assert refused.value.reason == "changed_since"
    history = run(changes.history(REQ34))
    assert [(h.operation, h.undo.refused) for h in history] == [("place", None), ("merge", "changed_since")]


def test_withdrawing_a_bench_thread_undoes_its_changes_closes_its_proposals_and_lifts_its_marks() -> None:
    memory = store()
    changes = Changes(memory)
    merge = run(changes.propose(MergeArgs(absorbed=35, into=34), thread_id=THREAD))
    run(changes.decide(merge.id, Decision(action="apply")))
    move = run(changes.propose(MoveArgs(request=36, theme=12), thread_id=THREAD))  # left waiting
    withdrawn = run(changes.withdraw_thread(THREAD))
    assert ids(memory) == [34, 35, 36] and memory.tables.requests.needs_of(35) == [3]
    assert (withdrawn.refused, withdrawn.closed, withdrawn.released) == ({}, [move.id], ["REQ-34", "REQ-35"])
    undo = memory.entries[-1]
    assert (undo.undoes_id, undo.actor, undo.via) == (withdrawn.undone[0], "pipeline", "run")
    assert run(changes.proposal(move.id)).status == "rejected"
    assert memory.tables.requests.row(34).po_kept_at is None
    assert run(changes.withdraw_thread(THREAD)).undone == []  # once: nothing left to take back


def test_withdrawing_keeps_the_mark_a_change_outside_the_thread_set_and_what_a_later_change_rests_on() -> (
    None
):
    memory = store()
    changes = Changes(memory)
    run(changes.apply_now(MoveArgs(request=35, theme=13)))  # the PO's own change: REQ-35 kept
    merge = run(changes.propose(MergeArgs(absorbed=36, into=34), thread_id=THREAD))
    merged = run(changes.decide(merge.id, Decision(action="apply"))).entry_id
    run(changes.apply_now(PlaceArgs(need=4, request=35)))  # rests on the merge: it cannot be undone
    withdrawn = run(changes.withdraw_thread(THREAD))
    assert (withdrawn.undone, withdrawn.refused) == ([], {merged: "changed_since"})
    assert withdrawn.released == [] and memory.tables.requests.row(35).po_kept_at is not None


def test_not_a_request_sets_its_needs_aside_until_undone() -> None:
    memory = store()
    changes = Changes(memory)
    entry = run(changes.apply_now(DeleteArgs(request=34))).id
    requests = memory.tables.requests
    assert ids(memory) == [35, 36] and requests.excluded == {1, 2}
    assert [n.id for n in run(requests.open_needs())] == [5]  # never grouped again
    assert (101, 12) not in memory.tables.themes.members
    run(changes.undo(entry))
    assert ids(memory) == [34, 35, 36] and requests.excluded == set() and requests.needs_of(34) == [1, 2]


def test_a_move_keeps_the_request_and_both_themes_follow() -> None:
    memory = store()
    changes = Changes(memory)
    entry = run(changes.apply_now(MoveArgs(request=35, theme=13))).id
    themes = memory.tables.themes
    assert themes.theme_of[35] == 13 and (103, 13) in themes.members and (103, 12) not in themes.members
    assert memory.tables.requests.row(35).po_kept_at is not None and themes.row(13).po_kept_at is not None
    run(changes.undo(entry))
    assert themes.theme_of[35] == 12 and (103, 12) in themes.members
    assert memory.tables.requests.row(35).po_kept_at is not None  # a keep mark stays: only a reset forgets


def test_a_placed_need_moves_out_of_the_open_ones() -> None:
    memory = store()
    run(Changes(memory).apply_now(PlaceArgs(need=5, request=35)))
    requests = memory.tables.requests
    assert requests.needs_of(35) == [3, 5] and run(requests.open_needs()) == []
    assert {e.feedback_id for e in requests.evidence if e.request_id == 35} == {103, 105}


def test_renes_merge_proposal_applies_once_or_goes_stale() -> None:
    memory = store()
    changes = Changes(memory)
    first = run(changes.propose(MergeArgs(absorbed=35, into=34), thread_id=THREAD))
    assert first.status == "waiting" and ids(memory) == [34, 35, 36]
    assert run(changes.propose(MergeArgs(absorbed=35, into=34), thread_id=THREAD)).id == first.id
    assert run(changes.decide(first.id, Decision(action="apply"))).status == "applied"
    assert ids(memory) == [34, 36] and memory.entries[0].actor == "rene"
    second = run(changes.propose(MoveArgs(request=36, theme=12), thread_id=THREAD))
    run(changes.apply_now(PlaceArgs(need=5, request=36)))  # the request changed while it waited
    assert run(changes.decide(second.id, Decision(action="apply"))).status == "stale"


def test_a_merge_proposal_goes_stale_when_a_story_now_holds_the_absorbed_request() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose(MergeArgs(absorbed=35, into=34), thread_id=THREAD))
    memory.tables.stories[35] = 1
    assert run(changes.decide(proposal.id, Decision(action="apply"))).status == "stale"
    assert ids(memory) == [34, 35, 36]


def test_the_fate_of_a_removed_request_follows_its_merges() -> None:
    memory = store()
    changes = Changes(memory)
    assert run(changes.fate(REQ35)) is None  # it exists
    first = run(changes.apply_now(MergeArgs(absorbed=35, into=34))).id
    fate = run(changes.fate(REQ35))
    assert (fate.operation, fate.entry_id, fate.into.key, fate.undo.possible) == (
        "merge",
        first,
        "REQ-34",
        True,
    )
    run(changes.apply_now(MergeArgs(absorbed=34, into=36)))
    fate = run(changes.fate(REQ35))
    assert (fate.into.key, fate.undo.refused) == ("REQ-36", "target_gone")  # REQ-34 merged since
    run(changes.apply_now(DeleteArgs(request=36)))
    assert run(changes.fate(REQ36)).operation == "delete" and run(changes.fate(REQ36)).into is None
    assert run(changes.fate(REQ35)).into.key == "REQ-36"  # its trail ends where it was set aside
    assert run(changes.fate(Target("request", 99))) is None and run(changes.fate(TH12)) is None


# ── Through the API (`changes/routes.py`) ───────────────────────────────────────────────────────────


@pytest.fixture
def client() -> Iterator[tuple[TestClient, MemoryChangeStore]]:
    memory = store()
    app.dependency_overrides[get_changes] = lambda: Changes(memory)
    yield TestClient(app), memory
    app.dependency_overrides.pop(get_changes, None)


def test_the_page_previews_then_confirms_and_reads_what_became_of_a_request(
    client: tuple[TestClient, MemoryChangeStore],
) -> None:
    http, memory = client
    merge = {"operation": "merge", "absorbed": 35, "into": 34}
    preview = http.post("/changes/preview", json=merge).json()
    assert preview["refused"] is None and preview["detail"]["subject"]["key"] == "REQ-35"
    assert ids(memory) == [34, 35, 36]
    applied = http.post("/changes", json=merge)
    assert applied.status_code == 201 and applied.json()["detail"]["destination"]["key"] == "REQ-34"
    fate = http.get("/changes/fate", params={"target": "REQ-35"}).json()
    assert (fate["operation"], fate["into"]["key"], fate["undo"]["possible"]) == ("merge", "REQ-34", True)
    assert http.get("/changes/fate", params={"target": "REQ-34"}).status_code == 404  # it exists


def test_the_api_answers_a_refusal_with_its_reason(client: tuple[TestClient, MemoryChangeStore]) -> None:
    http, memory = client
    memory.tables.stories[34] = 1
    delete = {"operation": "delete", "request": 34}
    assert http.post("/changes/preview", json=delete).json()["refused"] == "has_story"
    refused = http.post("/changes", json=delete)
    assert refused.status_code == 409 and refused.json()["detail"]["reason"] == "has_story"
    assert http.post("/changes", json={"operation": "move", "request": 99, "theme": 12}).status_code == 404
    assert http.post("/changes", json={"operation": "merge", "absorbed": 35}).status_code == 422
    assert http.post("/changes", json={"operation": "reanalyse"}).status_code == 422  # no module for it yet


def test_the_api_takes_every_body_and_runs_only_what_is_built(
    client: tuple[TestClient, MemoryChangeStore],
) -> None:
    """One way in (owner, 2026-12-10): a rename through `POST /changes`; every body is typed and checked
    (422); a built rev 2 operation runs from a page too, `create` with its id reserved by the service;
    `reanalyse`, not built, has no body yet: refused at the door, writing nothing."""
    http, memory = client
    rename = {"operation": "rename", "target": "REQ-34", "title": "Exporter le Gantt"}
    renamed = http.post("/changes", json=rename)
    assert renamed.status_code == 201 and renamed.json()["after"] == "Exporter le Gantt"
    release = {"operation": "release", "need": 3, "choice": "later"}
    assert http.post("/changes", json={**release, "choice": "soon"}).status_code == 422
    assert http.post("/changes/preview", json={**release, "need": 1}).status_code == 200
    create = {
        "operation": "create",
        "kind": "feature",
        "title": "Image",
        "description": "Exporter une image.",
    }
    created = http.post("/changes", json={**create, "needs": [5]})
    assert created.status_code == 201 and created.json()["target"]["key"] not in (
        "REQ-34",
        "REQ-35",
        "REQ-36",
    )
    logged = len(memory.tables.entries)
    assert http.post("/changes", json={"operation": "reanalyse"}).status_code == 422
    assert len(memory.tables.entries) == logged
