"""P7's `create` (ADR-065 amended): a request René wrote in the guided analysis, proposed with a reserved id,
applied only on the PO's decision, logged and undoable, on the in-memory store.

The world: REQ-34 holds need 1; needs 2 and 3 (feedback 102) are open."""

import asyncio
from typing import Any

import pytest

from app.changes.ops.create import CreateArgs
from app.changes.ops.place import PlaceArgs
from app.changes.service import Changes, Decision, NewRequest, UndoRefused
from app.domain.changes import OperationRefused, Target, TitleRefused
from tests.analysis.support.fakes import MemoryRequestStore, MemoryThemeStore, StoredRequest
from tests.changes.support.apply import apply, need, request, undo
from tests.changes.support.fakes import MemoryChangeStore, open_need
from tests.changes.test_ops_service import store as ops_world

NEW = NewRequest(
    kind="feature",
    title="Notifications par SMS",
    description="Les clients veulent recevoir leurs alertes par SMS.",
    needs=(2, 3),
    run=7,
)


def store() -> MemoryChangeStore:
    requests = MemoryRequestStore()
    requests.needs = [
        open_need(1, 101, [1.0, 0.0, 0.0], 34, "exporter le Gantt en PDF"),
        open_need(2, 102, [0.0, 1.0, 0.0], None, "recevoir les alertes par SMS"),
        open_need(3, 102, [0.0, 0.9, 0.1], None, "notifications SMS"),
    ]
    requests.rows.append(
        StoredRequest(34, "feature", "Export PDF du Gantt", "Demande.", [1.0, 0.0, 0.0], None, 1)
    )
    return MemoryChangeStore(requests=requests, themes=MemoryThemeStore(requests))


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def test_a_new_request_is_proposed_under_a_reserved_id_and_nothing_else_is_written() -> None:
    memory = store()
    view = run(
        Changes(memory).propose_new_request(NEW, thread_id=None, annex={"description": NEW.description})
    )

    assert (view.operation, view.status, view.target.key) == ("create", "waiting", "REQ-35")
    assert view.detail.subject is not None and view.detail.subject.title == "Notifications par SMS"
    assert view.detail.needs == 2 and view.annex == {"description": NEW.description}
    assert [r.id for r in memory.tables.requests.rows] == [34] and memory.entries == []
    # the id is never given again, even if the proposal is ignored
    assert run(Changes(memory).propose_new_request(NEW, thread_id=None)).target.key == "REQ-36"


def test_applied_it_holds_its_needs_is_kept_and_logged_as_rene_on_screen() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose_new_request(NEW, thread_id=None))
    view = run(changes.decide(proposal.id, Decision(action="apply"), actor="rene", via="screen"))

    assert view.status == "applied" and view.applied == "REQ-35"
    row = memory.tables.requests.row(35)
    assert (row.title, row.po_title, row.kind, row.run_id) == ("Notifications par SMS", None, "feature", 7)
    assert row.po_kept_at is not None and row.match is None  # kept by a reset; matched by the next run
    assert memory.tables.requests.needs_of(35) == [2, 3]
    assert [(e.request_id, e.feedback_id) for e in memory.tables.requests.evidence] == [(35, 102)]
    (entry,) = memory.entries
    assert (entry.actor, entry.via, entry.operation, entry.targets) == (
        "rene",
        "screen",
        "create",
        ["REQ-35"],
    )
    assert run(changes.decide(proposal.id, Decision(action="apply"))).entry_id == entry.id  # once


def test_modifier_gives_the_request_the_po_s_own_title_beside_rene_s() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose_new_request(NEW, thread_id=None))
    with pytest.raises(TitleRefused) as refused:
        run(changes.check_decision(proposal.id, Decision(action="edit", title=" Notifications  par SMS ")))
    assert refused.value.problem == "unchanged"

    run(changes.decide(proposal.id, Decision(action="edit", title="Alertes SMS"), via="screen"))
    row = memory.tables.requests.row(35)
    assert (row.title, row.po_title) == ("Notifications par SMS", "Alertes SMS")


def test_ignored_nothing_changes_and_the_needs_stay_open() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose_new_request(NEW, thread_id=None))
    assert run(changes.decide(proposal.id, Decision(action="reject"))).status == "rejected"
    assert [r.id for r in memory.tables.requests.rows] == [34] and memory.entries == []


def test_a_need_placed_since_makes_the_proposal_stale() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose_new_request(NEW, thread_id=None))
    run(changes.apply_now(PlaceArgs(need=3, request=34)))
    assert run(changes.decide(proposal.id, Decision(action="apply"))).status == "stale"
    assert [r.id for r in memory.tables.requests.rows] == [34]


def test_taking_a_requests_last_needs_is_refused() -> None:
    """A need held elsewhere may be taken (L2.3), but never the last ones of a request: that is a merge."""
    memory = store()
    with pytest.raises(OperationRefused) as refused:
        run(Changes(memory).propose_new_request(NEW.model_copy(update={"needs": (1, 2)}), thread_id=None))
    assert refused.value.reason == "last_need"
    with pytest.raises(ValueError):  # at least one need, by the schema
        CreateArgs(request=40, kind="feature", title="Vide", description="Aucun besoin.", needs=())


def test_undo_deletes_it_and_opens_its_needs_unless_a_story_rests_on_it() -> None:
    memory = store()
    changes = Changes(memory)
    proposal = run(changes.propose_new_request(NEW, thread_id=None))
    entry_id = run(changes.decide(proposal.id, Decision(action="apply"))).entry_id
    assert entry_id is not None

    memory.tables.stories[35] = 1
    with pytest.raises(UndoRefused) as refused:
        run(changes.undo(entry_id))
    assert refused.value.reason == "changed_since"

    memory.tables.stories.pop(35)
    undone = run(changes.undo(entry_id))
    assert undone.undoes_id == entry_id and undone.detail.subject is not None
    assert [r.id for r in memory.tables.requests.rows] == [34]
    assert [n.id for n in run(memory.tables.requests.open_needs())] == [2, 3]
    history = run(changes.history(Target("request", 35)))
    assert [(h.operation, h.undoes_id is not None) for h in history] == [("create", True), ("create", False)]


def test_a_need_held_in_another_request_may_be_taken_and_undo_puts_it_back() -> None:
    """L2.3: the PO makes a request of a need René placed elsewhere (REQ-34's need 2) and an open one."""
    memory = ops_world()
    args = CreateArgs(kind="feature", title="Impression A3", description="Imprimer le Gantt.", needs=(2, 5))
    entry = apply(memory, args)
    made = int(entry.target.key.removeprefix("REQ-"))
    left, new = request(memory, 34), request(memory, made)
    assert left is not None and left.need_ids == (1,)
    assert left.row.po_kept_at is not None  # like `release`: a reset keeps REQ-34 without need 2
    assert new is not None and new.need_ids == (2, 5)
    assert entry.detail.source is not None and entry.detail.source.key == "REQ-34"
    undo(memory, entry)
    back, opened = need(memory, 2), need(memory, 5)
    assert back is not None and back.request_id == 34 and opened is not None and opened.request_id is None
    assert request(memory, made) is None
    source = request(memory, 34)
    assert source is not None and source.need_ids == (1, 2)
    assert source.row.po_kept_at is not None  # the PO's undo leaves the mark, as for `release`


def test_a_request_made_of_open_needs_only_marks_no_other_request() -> None:
    memory = ops_world()
    apply(memory, CreateArgs(kind="feature", title="Export image", description="Une image.", needs=(5,)))
    assert all(r.row.po_kept_at is None for r in (request(memory, 34), request(memory, 35)) if r is not None)
