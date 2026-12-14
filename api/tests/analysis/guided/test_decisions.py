"""The PO's answers to the guided analysis's card (rev 2 layer 4a, the owner's decisions 1 to 4), offline: the
graph on fake chat models and the in-memory stores, every end state checked by code.

- « Plus tard » sets the need aside: the feedback is « partiel » and comes back with the partial ones.
- « Sans suite » sets it aside for good: it never comes back.
- The next need, then the next feedback, follow with no click; the end counts what was set aside.
- René's card in the place of the session's: it closes « remplacée », and the loop goes on once the PO decided
  his.
- « Modifier le besoin » rewords the need, counts nothing, and its placement is proposed again: the need never
  drops out of the loop for want of a vector.
"""

from dataclasses import replace

import pytest

from app.analysis.guided import session
from app.analysis.guided.decisions import NeedEditRefused
from app.analysis.guided.graph import GuidedDecision
from app.changes.ops.release import ReleaseArgs
from app.changes.service import Decision
from tests.analysis.support.guided import SMS, TWO, World, run

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")

THREAD = "chat-1"


def test_plus_tard_leaves_the_feedback_partial_and_it_comes_back() -> None:
    world = World(TWO)
    first = world.start()
    later, other = world.need_of(1)

    view = world.decide("later")
    assert (view.feedback_id, view.step, view.aside) == (1, 2, 1)  # the next need, no click
    assert view.tally["later"] == 1 and world.changes_store.tables.later == {later}
    assert run(world.ctx.changes.proposal(first.proposal_id)).status == "rejected"  # closed unapplied

    done = world.decide("apply")
    assert done.status == "done" and world.state(1) == "partial"
    assert (done.found.later, done.found.excluded) == (1, 0)  # « Parmi eux : 1 gardé pour plus tard »
    assert done.partial == 1 and done.unread == 0

    back = run(session.start(world.ctx, scope="partial"))  # the partial ones: it comes back
    assert back.feedback_id == 1 and back.status == "waiting"
    assert run(world.ctx.changes.needs_of(back.proposal_id)) == (later,)
    world.decide("apply")
    assert world.state(1) == "analysed" and later not in world.changes_store.tables.later
    assert other not in world.changes_store.tables.later


def test_sans_suite_never_comes_back() -> None:
    world = World(TWO, SMS)
    world.start()
    dropped, _ = world.need_of(1)

    view = world.decide("excluded")
    assert (view.feedback_id, view.aside, view.tally["excluded"]) == (1, 1, 1)
    assert dropped in world.requests.excluded
    view = world.decide("apply")  # FB-1's other need: FB-1 is analysed, FB-2 follows with no click
    assert view.feedback_id == 2 and world.state(1) == "analysed"
    done = world.decide("apply")
    assert (done.status, done.found.excluded, done.found.later) == ("done", 1, 0)

    again = run(session.start(world.ctx, scope="partial"))
    assert again.status == "done" and again.found.feedback == 0  # nothing to come back
    assert dropped not in [n.id for n in run(world.requests.open_needs(feedback_ids=[1]))]


def test_passer_comes_back_with_the_partial_ones() -> None:
    world = World(TWO, SMS)
    world.start()
    view = world.decide("skip")
    assert (view.feedback_id, view.aside) == (2, 2)  # this card's need and the one still in its drafts
    world.decide("apply")
    assert world.state(1) == "partial"
    back = run(session.start(world.ctx, scope="partial"))
    assert back.feedback_id == 1 and back.steps == 2


def test_an_answer_found_taken_by_another_person_says_so() -> None:
    world = World(SMS, SMS)
    first = world.start()
    world.claims.rows[1] = ("bob", world.claims.rows[1][1], world.claims.rows[1][2])
    view = world.decide("apply", first.proposal_id)
    assert view.by_other and view.tally["stale"] == 1 and world.requests.rows == []


def test_renes_card_replaces_the_sessions_and_the_loop_goes_on_once_decided() -> None:
    world = World(SMS, SMS)
    world.changes_store.tables.threads.add(THREAD)
    world.ctx = replace(world.ctx, thread_id=THREAD)
    first = world.start()
    need = world.need_of(1)[0]

    # The PO disagreed in the chat; René proposes his own card for the need: « sortir », kept for later.
    his = run(world.ctx.changes.propose(ReleaseArgs(need=need, choice="later"), thread_id=THREAD))
    replaced = run(world.ctx.changes.proposal(first.proposal_id))
    assert (replaced.status, replaced.replaced_by) == ("replaced", his.id)
    assert run(session.go_on(world.ctx)) is None  # his card still waits: the session waits on it

    run(world.ctx.changes.decide(his.id, Decision(action="apply"), via="chat", thread_id=THREAD))
    view = run(session.go_on(world.ctx))
    assert view is not None and view.feedback_id == 2  # the loop resumed on the next feedback
    assert (view.tally["replaced"], view.tally["later"]) == (1, 1)
    assert world.changes_store.tables.later == {need} and world.state(1) == "partial"


