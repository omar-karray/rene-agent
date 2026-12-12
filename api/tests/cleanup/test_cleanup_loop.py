"""LT 5c, the guided cleanup end to end on the in-memory world (`tests/cleanup/support.py`): the candidates in
their fixed order, each of the PO's controls, « Arrêter » and « Reprendre », a crash seen and run on, and what
a later session remembers. No model anywhere: every card is code's."""

import asyncio
from typing import Any

import pytest

from app.changes.ops.base import ChoiceRefused
from app.cleanup import session
from app.cleanup.candidates import Candidate, candidates_of
from app.cleanup.graph import CleanupDecision
from app.cleanup.session import CleanupView
from app.runtime.guided.steps import Busy, gates_here
from tests.cleanup.support import NOW, World, run


def queue(world: World) -> list[tuple[str, int, int | None]]:
    found = candidates_of(run(world.reader.backlog()), now=NOW)
    return [(c.kind, c.subject, c.into) for c in found]


def answer(world: World, view: CleanupView, action: str, **more: Any) -> CleanupView:
    assert view.proposal_id is not None
    decided: CleanupView = run(
        session.decide(world.ctx, CleanupDecision(proposal_id=view.proposal_id, action=action, **more))  # type: ignore[arg-type]
    )
    return decided


def card(world: World, view: CleanupView) -> tuple[str, str]:
    assert view.proposal_id is not None
    found = run(world.changes.proposal(view.proposal_id))
    return found.operation, found.target.key


# ── The queue: code's, in a fixed order ─────────────────────────────────────────────────────────────


def test_the_candidates_come_in_their_fixed_order_each_once() -> None:
    assert queue(World()) == [
        ("duplicate", 35, 34),  # the later request merges into the older one
        ("thin_request", 36, None),  # REQ-35 is thin too, but the merge above absorbs it
        ("thin_theme", 14, None),  # empty: deleted
        ("thin_theme", 13, 12),  # one request: merged into the closest theme that holds some (not TH-14)
        ("homeless_need", 5, None),
        ("waiting_need", 6, None),  # « plus tard » for 40 days
    ]


def test_what_the_po_ignored_is_left_out_by_its_key() -> None:
    ignored = ["duplicate:35>34", "thin_theme:14"]
    found = candidates_of(run(World().reader.backlog()), now=NOW, ignored=ignored)
    assert [c.key for c in found] == [
        "thin_request:35",  # no merge absorbs REQ-35 now: it is a thin request of its own
        "thin_request:36",
        "thin_theme:13>12",
        "homeless_need:5",
        "waiting_need:6",
    ]


def test_a_need_waiting_less_than_the_review_delay_is_not_a_candidate() -> None:
    world = World()
    world.reader.since[6] = NOW
    assert [kind for kind, *_ in queue(world)][-1] == "homeless_need"


# ── One card at a time, each control ────────────────────────────────────────────────────────────────


def test_the_cleanup_walks_its_cards_with_each_control_and_ends() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))
    assert view.status == "waiting" and card(world, view) == ("merge", "REQ-34")
    assert view.found == {
        "duplicate": 1,
        "thin_request": 1,
        "thin_theme": 2,
        "homeless_need": 1,
        "waiting_need": 1,
    }
    assert view.progress is not None and (view.progress.taken, view.progress.total) == (1, 6)

    view = answer(world, view, "apply")  # Appliquer: REQ-35 merged into REQ-34
    assert view.last is not None and view.last.outcome == "applied"
    assert [r.id for r in world.memory.tables.requests.rows] == [34, 36]
    assert card(world, view) == ("delete", "REQ-36")

    view = answer(world, view, "later")  # Plus tard: REQ-36 deleted, its need back with the needs to place
    assert view.last is not None and view.last.outcome == "later"
    assert 4 in world.memory.tables.later and [r.id for r in world.memory.tables.requests.rows] == [34]
    assert card(world, view) == ("delete_theme", "TH-14")

    view = answer(world, view, "skip")  # Passer: nothing applied; TH-13 is empty now, its merge moot
    assert view.last is not None and view.last.outcome == "skipped"
    assert card(world, view)[0] == "create"
    assert view.candidate is not None and view.candidate.kind == "homeless_need" and view.moot == 1

    view = answer(world, view, "edit", title="Rappels par SMS")  # Modifier: a new request, the PO's title
    assert view.last is not None and view.last.outcome == "edited"
    made = next(r for r in world.memory.tables.requests.rows if r.id != 34)
    assert made.po_title == "Rappels par SMS" and world.memory.tables.requests.needs_of(made.id) == [5]
    assert view.candidate is not None and view.candidate.kind == "waiting_need"

    view = answer(world, view, "reject")  # Ignorer: nothing applied, and remembered
    assert view.status == "done" and view.last is not None and view.last.outcome == "rejected"
    assert view.tally["applied"] == 1 and view.tally["later"] == 1 and view.tally["skipped"] == 1
    assert view.tally["edited"] == 1 and view.tally["rejected"] == 1
    entries = world.memory.entries
    assert [e.operation for e in entries] == ["merge", "delete", "create"]
    assert all(e.actor == "rene" and e.via == "chat" for e in entries)


