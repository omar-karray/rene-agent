"""The PO's changes, the service (ADR-063, `app/changes/service.py`) on the in-memory store: propose, apply,
edited apply, reject, a second decision, a stale target, rename on screen, undo and its refusals, history."""

import asyncio
from typing import Any

import pytest
from pydantic import ValidationError

from app.changes.service import (
    Changes,
    Decision,
    EntryNotFound,
    ProposalNotFound,
    TargetNotFound,
    UndoRefused,
)
from app.domain.changes import Naming, Target, TitleRefused
from tests.changes.support.fakes import MemoryChangeStore

REQ = Target("request", 34)
TH = Target("theme", 12)
THREAD = "chat-abc"


def store() -> MemoryChangeStore:
    return MemoryChangeStore(
        {REQ: Naming("Export PDF du Gantt"), TH: Naming("Exports et impressions")}, threads=[THREAD]
    )


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


async def proposed(changes: Changes, title: str = "Export PDF et PNG", target: Target = REQ) -> int:
    return (await changes.propose_rename(target, title, thread_id=THREAD)).id


def test_a_proposal_writes_a_proposal_and_nothing_else() -> None:
    memory = store()
    view = run(Changes(memory).propose_rename(REQ, "  Export PDF  et PNG ", thread_id=THREAD))
    assert (view.status, view.before, view.after, view.target.key) == (
        "waiting",
        "Export PDF du Gantt",
        "Export PDF et PNG",
        "REQ-34",
    )
    assert memory.naming(REQ).own is None and memory.entries == []
    assert view.thread_id == THREAD


def test_the_same_proposal_waiting_is_not_written_twice() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> tuple[int, int, int]:
        return await proposed(changes), await proposed(changes), await proposed(changes, "Autre titre")

    first, again, other = run(scenario())
    assert first == again != other


def test_a_proposal_is_refused_for_a_missing_target_or_a_bad_title() -> None:
    changes = Changes(store())
    with pytest.raises(TargetNotFound):
        run(changes.propose_rename(Target("request", 999), "Titre", thread_id=THREAD))
    with pytest.raises(TitleRefused):
        run(changes.propose_rename(REQ, "Export PDF du Gantt", thread_id=THREAD))


def test_a_thread_with_no_history_row_is_stored_as_null() -> None:
    view = run(Changes(store()).propose_rename(REQ, "Titre", thread_id="chat-unknown"))
    assert view.thread_id is None


def test_apply_renames_and_logs_once() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        view = await changes.decide(proposal_id, Decision(action="apply"))
        assert (view.status, view.applied, view.entry_id) == ("applied", "Export PDF et PNG", 1)

    run(scenario())
    assert memory.naming(REQ) == Naming("Export PDF du Gantt", "Export PDF et PNG")
    (entry,) = memory.entries
    assert (entry.actor, entry.via, entry.proposal_id, entry.thread_id) == ("rene", "chat", 1, THREAD)
    assert entry.inverse == {
        "operation": "rename",
        "set": {"REQ-34": {"own": None}},
        "expect": {"REQ-34": {"own": "Export PDF et PNG"}},
    }


def test_an_edited_apply_keeps_the_pos_title() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        view = await changes.decide(proposal_id, Decision(action="edit", title=" Export   PDF et SVG "))
        assert (view.status, view.after, view.applied) == (
            "applied",
            "Export PDF et PNG",
            "Export PDF et SVG",
        )

    run(scenario())
    assert memory.naming(REQ).own == "Export PDF et SVG"


def test_a_decision_validates_its_title() -> None:
    with pytest.raises(ValidationError):
        Decision(action="edit")
    with pytest.raises(ValidationError):
        Decision(action="apply", title="x")
    changes = Changes(store())

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        with pytest.raises(TitleRefused):  # the title the card showed as « before »: nothing to do
            await changes.check_decision(proposal_id, Decision(action="edit", title="Export PDF du Gantt"))
        with pytest.raises(ProposalNotFound):
            await changes.check_decision(99, Decision(action="apply"))
        await changes.check_decision(proposal_id, Decision(action="edit", title="Bon titre"))

    run(scenario())


