"""The two-step analysis (ADR-127, the analysis-flow boards 3 to 6): a feedback's needs settled first (step
1), then where each goes, one route per need on one card (step 2). Offline: in-memory stores, the fake
model."""

import pytest
from fastapi.testclient import TestClient

from app.analysis.guided import session
from app.analysis.guided.graph import GRAPH, StageAnswer
from app.analysis.guided.routes import get_guided_context, get_request_store, refuse_while_busy
from app.analysis.guided.routing import RouteChoice, RouteRefused
from app.assistant.guided.drive import Driven
from app.assistant.guided.lines import stage_lines, stage_of
from app.changes.asides import asides_of
from app.changes.ops.base import OperationArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.judge_need import JudgeNeedArgs
from app.changes.ops.release import ReleaseArgs
from app.main import app
from tests.analysis.support.guided import FLAGGED, SMS, TWO, World, run


def test_the_graph_reads_grounds_then_waits_on_the_needs_then_on_their_routes() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert edges == {
        ("__start__", "load_queue"),
        ("load_queue", "pick_feedback"),
        ("pick_feedback", "read_feedback"),
        ("pick_feedback", "pause_session"),
        ("pick_feedback", "__end__"),
        ("read_feedback", "ground_needs"),
        ("read_feedback", "pause_session"),
        ("read_feedback", "await_decision"),  # « Réanalyser » failed on a parked card: it waits again
        ("read_feedback", "await_needs"),  # « Réanalyser » failed: the needs card waits again
        ("ground_needs", "show_needs"),
        ("ground_needs", "pause_session"),
        ("ground_needs", "place_needs"),  # the one-proposal path (its tests)
        # the two steps
        ("show_needs", "await_needs"),
        ("show_needs", "pick_feedback"),  # nothing to settle
        ("await_needs", "settle_needs"),
        ("settle_needs", "route_needs"),
        ("settle_needs", "read_feedback"),  # « Réanalyser »
        ("settle_needs", "pick_feedback"),  # « Plus tard », « Sortir le retour de l'analyse »
        ("settle_needs", "pause_session"),  # « Arrêter »
        ("route_needs", "explain_routes"),  # René's why under each route (one call), then the card waits
        ("explain_routes", "await_routes"),
        ("route_needs", "pick_feedback"),  # every need settled meanwhile
        ("route_needs", "pause_session"),  # the model server stopped answering
        ("await_routes", "settle_routes"),
        ("settle_routes", "await_routes"),  # a need's route chosen
        ("settle_routes", "pick_feedback"),  # « Plus tard »
        ("settle_routes", "pause_session"),  # « Valider »: the end line, then « Retour suivant »
        # the one-proposal path, for the sessions parked on its card
        ("place_needs", "propose_placement"),
        ("place_needs", "pause_session"),
        ("propose_placement", "await_decision"),
        ("propose_placement", "pick_feedback"),
        ("await_decision", "apply_decision"),
        ("apply_decision", "propose_placement"),
        ("apply_decision", "read_feedback"),
        ("apply_decision", "pause_session"),
        ("apply_decision", "place_needs"),
        ("pause_session", "await_decision"),
        ("pause_session", "read_feedback"),
        ("pause_session", "pick_feedback"),
        ("pause_session", "await_needs"),
        ("pause_session", "await_routes"),
    }


def test_step_one_shows_the_needs_and_writes_nothing() -> None:
    world = World(TWO)
    view = world.start()

    assert (view.status, view.stage, view.feedback_id, view.proposal_id) == ("waiting", "needs", 1, None)
    assert view.seen[0]["needs"] == 2 and view.seen[0].get("kind") == "need"
    assert world.requests.rows == [] and world.changes_store.entries == []
    assert world.model.plans == []  # no request written before the needs are settled