def test_the_pos_answer_to_a_replaced_card_goes_to_renes() -> None:
    world = World(SMS, SMS)
    world.changes_store.tables.threads.add(THREAD)
    world.ctx = replace(world.ctx, thread_id=THREAD)
    first = world.start()
    need = world.need_of(1)[0]
    his = run(world.ctx.changes.propose(ReleaseArgs(need=need, choice="excluded"), thread_id=THREAD))

    view = world.decide("apply", first.proposal_id)  # « oui » to his card, typed while the session waited
    assert run(world.ctx.changes.proposal(his.id)).status == "applied"
    assert view.feedback_id == 2 and (view.tally["replaced"], view.tally["excluded"]) == (1, 1)
    assert need in world.requests.excluded


def test_an_edited_need_is_placed_again_and_counts_nothing() -> None:
    world = World(SMS)
    first = world.start()
    need = world.need_of(1)[0]
    words = "Être alerté par SMS dès qu'une tâche passe en retard"

    view = world.decide("edit_need", statement=words)
    assert view.status == "waiting" and view.proposal_id != first.proposal_id
    assert run(world.ctx.changes.needs_of(view.proposal_id)) == (need,)  # the same need, proposed again
    assert run(world.ctx.changes.proposal(first.proposal_id)).status == "rejected"
    assert sum(view.tally.values()) == 0  # not a decision: the card that follows is the one counted
    assert world.changes_store.tables.po_statements[need] == words
    assert [n.vector is not None for n in world.readings.needs_of(1)] == [True]  # embedded again, in process
    assert [e.operation for e in world.changes_store.entries] == ["edit_need"]

    done = world.decide("apply")
    assert done.status == "done" and done.tally["applied"] == 1 and world.state(1) == "analysed"


def test_an_edited_need_survives_a_failed_embedding_the_resumed_step_finishes() -> None:
    """The vector is computed again after the PO's words are saved: an embedder that fails crashes the step,
    « Reprendre » runs it again (the words already saved are not saved twice), and the need is proposed."""
    world = World(SMS)
    world.start()
    need = world.need_of(1)[0]
    working = world.ctx.analysis.embedder

    class Down:
        model = working.model

        def embed(self, texts: list[str]) -> list[list[float]]:
            raise RuntimeError("embedder down")

    world.ctx = replace(world.ctx, analysis=replace(world.ctx.analysis, embedder=Down()))
    crashed = world.decide("edit_need", statement="Recevoir les retards par SMS")
    assert crashed.status == "crashed"

    world.ctx = replace(world.ctx, analysis=replace(world.ctx.analysis, embedder=working))
    view = world.resume()
    assert view.status == "waiting" and run(world.ctx.changes.needs_of(view.proposal_id)) == (need,)
    assert [e.operation for e in world.changes_store.entries] == ["edit_need"]


def test_edit_need_is_refused_before_anything_runs() -> None:
    world = World(TWO)
    first = world.start()
    with pytest.raises(NeedEditRefused):  # a need not on the card
        run(
            session.decide(
                world.ctx,
                GuidedDecision(
                    proposal_id=first.proposal_id, action="edit_need", statement="Autre chose", need=999
                ),
            )
        )
    with pytest.raises(NeedEditRefused):  # words the operation refuses
        world.decide("edit_need", statement=" ")
    assert world.view().proposal_id == first.proposal_id and world.changes_store.entries == []


def test_a_need_is_named_with_edit_need_only() -> None:
    with pytest.raises(ValueError):
        GuidedDecision(proposal_id=1, action="apply", need=3)


def test_an_edited_need_keeps_the_count_of_its_feedback() -> None:
    """René logic 2, the owner's thread: they edited need 1 of 3, the next card read « Proposition 2 sur 4 ».
    « Modifier le besoin » rewords that need: its card is not counted, the need is proposed again in its
    place, and the feedback keeps as many proposals as it has needs (« Proposition 1 sur 2 » here)."""
    world = World(TWO)
    first = world.start()
    assert (first.step, first.steps) == (1, 2)
    edited, other = world.need_of(1)
    assert run(world.ctx.changes.needs_of(first.proposal_id)) == (edited,)

    view = world.decide("edit_need", statement="Exporter tout le diagramme de Gantt en PDF")
    assert (view.step, view.steps) == (1, 2)  # the same place, the same count
    assert world.need_of(1) == [edited, other]  # updated, not added
    assert run(world.ctx.changes.needs_of(view.proposal_id)) == (edited,)

    second = world.decide("apply")
    assert (second.step, second.steps) == (2, 2)
    done = world.decide("apply")
    assert done.status == "done" and done.tally["applied"] == 2
