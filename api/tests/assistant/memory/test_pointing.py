"""A pointing word that points at nothing gets code's question back, not a model's guess (T9.8, A4).

« celle-ci », « ce retour », « ses comptes » are resolved by code (ADR-061): a key in the message, the object
on screen, the subject. With none of the three, the word names nothing the conversation holds: code asks which
one, by key when René's last list offers candidates of the word's type, with no model call (the turn ADR-099
gave « l'autre »). A selection, a named key or a subject still resolves the word as before. « l'autre »
names the one other object of the working set, or code asks which, by key (ADR-099).
"""

import asyncio

from app.assistant.checkpoint import read_focus
from app.assistant.graph.state import PageContext
from app.assistant.memory.focus import TYPOGRAPHIC_APOSTROPHE, Focus, follow_up
from app.assistant.refs import NO_OTHER, ObjectRef, ask_other, ask_pointed
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.support.fakes import answer_json, tool_call

REQ11, REQ12, REQ14 = ObjectRef("request", 11), ObjectRef("request", 12), ObjectRef("request", 14)
TH7 = ObjectRef("theme", 7)
FB5 = ObjectRef("feedback", 5)

NOTHING = Focus()
LIST = Focus(working_set=(REQ11, REQ12, TH7))  # René's last list, no subject chosen by the PO

# ── The rule, on `follow_up` ─────────────────────────────────────────────────────────────────────────


def test_a_pointing_word_with_nothing_in_focus_asks_back_with_no_candidate() -> None:
    for message in (
        "Pourquoi celle-ci est-elle en tête ?",
        "Et celui-là, il en est où ?",
        "Que demande ce retour ?",
        "Combien de retours pour cette demande ?",
        "Qui sont ses comptes ?",
    ):
        follow = follow_up(message, NOTHING, None, [])
        assert follow.refs == () and follow.which_pointed is not None, message
        assert follow.which_pointed.candidates == (), message


def test_the_last_list_offers_the_candidates_of_the_word_s_type() -> None:
    assert follow_up("Pourquoi celle-ci ?", LIST, None, []).which_pointed.candidates == (REQ11, REQ12)
    assert follow_up("Que dit ce thème ?", LIST, None, []).which_pointed.candidates == (TH7,)
    assert follow_up("Que demande ce retour ?", LIST, None, []).which_pointed.candidates == ()
    assert follow_up("Qui sont ses comptes ?", LIST, None, []).which_pointed.candidates == (REQ11, REQ12, TH7)


def test_a_selection_a_named_key_or_a_subject_resolves_the_word_and_nothing_is_asked() -> None:
    on_screen = follow_up("Pourquoi celle-ci est-elle en tête ?", NOTHING, REQ12, [])
    assert (on_screen.refs, on_screen.which_pointed) == ((REQ12,), None)
    named = follow_up("REQ-11 : pourquoi celle-ci est-elle en tête ?", NOTHING, None, [REQ11])
    assert named.which_pointed is None
    subject = follow_up("Pourquoi celle-ci est-elle en tête ?", Focus(primary=REQ11), None, [])
    assert (subject.refs, subject.which_pointed) == ((REQ11,), None)
    owner = follow_up("Qui sont ses comptes ?", Focus(primary=REQ11), None, [])
    assert (owner.refs, owner.which_pointed) == ((REQ11,), None)


def test_a_word_of_another_type_than_what_is_held_is_left_to_the_model() -> None:
    """A subject or a selection is there, of another type: René reads the turn as before (no question)."""
    assert follow_up("Que demande ce retour ?", Focus(primary=REQ11), None, []).which_pointed is None
    assert follow_up("Que demande ce retour ?", NOTHING, REQ12, []).which_pointed is None


def test_no_pointing_word_or_a_possessive_on_no_object_asks_nothing() -> None:
    for message in (
        "Quelles demandes sont en tête du plan ?",
        "À son avis, faut-il livrer l'export ?",
        "Comment René fait-il son travail ?",
        "Cette semaine, combien de retours ?",
    ):
        assert follow_up(message, NOTHING, None, []).which_pointed is None, message


def test_l_autre_keeps_its_own_question() -> None:
    follow = follow_up("Et pour l'autre ?", NOTHING, None, [])
    assert (follow.which_other, follow.which_pointed) == ((), None)


# ── The question's words ─────────────────────────────────────────────────────────────────────────────


def test_the_question_fits_the_word_and_names_the_candidates_by_key() -> None:
    assert ask_pointed(frozenset({"request"}), owner=False, candidates=()).startswith("Quelle demande ?")
    assert ask_pointed(frozenset({"feedback"}), owner=False, candidates=()).startswith("Quel retour ?")
    feminine = ask_pointed(frozenset({"request", "story", "wiki", "doc"}), owner=False, candidates=())
    assert feminine.startswith("Laquelle ?") and "sélectionnez-la à l'écran" in feminine
    masculine = ask_pointed(frozenset({"feedback", "theme", "account"}), owner=False, candidates=())
    assert masculine.startswith("Lequel ?") and "sélectionnez-le à l'écran" in masculine
    assert ask_pointed(frozenset({"account"}), owner=True, candidates=()).startswith(
        "De quel objet parlez-vous ?"
    )
    several = ask_pointed(frozenset({"request"}), owner=False, candidates=(REQ11, REQ12))
    assert "[REQ-11](REQ-11) (une demande)" in several and "[REQ-12](REQ-12)" in several
    one = ask_pointed(frozenset({"theme"}), owner=False, candidates=(TH7,))
    assert one == "Vous parlez de [TH-7](TH-7) (un thème) ?"
    assert NO_OTHER not in (several, one)


