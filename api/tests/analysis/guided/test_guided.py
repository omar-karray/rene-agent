"""« Analyser avec René », the guided analysis (P7, G9 to G11), offline: the graph on fake chat models, the
in-memory stores and LangGraph's memory checkpointer, the PO's decisions through the session and the routes.
Every scenario checks the end state by code: requests, needs, the change log, the tally.

The world: five unread feedback.
- #1 and #2 say the same thing (SMS alerts): #1's need becomes a new request René wrote; once the PO accepts
  it, #2's need joins it.
- #3 is praise: nothing to place.
- #4 is flagged (a suspicious instruction): its need is read and kept, never written from (rule 11), and stays
  open, as the automated run leaves it.
- #5 holds two needs far apart (the Gantt PDF export, Asana attachments): two new requests, two proposals.
"""

import asyncio
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.analysis.guided import session
from app.analysis.guided.graph import GRAPH, GuidedDecision
from app.analysis.guided.queue import Progress, arrivals, put_next, queue_of
from app.analysis.guided.routes import get_guided_context, refuse_while_busy
from app.analysis.guided.session import Found
from app.analysis.guided.states import FeedbackFacts
from app.analysis.reading.select import UnreadFeedback
from app.changes.ops.base import EditRefused
from app.changes.ops.create import CreateArgs
from app.main import app
from tests.analysis.support.fakes import (
    FeedbackRow,
)
from tests.analysis.support.guided import FLAGGED, PRAISE, SMS, TWO, World, run

# ── The graph ───────────────────────────────────────────────────────────────────────────────────────


def test_the_graph_reads_grounds_places_and_waits_for_the_po_feedback_after_feedback() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert edges == {
        ("__start__", "load_queue"),
        ("load_queue", "pick_feedback"),
        ("pick_feedback", "read_feedback"),
        ("pick_feedback", "pause_session"),
        ("pick_feedback", "__end__"),
        ("read_feedback", "ground_needs"),
        ("read_feedback", "pause_session"),
        ("read_feedback", "await_decision"),  # « Réanalyser » failed: the card on screen waits again
        ("ground_needs", "place_needs"),
        ("ground_needs", "pause_session"),
        ("place_needs", "propose_placement"),
        ("place_needs", "pause_session"),
        ("propose_placement", "await_decision"),
        ("propose_placement", "pick_feedback"),
        ("await_decision", "apply_decision"),
        ("apply_decision", "propose_placement"),
        ("apply_decision", "read_feedback"),  # « Réanalyser »
        ("apply_decision", "pause_session"),
        ("apply_decision", "place_needs"),  # « Modifier le besoin »: the edited need placed again
        ("pause_session", "await_decision"),
        ("pause_session", "read_feedback"),
        ("pause_session", "pick_feedback"),
    }


# ── Scenarios ───────────────────────────────────────────────────────────────────────────────────────


def test_before_any_session_the_panel_shows_the_unread_count_and_nothing_is_read() -> None:
    world = World()
    view = world.view()
    assert (view.status, view.unread, view.progress) == ("idle", 5, None)
    assert world.model.calls == 0 and world.readings.needs == []


def test_start_reads_the_first_feedback_and_waits_on_its_proposal_writing_nothing_po_shaped() -> None:
    world = World()
    view = world.start()

    assert (view.status, view.feedback_id, view.step, view.steps) == ("waiting", 1, 1, 1)
    assert view.progress is not None and (view.progress.total, view.progress.taken) == (5, 1)
    card = world.card()
    assert (card.operation, card.status) == ("create", "waiting")
    assert card.detail.subject.title == "Notifications par SMS"
    assert card.annex["needs"][0]["feedback_key"].startswith("FB-")
    assert card.annex["generated_by"]["run_id"] == 1  # the step's run wrote it: the card's provenance chip
    assert card.annex["generated_by"]["prompts"] == ["write_requests"]
    assert world.requests.rows == [] and world.changes_store.entries == []  # nothing until the PO decides
    assert world.readings.rows[1].read and not world.readings.rows[2].read  # one feedback read, not the queue
    assert len(world.runs.runs) == 1 and world.runs.runs[1]["stats"]["status"] == "waiting"