def test_reject_changes_nothing() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        view = await changes.decide(await proposed(changes), Decision(action="reject"))
        assert (view.status, view.applied) == ("rejected", None)

    run(scenario())
    assert memory.naming(REQ).own is None and memory.entries == []


def test_a_second_decision_returns_the_first_and_writes_nothing() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        first = await changes.decide(proposal_id, Decision(action="apply"))
        again = await changes.decide(proposal_id, Decision(action="edit", title="Tout autre"))
        rejected = await changes.decide(proposal_id, Decision(action="reject"))
        assert first == again == rejected

    run(scenario())
    assert len(memory.entries) == 1 and memory.naming(REQ).own == "Export PDF et PNG"


def test_two_decisions_at_once_apply_once() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        apply = Decision(action="apply")
        views = await asyncio.gather(*(changes.decide(proposal_id, apply) for _ in range(3)))
        assert {v.entry_id for v in views} == {1}

    run(scenario())
    assert len(memory.entries) == 1


def test_the_same_change_made_on_a_page_closes_the_card_done() -> None:
    """ADR-117 (5): the PO renames on the page the request René's card renames: the card is done (« déjà fait
    par vous »), not stale; a card on another target stays waiting."""
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        other = await proposed(changes, target=TH, title="Exports")
        await changes.rename_now(REQ, "Renommée à l'écran")  # the PO, on the page, meanwhile
        still = await changes.proposal(other)
        assert still is not None and still.status == "waiting"
        view = await changes.decide(proposal_id, Decision(action="apply"))
        assert (view.status, view.applied) == ("done", None)

    run(scenario())
    assert memory.naming(REQ).own == "Renommée à l'écran" and len(memory.entries) == 1


def test_a_regenerated_or_deleted_target_makes_the_proposal_stale() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        regenerated = await proposed(changes)
        gone = await proposed(changes, target=TH, title="Exports")
        memory.regenerate(REQ, "Titre d'une nouvelle analyse")  # a rerun
        memory.remove(TH)  # a reset
        assert (await changes.decide(regenerated, Decision(action="apply"))).status == "stale"
        assert (await changes.decide(gone, Decision(action="apply"))).status == "stale"

    run(scenario())
    assert memory.entries == []


def test_an_unknown_proposal_is_not_found() -> None:
    with pytest.raises(ProposalNotFound):
        run(Changes(store()).decide(7, Decision(action="apply")))


def test_a_rename_on_screen_is_logged_as_the_pos() -> None:
    memory = store()
    view = run(Changes(memory).rename_now(TH, "Exports"))
    assert (view.actor, view.via, view.before, view.after, view.undo.possible) == (
        "po",
        "screen",
        "Exports et impressions",
        "Exports",
        True,
    )
    assert memory.naming(TH).own == "Exports"
    with pytest.raises(TargetNotFound):
        run(Changes(memory).rename_now(Target("theme", 99), "x"))
    with pytest.raises(TitleRefused):
        run(Changes(memory).rename_now(TH, "Exports"))


def test_undo_sets_back_the_title_and_logs_itself() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        entry = await changes.rename_now(REQ, "Export PDF et PNG")
        undo = await changes.undo(entry.id)
        assert (undo.undoes_id, undo.before) == (entry.id, "Export PDF et PNG")
        assert undo.after == "Export PDF du Gantt"
        assert undo.undo.refused == "not_undoable"

    run(scenario())
    assert memory.naming(REQ) == Naming("Export PDF du Gantt")
    assert [e.undoes_id for e in memory.entries] == [None, 1]


def test_undo_twice_is_refused() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        entry = await changes.rename_now(REQ, "Export PDF et PNG")
        await changes.undo(entry.id)
        with pytest.raises(UndoRefused) as refused:
            await changes.undo(entry.id)
        assert refused.value.reason == "already_undone"
        undo_of_undo = max(e.id for e in memory.entries)
        with pytest.raises(UndoRefused) as refused:
            await changes.undo(undo_of_undo)
        assert refused.value.reason == "not_undoable"

    run(scenario())
    assert len(memory.entries) == 2


