"""Analysis sessions per person and the feedback claim (LU.1 to LU.4, LU.6), and « Réanalyser » that fails
(L4.6), offline on the guided world of `tests/analysis/support/guided.py`: several people, one checkpointer,
one set of claims."""

import asyncio
from dataclasses import replace
from datetime import timedelta

import pytest

from app.analysis.guided import session
from app.analysis.guided.claims import CLAIM_TTL, expired, held_by
from app.analysis.guided.graph import SESSION, GuidedDecision
from app.analysis.guided.session import session_of
from tests.analysis.support.fakes import NOW
from tests.analysis.support.guided import SMS, TWO, World, run

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


def test_the_owner_keeps_the_session_id_every_other_person_has_their_own() -> None:
    assert session_of("local", owner="local") == SESSION
    assert session_of("camille", owner="local") == f"{SESSION}:camille"
    assert session_of("local", owner="camille") == f"{SESSION}:local"


def test_a_claim_holds_for_thirty_minutes_after_the_last_move() -> None:
    assert held_by("camille", NOW, NOW + CLAIM_TTL - timedelta(seconds=1)) == "camille"
    assert held_by("camille", NOW, NOW + CLAIM_TTL) is None and expired(NOW, NOW + CLAIM_TTL)
    assert held_by(None, None, NOW) is None


def test_two_people_never_take_the_same_feedback_and_each_sees_who_holds_the_other() -> None:
    world = World(TWO, TWO, SMS)
    mine = world.start()
    theirs = run(session.start(world.as_user("camille")))

    assert (mine.feedback_id, theirs.feedback_id) == (1, 2)
    assert theirs.claimed == [{"feedback_id": 1, "by": "local"}]
    assert run(world.claims.holders((), NOW)) == {1: "local", 2: "camille"}
    assert run(session.session_view(world.ctx)).feedback_id == 1  # each person's own session, untouched


def test_two_sessions_started_at_once_take_different_feedback() -> None:
    async def both() -> tuple[int | None, int | None]:
        world = World(TWO, TWO, SMS)
        mine, theirs = await asyncio.gather(session.start(world.ctx), session.start(world.as_user("camille")))
        return mine.feedback_id, theirs.feedback_id

    first, second = run(both())
    assert first is not None and second is not None and first != second


def test_leaving_a_feedback_or_stopping_frees_it_and_resuming_takes_it_back() -> None:
    world = World(SMS, TWO)
    world.start()
    world.decide("apply")  # FB-1 decided: the session moves to FB-2
    assert run(world.claims.holders((), NOW)) == {2: "local"}

    world.decide("stop")
    assert run(world.claims.holders((), NOW)) == {}  # « Arrêter »: free for the others

    view = world.resume()
    assert view.feedback_id == 2 and run(world.claims.holders((), NOW)) == {2: "local"}


def test_an_expired_claim_is_taken_and_its_old_card_is_set_aside_as_stale() -> None:
    world = World(TWO, SMS)
    mine = world.start()  # FB-1, its first card waiting
    later = world.as_user("camille")
    later = replace(later, analysis=replace(later.analysis, clock=lambda: NOW + CLAIM_TTL))
    theirs = run(session.start(later, named=[1]))
    assert theirs.feedback_id == 1  # the claim expired: FB-1 is Camille's now

    view = world.decide("apply")

    assert mine.proposal_id is not None
    assert run(world.ctx.changes.proposal(mine.proposal_id)).status == "rejected"  # never applied
    assert view.tally["stale"] == 1 and view.feedback_id != 1
    assert world.requests.rows == []


def test_a_reread_that_fails_writes_nothing_and_the_card_waits_again() -> None:
    world = World(TWO, SMS)
    first = world.start()
    saves = len(world.readings.saves)
    world.model.answer = lambda text: {"needs": "not a list"}  # the new reading never comes back whole

    view = world.decide("reread")

    assert (view.status, view.feedback_id, view.proposal_id) == ("waiting", 1, first.proposal_id)
    assert view.reread_failed and len(world.readings.saves) == saves  # the old reading stands
    assert first.proposal_id is not None
    assert run(world.ctx.changes.proposal(first.proposal_id)).status != "rejected"
    decision = GuidedDecision(proposal_id=first.proposal_id, action="apply")
    assert not run(session.decide(world.ctx, decision)).reread_failed  # the card is still answerable