def test_accept_creates_the_request_then_the_same_need_elsewhere_joins_it() -> None:
    world = World()
    world.start()
    view = world.decide("apply")

    assert world.titles() == {"Notifications par SMS": world.need_of(1)}
    (row,) = world.requests.rows
    assert row.po_kept_at is not None  # the PO accepted it: a reset keeps it
    (entry,) = world.changes_store.entries
    assert (entry.actor, entry.via, entry.operation) == ("rene", "screen", "create")

    assert (view.status, view.feedback_id) == ("waiting", 2)
    card = world.card()
    assert card.operation == "place" and card.detail.destination.title == "Notifications par SMS"
    world.decide("apply")
    assert world.titles() == {"Notifications par SMS": world.need_of(1) + world.need_of(2)}
    assert world.view().tally["applied"] == 2


def test_edit_gives_the_new_request_the_po_s_title_and_a_place_cannot_be_edited() -> None:
    world = World()
    world.start()
    world.decide("edit", title="Alertes SMS de retard")
    (row,) = world.requests.rows
    assert (row.title, row.po_title) == ("Notifications par SMS", "Alertes SMS de retard")
    assert world.view().tally["edited"] == 1

    with pytest.raises(EditRefused):  # #2's card places a need: nothing to edit
        world.decide("edit", title="Autre titre")
    assert world.view().proposal_id is not None and len(world.changes_store.entries) == 1


def test_reject_writes_nothing_and_the_next_feedback_gets_its_own_proposal() -> None:
    world = World()
    world.start()
    view = world.decide("reject")

    assert world.requests.rows == [] and world.changes_store.entries == []
    assert (view.feedback_id, world.card().operation) == (2, "create")  # no saved request to join
    assert view.tally["rejected"] == 1
    assert [n.id for n in run(world.requests.open_needs())] == world.need_of(1) + world.need_of(2)


def test_skip_keeps_the_rest_of_the_feedback_for_later_and_it_comes_back_partial() -> None:
    world = World(TWO, SMS)
    view = world.start()
    assert (view.feedback_id, view.step, view.steps) == (1, 1, 2)  # two needs far apart: two requests

    view = world.decide("skip")
    assert (view.feedback_id, view.tally["skipped"]) == (2, 1)
    assert world.requests.rows == []
    assert [e.operation for e in world.changes_store.entries] == ["release", "release"]  # each need, logged
    assert world.changes_store.tables.later == set(world.need_of(1))  # both kept « plus tard »
    assert [n.id for n in run(world.requests.open_needs(feedback_ids=[1]))] == world.need_of(1)
    assert world.state(1) == "partial"
    statuses = [p.status for p in world.changes_store.tables.proposals.values()]
    assert statuses == ["rejected", "waiting"]  # the second of #1 was never proposed; #2's waits


def test_stop_pauses_with_the_proposal_waiting_and_resume_comes_back_to_it() -> None:
    world = World()
    first = world.start().proposal_id
    view = world.decide("stop")

    assert (view.status, view.proposal_id) == ("paused", first)
    assert view.pause is not None and view.pause.reason == "po"
    assert world.card().status == "waiting" and world.requests.rows == []
    calls = world.model.calls

    view = world.resume()
    assert (view.status, view.proposal_id, view.feedback_id) == ("waiting", first, 1)
    assert world.model.calls == calls  # nothing read again
    world.decide("apply")
    assert list(world.titles()) == ["Notifications par SMS"]


def test_a_double_resume_applies_once_and_an_old_card_resumes_nothing() -> None:
    world = World()
    first = world.start().proposal_id
    world.decide("apply", first)
    again = world.decide("apply", first)  # the same click, twice

    assert len(world.changes_store.entries) == 1 and len(world.requests.rows) == 1
    assert (again.feedback_id, again.tally["applied"]) == (2, 1)
    assert again.proposal_id != first and world.card().status == "waiting"
    assert world.resume().status == "waiting"  # not paused: resume does nothing


def test_a_flagged_feedback_is_read_never_written_from_and_its_need_stays_open() -> None:
    world = World(FLAGGED, SMS)
    view = world.start()

    assert view.feedback_id == 2  # #1 left nothing to propose: the session went on by itself
    (flagged,) = [s for s in view.seen if s["feedback_id"] == 1]
    assert flagged["proposals"] == 0 and flagged["notes"] == ["flagged", "flagged_only"]
    assert world.readings.rows[1].columns["suspicious_instruction"] is True
    assert [n.id for n in run(world.requests.open_needs(feedback_ids=[1]))] == world.need_of(1)
    assert all("budgets" not in plan for plan in world.model.plans)  # its words never reached a writer
    assert world.card().detail.subject.title == "Notifications par SMS"


