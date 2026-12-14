"""« Analyser les retours » in René's chat, rev 2 layer 4a: the starts (§3.10 A), « Réanalyser » that always
answers (§3.10 C), offline on the guided session's in-memory world. Code reads every move and writes every
line; René's questions are answered by buttons (`GuidedButton`) that never depend on the PO's wording."""

import asyncio
from dataclasses import replace
from typing import Any

import pytest

from app.analysis.guided import session
from app.changes.ops.release import ReleaseArgs
from app.domain.changes import OperationRefused
from tests.analysis.support.guided import PRAISE, SMS, TWO, World
from tests.assistant.guided.test_guided import GuidedChat, chat_on, set_subject
from tests.assistant.support.chat import THREAD

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def test_a_bare_analyse_asks_new_or_partial_with_code_s_lists_and_a_button_answers() -> None:
    world = World(TWO, SMS)
    run(session.start(world.ctx, named=[1]))
    world.decide("skip")  # FB-1 kept « plus tard »: partial; FB-2 is new
    chat = GuidedChat(world)

    chat.ask("/analyser")
    assert chat.text() == (
        "1 nouveau retour et 1 retour partiel attendent (FB-2, FB-1). Je commence par les nouveaux, ou je "
        "reprends d'abord les partiels ?"
    )
    asked = chat.step()["asked"]
    assert (asked["kind"], asked["new"], asked["partial"]) == ("ask_scope", [2], [1])
    assert chat.model.seen == []

    chat.press("Les partiels", action="open", scope="partial")
    assert chat.text().startswith("Je reprends le 1 retour partiel.\n")
    assert chat.step()["scope"] == "partial" and chat.step()["view"]["feedback_id"] == 1
    assert chat.step()["asked"] is None


def test_a_typed_answer_to_the_scope_question_is_read_too() -> None:
    world = World(TWO, SMS)
    run(session.start(world.ctx, named=[1]))
    world.decide("skip")
    chat = GuidedChat(world)
    chat.ask("/analyser")
    chat.ask("les nouveaux")
    assert chat.step()["view"]["feedback_id"] == 2 and chat.text().startswith(
        "J'analyse le 1 nouveau retour."
    )


def test_named_feedback_only_in_order() -> None:
    chat = chat_on(SMS, PRAISE, SMS)
    chat.ask("/analyser FB-3 FB-1")
    assert chat.text().startswith("J'analyse FB-3 et FB-1, dans cet ordre.\nJ'ai analysé FB-3")
    view = chat.step()["view"]
    assert view["feedback_id"] == 3 and view["progress"]["total"] == 2
    assert chat.step()["feedback_ids"] == [3, 1]
    chat.ask("oui")
    chat.ask("oui")
    done = chat.step()["view"]
    assert done["status"] == "done" and done["found"]["feedback"] == 2  # FB-2 never taken


def test_a_named_feedback_that_cannot_be_taken_is_said_and_nothing_starts() -> None:
    chat = chat_on(SMS, SMS)
    chat.ask("/analyser FB-9")
    assert chat.text() == "Je ne trouve pas FB-9 : pouvez-vous vérifier le numéro ?"
    assert (chat.step()["refused"], chat.step()["feedback_ids"]) == ("not_found", [9])

    chat.world.changes_store.tables.out.add(2)
    chat.ask("/analyser FB-2")
    assert chat.text() == (
        "FB-2 est hors analyse. Souhaitez-vous que je le remette dans l'analyse pour l'analyser ?"
    )
    assert chat.step()["refused"] == "hors_analyse"

    now = chat.world.ctx.analysis.clock()
    chat.world.claims.rows[1] = ("bob", now, now)
    chat.ask("/analyser FB-1")
    assert chat.text() == (
        "FB-1 est en cours d'analyse par un autre utilisateur : réessayez quand il sera libéré."
    )
    assert run(session.session_view(chat.world.ctx)).status == "idle"  # nothing started


def test_analyser_the_same_feedback_twice_asks_then_reads_it_again() -> None:
    chat = chat_on(PRAISE, SMS)
    chat.ask("/analyser FB-1")  # a compliment: analysed at once, nothing to decide
    assert chat.step()["view"]["status"] == "done"

    chat.ask("/analyser FB-1")
    assert chat.text() == "FB-1 est déjà analysé. Souhaitez-vous que je le réanalyse ?"
    assert chat.step()["asked"]["kind"] == "ask_reanalyse" and chat.step()["asked"]["feedback_ids"] == [1]
    calls = chat.world.model.calls

    chat.press("Oui", action="open", named=[1], again=True)
    assert chat.step()["view"]["status"] == "done" and chat.step()["refused"] is None
    assert chat.world.model.calls == calls + 1  # read again, as asked

    chat.ask("/analyser FB-1 FB-2")
    assert chat.text().startswith("FB-1 est déjà analysé : je m'occupe donc de FB-2.")
    assert chat.step()["analysed"] == [1] and chat.step()["view"]["feedback_id"] == 2