def test_step_two_routes_each_need_on_one_card_and_validating_applies_them_as_renes() -> None:
    world = World(TWO)
    world.start()
    gantt, asana = world.need_of(1)

    view = world.answer("validate")
    assert (view.status, view.stage) == ("waiting", "routes")
    assert [(r.need, r.n, r.suggested.to, r.suggested.kind) for r in view.routes] == [
        (gantt, 1, "new", "feature"),
        (asana, 2, "new", "bug"),
    ]
    assert [d.title for d in view.drafted] == [
        "Exporter le Gantt complet en PDF",
        "Reprendre les pièces jointes Asana",
    ]
    assert world.requests.rows == []  # still nothing until « Valider »

    done = world.answer("validate")
    assert (done.status, done.pause and done.pause.reason) == ("paused", "between")
    assert world.titles() == {
        "Exporter le Gantt complet en PDF": [gantt],
        "Reprendre les pièces jointes Asana": [asana],
    }
    routed = done.seen[0]["routed"]
    assert [(r["n"], r["to"], r["by"], r["done"]) for r in routed] == [
        (1, "new", "rene", True),
        (2, "new", "rene", True),
    ]
    assert done.tally["applied"] == 2
    assert {e.actor for e in world.changes_store.entries} == {"rene"}  # his, the PO validated them


def test_validating_the_routes_pauses_between_feedback_and_retour_suivant_takes_the_next() -> None:
    world = World(SMS, SMS)
    world.start()
    world.answer("validate")
    between = world.answer("validate")

    assert (between.status, between.pause and between.pause.reason) == ("paused", "between")
    assert between.next_feedback == 2 and between.stage is None

    second = world.resume()
    assert (second.status, second.stage, second.feedback_id) == ("waiting", "needs", 2)
    routes = world.answer("validate").routes
    first_request = world.requests.rows[0].id
    assert [(r.suggested.to, r.suggested.request, r.near) for r in routes] == [
        ("request", first_request, first_request)
    ]


def test_the_pos_routes_are_kept_beside_renes_and_applied_as_theirs() -> None:
    world = World(TWO)
    world.start()
    gantt, asana = world.need_of(1)
    world.answer("validate")

    view = world.answer("route", RouteChoice(need=asana, to="later"))
    assert (view.stage, view.routes[1].suggested.to, view.routes[1].final.to) == ("routes", "new", "later")
    view = world.answer("route", RouteChoice(need=gantt, to="new", title="Le Gantt en PDF"))
    assert view.routes[0].chosen is not None and view.routes[0].final.title == "Le Gantt en PDF"

    done = world.answer("validate")
    assert world.titles() == {"Le Gantt en PDF": [gantt]}  # René's draft, the PO's title over his
    assert world.changes_store.tables.later == {asana}
    assert (done.tally["edited"], done.tally["later"]) == (1, 1)  # each route counted once, the PO's
    assert world.state(1) == "partial"


def test_a_route_chosen_back_to_renes_is_his_again() -> None:
    world = World(TWO)
    world.start()
    gantt, _ = world.need_of(1)
    world.answer("validate")
    world.answer("route", RouteChoice(need=gantt, to="later"))

    view = world.answer("route", RouteChoice(need=gantt, to="new"))
    assert view.routes[0].chosen is None and view.routes[0].by_rene


def test_a_route_for_a_need_not_on_the_card_is_refused_before_anything_runs() -> None:
    world = World(TWO)
    world.start()
    world.answer("validate")
    with pytest.raises(RouteRefused):
        world.answer("route", RouteChoice(need=999, to="later"))


def test_plus_tard_on_step_one_keeps_every_need_for_later_and_the_feedback_comes_back_partial() -> None:
    world = World(TWO, SMS)
    world.start()
    view = world.answer("later")

    assert set(world.need_of(1)) == world.changes_store.tables.later
    assert world.state(1) == "partial"
    assert (view.stage, view.feedback_id, view.tally["skipped"]) == ("needs", 2, 1)


def test_sortir_le_retour_takes_the_feedback_out_of_the_analysis() -> None:
    world = World(TWO, SMS)
    world.start()
    view = world.answer("exclude")

    assert world.state(1) == "excluded"
    assert (view.stage, view.feedback_id) == ("needs", 2)


def test_arreter_on_a_step_pauses_and_reprendre_comes_back_to_the_same_card() -> None:
    world = World(TWO)
    world.start()
    world.answer("validate")
    paused = world.answer("stop")
    assert (paused.status, paused.pause and paused.pause.reason) == ("paused", "po")

    back = world.resume()
    assert (back.status, back.stage, back.feedback_id) == ("waiting", "routes", 1)