def test_feedback_with_nothing_to_propose_pass_by_a_few_at_a_time_then_the_queue_is_done() -> None:
    world = World(PRAISE, PRAISE, PRAISE, PRAISE)
    view = world.start()
    assert (view.status, view.pause.reason if view.pause else None) == ("paused", "quiet")
    assert view.progress is not None and view.progress.taken == 3
    assert [s["notes"] for s in view.seen] == [["nothing_to_place"]] * 3

    view = world.resume()
    assert (view.status, view.unread, view.feedback_id) == ("done", 0, None)
    assert view.progress is not None and view.progress.left == 0


def test_the_model_server_down_pauses_on_the_feedback_and_resume_reads_it_again() -> None:
    world = World()
    world.model.down = True
    view = world.start()
    assert (view.status, view.feedback_id) == ("paused", 1)
    assert view.pause is not None and view.pause.reason == "provider"
    assert not world.readings.rows[1].read

    world.model.down = False
    view = world.resume()
    assert (view.status, view.feedback_id, world.card().operation) == ("waiting", 1, "create")


def test_a_done_session_starts_again_over_what_is_unread_now() -> None:
    world = World(PRAISE)
    assert world.start().status == "done"
    world.readings.rows[2] = FeedbackRow(UnreadFeedback(2, "email", SMS, "m-2"))
    view = world.start()
    assert (view.status, view.feedback_id, view.tally["applied"]) == ("waiting", 2, 0)
    assert view.progress is not None and view.progress.total == 1


def _new(*ids: int) -> list[FeedbackFacts]:
    return [FeedbackFacts(i, read=False) for i in ids]


def test_the_queue_is_oldest_first_with_the_feedback_it_starts_on_ahead() -> None:
    facts = _new(7, 3, 5)
    assert queue_of(facts) == [3, 5, 7]
    assert queue_of(facts, first=7) == [7, 3, 5]
    assert queue_of(facts, first=9) == [3, 5, 7]  # unknown: not queued


def test_arrivals_are_the_new_feedback_the_queue_does_not_hold_yet() -> None:
    facts = _new(9, 3, 5)
    assert arrivals(facts, [3, 5]) == [9]
    assert arrivals(facts, [3, 5, 9]) == []  # a failed reading stays new: never taken twice


def test_a_feedback_that_arrives_during_a_session_joins_its_queue() -> None:
    world = World(SMS)
    assert world.start().progress == Progress(total=1, taken=1, left=0)
    world.readings.rows[2] = FeedbackRow(UnreadFeedback(2, "email", SMS, "m-2"))  # received meanwhile

    view = world.decide("apply")

    assert (view.status, view.feedback_id) == ("waiting", 2)  # taken at the queue's end, no new session
    assert view.progress == Progress(total=2, taken=2, left=0) and view.tally["applied"] == 1


def test_a_session_started_on_a_feedback_reads_it_first_then_the_others_oldest_first() -> None:
    world = World()
    view = run(session.start(world.ctx, first=5))
    assert (view.status, view.feedback_id) == ("waiting", 5)
    assert view.progress is not None and (view.progress.total, view.progress.taken) == (5, 1)
    assert world.readings.rows[5].read and not world.readings.rows[1].read


def test_what_rene_found_in_each_feedback_is_counted_for_him_to_say_it() -> None:
    world = World(TWO, PRAISE)
    view = world.start()
    assert (view.feedback_id, view.step, view.steps) == (1, 1, 2)
    assert view.seen[0] == {
        "feedback_id": 1,
        "proposals": 2,
        "notes": [],
        "needs": 2,
        "joins": 0,
        "creates": 2,
        "kind": "need",  # a feature and a bug: a need
    }
    world.decide("apply")
    done = world.decide("apply")
    assert done.status == "done"
    assert done.found == Found(feedback=2, needs=2, joins=0, creates=2)  # the praise: taken, nothing found


def test_put_next_takes_a_named_feedback_after_the_current_one_never_twice() -> None:
    assert put_next([1, 2, 3, 4], 1, 4) == [1, 4, 2, 3]  # moved up
    assert put_next([1, 2, 3], 1, 9) == [1, 9, 2, 3]  # not queued yet: added
    assert put_next([1, 2, 3], 2, 1) == [1, 2, 3]  # already taken: not taken twice
    assert put_next([1, 2, 3], 1, 2) == [1, 2, 3]  # already next