def test_non_to_the_reanalyse_question_moves_nothing() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser FB-1")
    chat.ask("/analyser FB-1")
    chat.press("Non", action="dismiss")
    assert chat.step()["move"] == "dismiss" and chat.step()["asked"] is None
    assert chat.step()["view"]["status"] == "done"


def test_reanalyser_always_answers_even_when_the_reading_fails() -> None:
    chat = chat_on(TWO)
    chat.ask("/analyser")
    card = chat.step()["view"]["proposal_id"]
    chat.world.model.answer = lambda text: {"not": "a reading"}  # invalid twice: nothing written

    chat.ask("Réanalyser")
    assert chat.text().startswith("Je relis FB-1…\n")
    assert (
        "La relecture de FB-1 n'a pas abouti : la lecture n'était pas valide, "
        "même après un second essai. Rien n'est perdu, la proposition précédente reste en attente."
    ) in chat.text()
    story = chat.step()["story"]
    assert story["reread_failed"] == {"feedback_id": 1, "reason": "read_invalid"}
    assert chat.step()["view"]["proposal_id"] == card  # the card on screen still waits


def test_a_feedback_another_person_analyses_is_passed_over_and_said_for_this_step_only() -> None:
    chat = chat_on(SMS, SMS)
    now = chat.world.ctx.analysis.clock()
    chat.world.claims.rows[1] = ("bob", now, now)
    chat.ask("/analyser")
    assert chat.step()["story"]["claimed"] == [{"feedback_id": 1, "by": "bob"}]
    assert "FB-1 est en cours d'analyse par un autre utilisateur : je passe au suivant." in chat.text()
    chat.ask("oui")
    assert chat.step()["story"]["claimed"] == []  # said once, in the step that passed it over


def test_passer_says_how_many_needs_it_kept_for_later() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Passer")
    answered = chat.step()["story"]["answered"]
    assert (answered["outcome"], answered["aside"]) == ("skipped", 2)


def test_a_typed_oui_after_renes_card_replaced_the_sessions_decides_his_and_the_loop_goes_on() -> None:
    world = World(SMS, SMS)
    world.changes_store.tables.threads.add(THREAD)
    world.ctx = replace(world.ctx, thread_id=THREAD)
    chat = GuidedChat(world)
    chat.ask("/analyser")
    waiting = chat.step()["view"]["proposal_id"]
    need = world.need_of(1)[0]
    with pytest.raises(OperationRefused, match="in no request"):  # an open need: no « sortir » card
        run(world.ctx.changes.propose(ReleaseArgs(need=need), thread_id=THREAD))
    his = run(world.ctx.changes.propose(ReleaseArgs(need=need, choice="later"), thread_id=THREAD))
    assert run(world.ctx.changes.proposal(waiting)).replaced_by == his.id

    chat.ask("oui")
    assert run(world.ctx.changes.proposal(his.id)).status == "applied"
    assert world.changes_store.tables.later == {need} and chat.step()["view"]["feedback_id"] == 2
    assert chat.step()["story"]["answered"]["outcome"] == "later"  # his card, as the PO decided it


# ── René logic 2: `/analyser` on the subject (the owner's thread: the feedback they chose was passed over) ──


def test_a_bare_analyse_on_a_feedback_subject_starts_with_it_then_the_queue() -> None:
    chat = chat_on()  # five new feedback: without the subject, FB-1 would come first
    set_subject(chat, 5)
    chat.ask("/analyser")
    view = chat.step()["view"]
    assert (view["feedback_id"], view["progress"]["taken"], view["progress"]["total"]) == (5, 1, 5)
    assert chat.step()["asked"] is None and chat.model.seen == []
    chat.ask("oui")
    chat.ask("oui")  # FB-5 holds two needs
    assert chat.step()["view"]["feedback_id"] == 1  # then the rest of the queue, oldest first


def test_a_feedback_subject_is_not_asked_new_or_partial() -> None:
    world = World(TWO, SMS)
    run(session.start(world.ctx, named=[1]))
    world.decide("skip")  # FB-1 partial, FB-2 new: a bare `/analyser` would ask which first
    chat = GuidedChat(world)
    set_subject(chat, 2)
    chat.ask("/analyser")
    assert chat.step()["asked"] is None and chat.step()["view"]["feedback_id"] == 2


def test_a_named_feedback_still_wins_over_the_subject() -> None:
    chat = chat_on()
    set_subject(chat, 4)
    chat.ask("/analyser FB-2")
    assert chat.step()["view"]["feedback_id"] == 2 and chat.step()["feedback_ids"] == [2]
