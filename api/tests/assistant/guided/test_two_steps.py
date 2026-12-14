"""The two-step analysis in René's chat (ADR-127, the analysis-flow board 5): the needs card, then the routes
card, answered by the card's buttons or the same typed words, each step's line written by code, no model call;
a need's change made on the card or the panel told back by code (`note`)."""

import asyncio

import pytest
from pydantic import ValidationError

from app.analysis.guided.routing import RouteChoice
from app.assistant.guided.moves import GuidedButton
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.release import ReleaseArgs
from tests.analysis.support.guided import SMS, TWO
from tests.assistant.guided.test_guided import chat_on


def test_analyser_opens_on_the_needs_card_and_says_what_it_found() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")

    step = chat.step()
    assert (step["view"]["status"], step["view"]["stage"], step["view"]["feedback_id"]) == (
        "waiting",
        "needs",
        1,
    )
    assert "J'ai analysé FB-1 : j'y trouve 2 besoins." in chat.text()
    assert "Relisez-les" in chat.text()
    assert chat.model.seen == []  # code's step, no chat-model call


def test_oui_validates_the_needs_then_the_routes_and_the_end_line_says_each_need() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")

    chat.ask("oui")
    assert chat.step()["view"]["stage"] == "routes"
    assert chat.text().startswith("Besoins validés : 2. Voici où je propose de les ranger.")
    assert chat.step()["story"]["stage"]["told"] == "needs_validated"

    chat.ask("oui")
    rows = chat.world.requests.rows
    assert chat.text().startswith(
        f"C'est fait : le besoin 1 ouvre REQ-{rows[0].id}, le besoin 2 ouvre REQ-{rows[1].id}."
    )
    assert chat.step()["view"]["pause"]["reason"] == "between"
    assert chat.model.seen == []


def test_the_cards_buttons_name_their_feedback_and_step() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")
    gantt, asana = chat.world.need_of(1)
    chat.press("Valider les besoins", action="validate", feedback_id=1, stage="needs")

    chat.press(
        "Plus tard",
        action="route",
        feedback_id=1,
        stage="routes",
        route=RouteChoice(need=asana, to="later"),
    )
    assert chat.text().startswith("Besoin 2 : plus tard, selon vous.")

    stale = chat.press("Valider", action="validate", feedback_id=1, stage="needs")  # the step went on
    assert stale is not None and chat.step()["refused"] == "not_on_screen"

    chat.press("Valider les 2", action="validate", feedback_id=1, stage="routes")
    assert chat.world.changes_store.tables.later == {asana}
    assert chat.world.titles() == {"Exporter le Gantt complet en PDF": [gantt]}


def test_retour_suivant_takes_the_next_feedback_after_the_end_line() -> None:
    chat = chat_on(SMS, SMS)
    chat.ask("/analyser")
    chat.ask("oui")
    chat.ask("oui")

    chat.ask("Retour suivant")
    assert (chat.step()["view"]["stage"], chat.step()["view"]["feedback_id"]) == ("needs", 2)


def test_arreter_la_after_the_end_line_leaves_the_session_between_two_feedback_until_retour_suivant() -> None:
    chat = chat_on(SMS, SMS)
    chat.ask("/analyser")
    chat.ask("oui")
    chat.ask("oui")

    chat.press("Arrêter là", action="stop")
    assert chat.step()["refused"] is None
    assert chat.step()["view"]["pause"]["reason"] == "between"
    assert "D'accord, on s'arrête là." in chat.text()

    chat.press("Retour suivant · FB-2", action="resume")
    assert (chat.step()["view"]["stage"], chat.step()["view"]["feedback_id"]) == ("needs", 2)


def test_a_typed_non_on_a_steps_card_moves_nothing_and_asks_what_to_change() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")
    chat.ask("non")

    assert chat.step()["refused"] == "stage_word"
    assert chat.step()["view"]["stage"] == "needs"


def test_plus_tard_on_the_needs_card_keeps_the_feedback_for_later() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Plus tard")

    assert "FB-1 gardé pour plus tard : ses 2 besoins reviennent" in chat.text()
    assert chat.world.state(1) == "partial"


def test_a_needs_change_from_the_card_is_told_back_by_code_and_moves_nothing() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")
    gantt, asana = chat.world.need_of(1)
    changes = chat.world.ctx.changes
    edit = EditNeedArgs(need=gantt, statement="Exporter tout le Gantt en PDF")
    reworded = asyncio.run(changes.apply_now(edit, actor="po", via="chat"))

    chat.press("", action="note", change_id=reworded.id, n=1)
    assert chat.text().startswith("Noté : vous avez reformulé le besoin 1.")
    assert chat.step()["view"]["stage"] == "needs"  # the card stays: nothing moved

    later = asyncio.run(changes.apply_now(ReleaseArgs(need=asana, choice="later"), actor="po", via="chat"))
    chat.press("", action="note", change_id=later.id, n=2)
    assert chat.text().startswith("Besoin 2 : plus tard, selon vous. Il revient avec les besoins à traiter")
    assert chat.model.seen == []


def test_a_button_answers_a_proposal_or_a_steps_card_never_both() -> None:
    with pytest.raises(ValidationError):
        GuidedButton(action="validate")
    with pytest.raises(ValidationError):
        GuidedButton(action="later", proposal_id=3, feedback_id=1, stage="needs")
    with pytest.raises(ValidationError):
        GuidedButton(action="note", change_id=4)  # the need's number too
    assert GuidedButton(action="later", feedback_id=1, stage="needs").proposal_id is None