def test_a_feedback_named_while_a_card_waits_is_taken_right_after_it() -> None:
    world = World(TWO, SMS, PRAISE, SMS)
    world.start()  # FB-1, two proposals

    view = world.decide("apply", next=4)

    assert (view.feedback_id, view.step) == (1, 2)  # FB-1's second proposal first: its feedback is not left
    view = world.decide("reject")
    assert view.feedback_id == 4  # then the one she named, before FB-2 and FB-3


def test_reanalyser_reads_the_feedback_again_and_proposes_again() -> None:
    world = World(TWO, SMS)
    first = world.start()
    saves, calls = len(world.readings.saves), world.model.calls

    view = world.decide("reread")

    assert (view.status, view.feedback_id, view.step, view.steps) == ("waiting", 1, 1, 2)
    assert view.proposal_id != first.proposal_id
    assert world.model.calls > calls  # read again: a model call
    assert len(world.readings.saves) == saves + 1  # a new reading saved: its needs replaced
    assert view.tally["reread"] == 1 and view.found.feedback == 1  # the same feedback, counted once
    assert run(world.ctx.changes.proposal(first.proposal_id)).status == "rejected"
    assert world.requests.rows == []


def test_reanalyser_on_a_feedback_whose_reading_is_the_po_s_proposes_its_open_needs_again() -> None:
    world = World(TWO, SMS)
    world.start()
    saves = len(world.readings.saves)
    world.readings.frozen.add(1)  # she kept one of its needs: its reading is hers

    view = world.decide("reread")

    assert sum(world.readings.saves[saves:]) == 0  # not read again: no reading written
    assert view.notes == ["kept"] and (view.feedback_id, view.step) == (1, 1)


def test_the_reading_is_said_before_it_starts() -> None:
    told: list[int] = []

    async def listen(feedback_id: int) -> None:
        told.append(feedback_id)

    world = World(PRAISE, SMS)
    world.ctx = replace(world.ctx, on_reading=listen)
    world.start()
    assert told == [1, 2]  # the praise read, nothing to propose, then FB-2


def test_a_step_driven_from_the_chat_gives_its_cards_that_conversation() -> None:
    """L7.1: a guided card belongs to the conversation that drove the step; from the Flux panel, to none."""
    chat = World(SMS)
    chat.changes_store.tables.threads.add("chat-guided")
    chat.ctx = replace(chat.ctx, thread_id="chat-guided")
    chat.start()
    assert chat.card().thread_id == "chat-guided"

    panel = World(SMS)
    panel.start()
    assert panel.card().thread_id is None


def test_a_card_the_po_made_on_a_page_is_counted_done_never_stale() -> None:
    """ADR-117 (5): the PO makes on a page the request the card proposes (her own title): the card closes
    « déjà fait par vous » and the session counts it `done`."""
    world = World(SMS)
    view = world.start()
    assert view.proposal_id is not None
    proposed = world.changes_store.tables.proposals[view.proposal_id].payload
    page = CreateArgs(
        kind=proposed["kind"], title="Alertes SMS", description="Sur la page.", needs=proposed["needs"]
    )
    run(world.ctx.changes.apply_now(page))
    assert world.card().status == "done"

    after = world.decide("apply", proposal_id=view.proposal_id)

    assert after.tally["done"] == 1 and after.tally["applied"] == 0


# ── Rev 2 layer 0: the beta's failures, expected to fail until their layer (strict: unmark them then) ────
# Thread 99da089d. A step that dies is simulated where the reread runs: `on_reading` is called inside
# `read_feedback`, after `apply_decision`'s checkpoint.


async def _killed(feedback_id: int) -> None:
    raise RuntimeError(f"the step died while reading FB-{feedback_id} again")


def test_a_reread_that_dies_after_its_checkpoint_is_not_done_and_resumes() -> None:
    """« Réanalyser » gave no answer at all: the reread's step died after its checkpoint, the session saw no
    interrupt waiting and read it as `done` (`session.view_of`), and « Reprendre » did nothing (not paused).
    Rev 2: the session reads `snapshot.next`, says the step crashed, and resumes it."""
    world = World(TWO, SMS)
    world.start()
    world.ctx = replace(world.ctx, on_reading=_killed)
    with suppress(RuntimeError):  # rev 2 may answer with the crash instead of raising it
        world.decide("reread")
    world.ctx = replace(world.ctx, on_reading=None)

    assert world.view().status != "done"
    view = world.resume()
    assert (view.status, view.feedback_id) == ("waiting", 1)  # FB-1 read again, its card waiting
    assert all("stats" in row for row in world.runs.runs.values())  # every step's run row closed