def test_undo_after_a_later_change_is_refused() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        first = await changes.rename_now(REQ, "Deuxième titre")
        second = await changes.rename_now(REQ, "Troisième titre")
        with pytest.raises(UndoRefused) as refused:
            await changes.undo(first.id)
        assert refused.value.reason == "changed_since"
        await changes.undo(second.id)  # newest first: then the first one can go too
        await changes.undo(first.id)

    run(scenario())
    assert memory.naming(REQ).own is None


def test_undo_of_a_deleted_target_or_unknown_entry_is_refused() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        entry = await changes.rename_now(REQ, "Deuxième titre")
        memory.remove(REQ)
        with pytest.raises(UndoRefused) as refused:
            await changes.undo(entry.id)
        assert refused.value.reason == "target_gone"
        with pytest.raises(EntryNotFound):
            await changes.undo(99)

    run(scenario())


def test_history_lists_who_did_what_and_what_can_be_undone() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        proposal_id = await proposed(changes)
        await changes.decide(proposal_id, Decision(action="apply"))
        await changes.rename_now(REQ, "Export PDF, PNG et SVG")
        await changes.rename_now(TH, "Exports")  # another target: not in REQ-34's history
        history = await changes.history(REQ)
        assert [(h.id, h.actor, h.via, h.before, h.after, h.undo.refused) for h in history] == [
            (2, "po", "screen", "Export PDF et PNG", "Export PDF, PNG et SVG", None),
            (1, "rene", "chat", "Export PDF du Gantt", "Export PDF et PNG", "changed_since"),
        ]
        await changes.undo(2)
        undone = {h.id: h for h in await changes.history(REQ)}
        assert undone[2].undone_by == 4 and undone[2].undo.refused == "already_undone"
        assert undone[1].undo.possible and undone[4].undoes_id == 2

    run(scenario())


def test_a_failed_transaction_writes_nothing() -> None:
    memory = store()

    class Boom(RuntimeError):
        pass

    async def scenario() -> None:
        async with memory.transaction() as tx:
            await tx.set_own(REQ, "écrit puis annulé")
            raise Boom

    with pytest.raises(Boom):
        run(scenario())
    assert memory.naming(REQ).own is None


# ── The activity feed (ADR-064): each log entry has its event, in the same transaction ───────────────


def test_each_change_tells_the_feed_who_did_it_and_what_it_touched() -> None:
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        # René's, accepted on its card in the conversation that shows it
        await changes.decide(await proposed(changes), Decision(action="apply"), thread_id=THREAD)
        entry = await changes.rename_now(TH, "Exports")  # the PO's, on screen
        await changes.undo(entry.id)

    run(scenario())
    applied, decided, renamed, undone = memory.events
    assert (decided.type, decided.actor, decided.thread_id, decided.data["status"]) == (
        "proposal.decided",
        "po",
        THREAD,
        "applied",
    )
    assert (applied.type, applied.actor, applied.refs, applied.thread_id) == (
        "change.applied",
        "rene",
        ("REQ-34",),
        THREAD,
    )
    assert applied.data == {"operation": "rename", "via": "chat", "entry_id": 1, "proposal_id": 1}
    assert (renamed.type, renamed.actor, renamed.refs, renamed.data["via"]) == (
        "change.applied",
        "po",
        ("TH-12",),
        "screen",
    )
    assert (undone.type, undone.data["undoes_id"]) == ("change.undone", 2)
    assert "Exports" not in repr(memory.events)  # titles stay in the log, never in the feed


def test_a_rejected_proposal_tells_the_feed_its_decision_only() -> None:
    """L7.1: no change, but the decision is heard (`proposal.decided`, ignored); decided from a page (the
    Flux panel), it names no conversation."""
    memory = store()
    changes = Changes(memory)

    async def scenario() -> None:
        await changes.decide(await proposed(changes), Decision(action="reject"), via="screen")

    run(scenario())
    (decided,) = memory.events
    assert (decided.type, decided.refs, decided.thread_id) == ("proposal.decided", ("REQ-34",), None)
    assert decided.data == {"status": "rejected", "operation": "rename", "proposal_id": 1, "via": "screen"}