def test_a_new_session_leaves_out_what_was_ignored_and_brings_back_what_was_passed() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))
    view = answer(world, view, "reject")  # the duplicate: ignored
    view = answer(world, view, "skip")  # the thin request REQ-36: passed
    while view.status == "waiting":
        view = answer(world, view, "skip")
    assert view.status == "done"
    run(session.start(world.ctx))  # a later session on the same thread: what was ignored stays out
    keys = run(_queued(world))
    assert "duplicate:35>34" not in keys
    assert keys[:2] == ["thin_request:35", "thin_request:36"]  # REQ-35 is no merge's now; REQ-36 is back


async def _queued(world: World) -> list[str]:
    snapshot = await session._graph(world.ctx).aget_state(session._config(world.ctx))
    return [Candidate.model_validate(c).key for c in snapshot.values["queue"]]


def test_stop_keeps_the_card_waiting_and_resume_comes_back_to_it() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))
    first = view.proposal_id
    view = answer(world, view, "stop")
    assert (view.status, view.proposal_id) == ("paused", first) and world.memory.entries == []
    assert run(session.start(world.ctx)).status == "paused"  # a start answers the session as it is
    view = run(session.resume(world.ctx))
    assert (view.status, view.proposal_id) == ("waiting", first)
    view = answer(world, view, "apply")
    assert [e.operation for e in world.memory.entries] == ["merge"]


def test_an_answer_to_another_card_moves_nothing_and_a_resume_with_nothing_stopped_neither() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))
    assert view.proposal_id is not None
    other = run(session.decide(world.ctx, CleanupDecision(proposal_id=view.proposal_id + 99, action="apply")))
    assert other.proposal_id == view.proposal_id and world.memory.entries == []
    assert run(session.resume(world.ctx)).proposal_id == view.proposal_id


def test_plus_tard_on_a_card_with_no_need_to_set_aside_is_refused_before_anything_runs() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))  # a merge card
    with pytest.raises(ChoiceRefused):
        answer(world, view, "later")
    assert run(session.session_view(world.ctx)).proposal_id == view.proposal_id


def test_sans_suite_on_a_new_request_card_sets_its_need_aside_unapplied() -> None:
    world = World()
    world.memory.tables.requests.rows = [r for r in world.memory.tables.requests.rows if r.id == 34]
    world.memory.tables.requests.needs = [n for n in world.memory.tables.requests.needs if n.id in (1, 2, 5)]
    world.memory.tables.themes.theme_of = {34: 12}
    world.memory.tables.themes.rows = [t for t in world.memory.tables.themes.rows if t.id == 12]
    view: CleanupView = run(session.start(world.ctx))
    assert view.candidate is not None and view.candidate.kind == "homeless_need"
    view = answer(world, view, "excluded")
    assert view.status == "done" and view.last is not None and view.last.outcome == "excluded"
    assert 5 in world.memory.tables.requests.excluded


def test_a_step_that_died_is_seen_crashed_and_reprendre_runs_it_on() -> None:
    world = World()
    view: CleanupView = run(session.start(world.ctx))
    real = world.changes.propose

    async def down(*args: Any, **kw: Any) -> Any:
        raise RuntimeError("the database went away")

    world.changes.propose = down  # type: ignore[method-assign]
    view = answer(world, view, "apply")  # applied, then the next card's proposal dies
    assert view.status == "crashed" and [e.operation for e in world.memory.entries] == ["merge"]
    world.changes.propose = real  # type: ignore[method-assign]
    view = run(session.resume(world.ctx))
    assert view.status == "waiting" and card(world, view) == ("delete", "REQ-36")
    assert [e.operation for e in world.memory.entries] == ["merge"]  # nothing applied twice


def test_a_step_while_one_runs_is_refused() -> None:
    world = World()

    async def both() -> None:
        await gates_here().steps[world.ctx.session].acquire()
        await session.start(world.ctx)

    with pytest.raises(Busy):
        asyncio.run(both())


def test_each_person_has_their_own_session() -> None:
    world = World()
    run(session.start(world.ctx))
    bob = World(memory=world.memory, saver=world.saver, username="bob")
    assert run(session.session_view(bob.ctx)).status == "idle"