def test_an_answer_to_a_card_no_longer_on_screen_resumes_nothing() -> None:
    world = World(TWO)
    world.start()
    world.answer("validate")
    stale = StageAnswer(feedback_id=1, stage="needs", action="validate")

    view = run(session.decide(world.ctx, stale))
    assert view.stage == "routes" and world.requests.rows == []


def test_a_flagged_feedbacks_needs_wait_for_later_with_renes_reason() -> None:
    world = World(FLAGGED)
    world.start()
    (need,) = world.need_of(1)
    view = world.answer("validate")
    assert [(r.suggested.to, r.suggested.why) for r in view.routes] == [("later", "flagged")]
    assert world.model.plans == []  # no model writes from its words (rule 11)

    world.answer("validate")
    release = next(e for e in world.changes_store.entries if e.operation == "release")
    aside = asides_of([(release.targets, release.actor, release.after)])[need]
    assert (aside.by, aside.why) == ("rene", "flagged")


def test_a_stage_answer_fits_its_step() -> None:
    with pytest.raises(ValueError):
        StageAnswer(feedback_id=1, stage="needs", action="route")
    with pytest.raises(ValueError):
        StageAnswer(feedback_id=1, stage="routes", action="exclude")


def test_the_panels_route_answers_a_steps_card() -> None:
    world = World(TWO)
    world.start()
    app.dependency_overrides[get_guided_context] = lambda: world.ctx
    app.dependency_overrides[refuse_while_busy] = lambda: None
    try:
        client = TestClient(app)
        body = {"feedback_id": 1, "stage": "needs", "action": "validate"}
        answered = client.post("/analysis/guided/decision", json=body)
        assert answered.status_code == 200, answered.text
        assert answered.json()["stage"] == "routes"
        refused = {
            "feedback_id": 1,
            "stage": "routes",
            "action": "route",
            "route": {"need": 999, "to": "later"},
        }
        assert client.post("/analysis/guided/decision", json=refused).status_code == 422
    finally:
        app.dependency_overrides.pop(get_guided_context, None)
        app.dependency_overrides.pop(refuse_while_busy, None)


# ── Step 2 sees every need still in play (owner's report, 2026-12-14) ─────────────────────────────────


def _page(world: World, args: OperationArgs) -> None:
    """The PO's change on a page (the panel's `POST /changes`), while the step's card waits."""
    run(world.ctx.changes.apply_now(args))


def test_a_need_edited_on_a_page_before_valider_still_gets_its_route() -> None:
    """A panel edit drops the need's vector (here no embedder at the change): step 2 embeds it again, in
    process, before it reads the needs, so the need is routed, never silently dropped (FB-948)."""
    world = World(SMS)
    world.start()
    (sms,) = world.need_of(1)
    _page(world, EditNeedArgs(need=sms, statement="Alertes de retard par SMS"))

    view = world.answer("validate")
    assert (view.stage, [r.need for r in view.routes]) == ("routes", [sms])
    assert all(n.vector is not None for n in world.readings.needs_of(1))


def test_a_need_the_documentation_answers_gets_an_answered_line_and_valider_writes_nothing_for_it() -> None:
    world = World(TWO)
    world.start()
    gantt, asana = world.need_of(1)
    _page(world, JudgeNeedArgs(need=asana, resolution="exists"))

    view = world.answer("validate")
    assert [(r.need, r.suggested.to, r.suggested.resolution) for r in view.routes] == [
        (gantt, "new", None),
        (asana, "answered", "exists"),
    ]
    assert len(world.model.plans) == 1 and "Asana" not in world.model.plans[0]  # no model writes for it
    assert "Asana" not in world.model.cards[0]  # nor explains it: code's reason stands

    done = world.answer("validate")
    assert world.titles() == {"Exporter le Gantt complet en PDF": [gantt]}
    assert asana not in world.changes_store.tables.later and asana not in world.requests.excluded
    routed = done.seen[0]["routed"]
    assert [(r["n"], r["to"], r["done"], r.get("resolution")) for r in routed] == [
        (1, "new", True, None),
        (2, "answered", True, "exists"),
    ]
    assert done.tally["applied"] == 1  # the answered need is no decision: not counted
    assert stage_lines({"told": "routes_validated", "routed": routed, "feedback_id": 1}) == [
        "C'est fait : le besoin 1 ouvre REQ-1, le besoin 2 reste sans demande : déjà possible."
    ]