# ── Through the graph: code's question, no model call ────────────────────────────────────────────────


def test_a_pointing_word_in_a_new_conversation_gets_code_s_question_and_no_model_call() -> None:
    chat = Chat()  # an empty script: any model call fails the test
    chat.ask("Pourquoi celle-ci est-elle en tête ?")
    (answer,) = chat.answers()
    assert answer["clarify"] is True and answer["text"].startswith("Laquelle ?")
    assert answer["refs"] == []
    assert [e for e in chat.events if e["type"] == "tool_call"] == []


def test_a_pointing_word_after_a_list_names_the_candidates_of_its_type() -> None:
    chat = Chat(
        tool_call("list_items", type="request", sort="rank"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) puis [SSO SAML](REQ-12)."),
    )
    chat.ask("Quelles demandes sont en tête du plan ?")
    calls = len(chat.model.seen)
    chat.ask("Pourquoi celle-ci est-elle en tête ?")  # no subject: the list's requests are the candidates
    asked = chat.answers()[-1]
    assert asked["clarify"] is True and asked["text"].startswith("Laquelle voulez-vous dire")
    assert "[REQ-11](REQ-11)" in asked["text"] and "[REQ-12](REQ-12)" in asked["text"]
    assert len(chat.model.seen) == calls  # no model call on that turn


def test_a_pointing_word_with_the_object_on_screen_is_read_as_before() -> None:
    chat = Chat(STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."))
    page = PageContext.model_validate({"page": "priorisation", "selection": {"type": "request", "id": 11}})
    chat.ask("Pourquoi celle-ci est-elle en tête ?", page)
    (answer,) = chat.answers()
    assert not answer.get("clarify")
    reads = [e for e in chat.events if e["type"] == "tool_call" and e.get("auto")]
    assert reads and reads[0]["args"] == {"refs": ["REQ-11"]}


def test_a_selection_the_data_no_longer_holds_is_said_by_the_screen_not_asked_back() -> None:
    chat = Chat(STOP, STOP, answer_json("Cette demande est introuvable."))
    page = PageContext.model_validate({"page": "priorisation", "selection": {"type": "request", "id": 404}})
    chat.ask("Explique ce score", page)
    (answer,) = chat.answers()
    assert not answer.get("clarify")
    assert "sélection à l'écran introuvable" in chat.screen_seen(0)


# ── « l'autre »: one object, or code asks which ──────────────────────────────────────────────────────
def test_l_autre_is_the_one_other_object_of_the_working_set() -> None:
    focus = Focus(primary=REQ11, working_set=(REQ11, REQ12))
    follow = follow_up("Et pour l'autre ?", focus, None, [])
    assert (follow.refs, follow.words, follow.which_other) == ((REQ12,), ("l'autre",), None)


def test_l_autre_with_several_candidates_or_none_asks_which() -> None:
    several = Focus(primary=REQ11, working_set=(REQ11, REQ12, REQ14))
    assert follow_up("Et pour l'autre ?", several, None, []).which_other == (REQ12, REQ14)
    typed = f"Et l{TYPOGRAPHIC_APOSTROPHE}autre ?"  # the apostrophe a phone types
    assert follow_up(typed, Focus(), None, []).which_other == ()
    assert follow_up("Et pour l'autre thème ?", several, None, []).which_other == ()  # none of that type
    assert follow_up("Comme je disais l'autre jour, ça bloque.", several, None, []).which_other is None
    assert follow_up("REQ-11 et l'autre ?", several, None, [REQ11]).which_other is None  # she named one
    asked = ask_other((REQ12, REQ14))
    assert "[REQ-12](REQ-12) (une demande)" in asked and "[REQ-14](REQ-14)" in asked and asked.count("?") >= 1


def test_l_autre_in_a_new_conversation_gets_a_question_from_code_and_no_model_call() -> None:
    chat = Chat()  # an empty script: any model call fails the test
    chat.ask("Et pour l'autre ?")
    (answer,) = chat.answers()
    assert answer["clarify"] is True and answer["text"] == NO_OTHER
    assert [e for e in chat.events if e["type"] == "tool_call"] == []


def test_l_autre_after_a_list_names_its_candidates_and_after_the_subject_reads_the_other() -> None:
    chat = Chat(
        tool_call("list_items", type="request", sort="rank"),
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) puis [SSO SAML](REQ-12)."),
    )
    chat.ask("Quelles demandes sont en tête du plan ?")
    chat.ask("Et pour l'autre ?")  # no subject: both rows are candidates
    asked = chat.answers()[-1]
    assert asked["clarify"] is True
    assert "[REQ-11](REQ-11)" in asked["text"] and "[REQ-12](REQ-12)" in asked["text"]

    chat.model.script += [STOP, answer_json("[Export Gantt PDF](REQ-11) est 1re."), STOP]
    chat.model.script.append(answer_json("[SSO SAML](REQ-12) est 2e."))
    chat.ask("Parle-moi de REQ-11.")
    chat.ask("Et pour l'autre ?")  # REQ-11 the subject: REQ-12 is the other, read by code
    reads = [e for e in chat.events if e["type"] == "tool_call" and e.get("auto")]
    assert reads[-1]["args"] == {"refs": ["REQ-12"]}
    assert asyncio.run(read_focus(chat.saver, THREAD)).primary == REQ11  # a pointing word moves no subject