def test_a_named_feedback_already_read_is_taken_again() -> None:
    """`/analyser FB-885` answered « tous sont déjà lus »: the queue takes unread feedback only, so a named
    one already read was dropped (`queue.queue_of`). Rev 2: the queue accepts the feedback the PO names even
    when read (the chat asks « je le réanalyse ? » first, layer 4a)."""
    world = World(SMS, PRAISE)
    world.start()
    world.decide("reject")  # FB-1 read, its need left open; FB-2 is praise: the queue is done
    assert world.view().status == "done"

    view = run(session.start(world.ctx, first=1))
    assert (view.status, view.feedback_id) == ("waiting", 1)


# ── Rev 2 layer 0, L1.4: the cancellation test ────────────────────────────────────────────────────────


def test_a_reread_step_cancelled_midway_resumes_and_is_never_read_as_done() -> None:
    """The chat turn that runs a guided step is cancelled (the PO stops it, the connection drops, the server
    restarts) while the step reads a feedback again. Today `CancelledError` is not an `Exception`: the step's
    run row is never closed, and the session, checkpointed after `apply_decision`, reads as `done`. Rev 2: the
    step is shielded from the turn or seen as crashed; either way it is not `done`, it resumes to the
    feedback's card, and every run row is closed."""

    async def scenario() -> None:
        world = World(TWO, SMS)
        first = await session.start(world.ctx)
        assert first.proposal_id is not None
        reading, gate = asyncio.Event(), asyncio.Event()

        async def held(feedback_id: int) -> None:
            reading.set()
            await gate.wait()  # the reread is under way when the turn is cancelled

        stepped = replace(world.ctx, on_reading=held)
        decision = GuidedDecision(proposal_id=first.proposal_id, action="reread")
        turn = asyncio.create_task(session.decide(stepped, decision))
        await reading.wait()
        turn.cancel()
        with suppress(asyncio.CancelledError):
            await turn
        gate.set()
        others = [t for t in asyncio.all_tasks() if t is not asyncio.current_task()]
        await asyncio.gather(*others, return_exceptions=True)  # a shielded step ends on its own

        view = await session.session_view(world.ctx)
        assert view.status != "done"
        if view.status != "waiting":
            view = await session.resume(world.ctx)
        assert (view.status, view.feedback_id) == ("waiting", 1)
        assert all("stats" in row for row in world.runs.runs.values())

    run(scenario())


# ── The routes ──────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def api() -> Iterator[tuple[TestClient, World]]:
    world = World()
    app.dependency_overrides[get_guided_context] = lambda: world.ctx
    app.dependency_overrides[refuse_while_busy] = lambda: None
    yield TestClient(app), world
    app.dependency_overrides.pop(get_guided_context, None)
    app.dependency_overrides.pop(refuse_while_busy, None)


def test_the_panel_s_endpoints_start_decide_stop_and_resume(api: tuple[TestClient, World]) -> None:
    client, world = api
    assert client.get("/analysis/guided").json()["status"] == "idle"

    started = client.post("/analysis/guided/start").json()
    assert (started["status"], started["feedback_id"]) == ("waiting", 1)
    first = started["proposal_id"]

    refused = client.post(
        "/analysis/guided/decision", json={"proposal_id": first, "action": "edit", "title": " "}
    )
    assert refused.status_code == 422 and refused.json()["detail"].startswith("empty")
    assert (
        client.post("/analysis/guided/decision", json={"proposal_id": first, "action": "edit"}).status_code
        == 422
    )

    paused = client.post("/analysis/guided/decision", json={"proposal_id": first, "action": "stop"}).json()
    assert paused["status"] == "paused" and paused["pause"]["reason"] == "po"
    assert client.post("/analysis/guided/resume").json()["proposal_id"] == first

    applied = client.post("/analysis/guided/decision", json={"proposal_id": first, "action": "apply"}).json()
    assert (applied["feedback_id"], applied["tally"]["applied"]) == (2, 1)
    assert len(world.requests.rows) == 1


def test_the_start_route_takes_the_feedback_to_begin_with(api: tuple[TestClient, World]) -> None:
    client, _ = api
    assert client.post("/analysis/guided/start", json={"first": 0}).status_code == 422
    assert client.post("/analysis/guided/start", json={"first": 2, "x": 1}).status_code == 422
    started = client.post("/analysis/guided/start", json={"first": 2}).json()
    assert (started["status"], started["feedback_id"]) == ("waiting", 2)