def test_the_po_may_route_an_answered_need_to_a_request_and_back_to_renes() -> None:
    world = World(TWO)
    world.start()
    gantt, asana = world.need_of(1)
    _page(world, JudgeNeedArgs(need=asana, resolution="shipped"))
    world.answer("validate")

    view = world.answer("route", RouteChoice(need=asana, to="new", title="Pièces jointes Asana"))
    assert view.routes[1].final.to == "new" and not view.routes[1].by_rene
    back = world.answer("route", RouteChoice(need=asana, to="answered"))
    assert back.routes[1].by_rene and back.routes[1].final.resolution == "shipped"
    with pytest.raises(RouteRefused):  # « answered » is the documentation's, never a route of the PO's own
        world.answer("route", RouteChoice(need=gantt, to="answered"))

    world.answer("route", RouteChoice(need=asana, to="new", title="Pièces jointes Asana"))
    world.answer("validate")
    assert world.titles() == {"Exporter le Gantt complet en PDF": [gantt], "Pièces jointes Asana": [asana]}


def test_a_card_of_answered_needs_only_makes_no_model_call() -> None:
    world = World(SMS)
    world.start()
    (sms,) = world.need_of(1)
    _page(world, JudgeNeedArgs(need=sms, resolution="exists"))

    view = world.answer("validate")
    assert [(r.suggested.to, r.why) for r in view.routes] == [("answered", None)]
    assert world.model.plans == [] and world.model.cards == []
    done = world.answer("validate")
    assert stage_lines({"told": "routes_validated", "routed": done.seen[0]["routed"], "feedback_id": 1}) == [
        "Rien à ranger : le besoin 1 reste sans demande : déjà possible."
    ]


def test_when_every_need_was_settled_on_a_page_rene_says_so_instead_of_ending_silently() -> None:
    world = World(SMS, TWO)
    world.start()
    (sms,) = world.need_of(1)
    _page(world, ReleaseArgs(need=sms, choice="excluded"))

    view = world.answer("validate")
    assert (view.stage, view.feedback_id) == ("needs", 2)  # the next feedback's step 1
    first = next(s for s in view.seen if s["feedback_id"] == 1)
    assert "settled_meanwhile" in first["notes"]
    before = run(session.session_view(world.ctx)).model_copy(update={"stage": "needs", "feedback_id": 1})
    told = stage_of(Driven(move="validate", before=before, view=view))
    assert told is not None and stage_lines(told) == [
        "Plus rien à ranger pour FB-1 : ses besoins ont été rangés entre-temps."
    ]


def test_a_need_moved_on_a_page_while_the_routes_card_waits_is_not_applied() -> None:
    """René's route was written before the PO moved the need: « Valider » never applies it (a `place` would
    move it out of the request the PO chose); it is counted stale and said so."""
    world = World(TWO)
    world.start()
    gantt, asana = world.need_of(1)
    world.answer("validate")
    _page(world, ReleaseArgs(need=gantt, choice="excluded"))

    done = world.answer("validate")
    assert world.titles() == {"Reprendre les pièces jointes Asana": [asana]}
    assert gantt in world.requests.excluded  # the PO's choice stands
    routed = {r["need"]: r for r in done.seen[0]["routed"]}
    assert (routed[gantt]["done"], routed[asana]["done"]) == (False, True)
    assert done.tally["stale"] == 1


def test_the_panels_routes_card_reads_codes_routes_for_one_feedback_with_no_session() -> None:
    world = World(TWO)
    world.start()
    world.answer("validate")
    world.answer("validate")  # both needs in their new requests now
    gantt, asana = world.need_of(1)
    plans, cards = len(world.model.plans), len(world.model.cards)
    app.dependency_overrides[get_request_store] = lambda: world.requests
    try:
        got = TestClient(app).get("/analysis/routes/1")
    finally:
        app.dependency_overrides.pop(get_request_store, None)
    assert got.status_code == 200, got.text
    lines = got.json()["routes"]
    assert [(r["need"], r["suggested"]["to"], r["request"], r["alone"]) for r in lines] == [
        (gantt, "request", world.requests.rows[0].id, True),  # « reste dans REQ-n », its only need
        (asana, "request", world.requests.rows[1].id, True),
    ]
    assert (len(world.model.plans), len(world.model.cards)) == (plans, cards)  # the read made no model call
