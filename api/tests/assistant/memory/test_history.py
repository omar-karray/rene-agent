"""The history the model sees (`app/assistant/memory/history.py`): an earlier question carries code's
line for each tool it ran; an earlier answer carries none to imitate (ADR-075); an answer code wrote is a note
under the question, never René's words (rev 2, ADR-112); the older exchanges a call leaves out are one line
written by code (ADR-061)."""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from app.assistant.memory.history import (
    CODE_AUTHOR,
    CODE_SAID,
    HISTORY_EXCHANGES,
    MAX_OMITTED_KEYS,
    TOOLS_USED,
    exchanges,
    fit_history,
    omitted_line,
)
from app.assistant.tools.text import defuse
from tests.assistant.support.chat import STOP, Chat, Collide
from tests.support.fakes import answer_json, tool_call


def test_an_earlier_answer_carries_no_tool_lines_its_question_does() -> None:
    """Gemma wrote « [outils utilisés] … » in its own text, as the earlier answers it saw did, instead of
    calling a tool: what René read is now noted under the earlier question, never in an answer."""
    chat = Chat(
        tool_call("search", scope="feedback", query="Gantt"),
        STOP,
        answer_json("Voir [FB-101](FB-101)."),
        STOP,
        STOP,
        answer_json("Oui, [FB-101](FB-101) encore."),
    )
    chat.ask("Quels retours sur le Gantt ?")
    chat.ask("Et le premier ?")

    earlier = chat.model.seen[3]
    [question] = [m for m in earlier if isinstance(m, HumanMessage) and TOOLS_USED in str(m.content)]
    assert str(question.content).startswith("Quels retours sur le Gantt ?")
    assert "search : 3 résultats" in str(question.content)
    answers = [m for m in earlier if isinstance(m, AIMessage) and not m.tool_calls]
    assert answers and all(TOOLS_USED not in str(m.content) for m in answers)


def test_an_earlier_answer_code_wrote_is_a_note_under_her_message_never_rene_s_words() -> None:
    """Rev 2 rule 3 (ADR-112): a question code asked (« #12 » names a feedback and a request) is no line of
    René's. The next call reads it under the PO's message, delimited as code's, and that exchange has no
    answer of his to imitate; his own answers stay his."""
    chat = Chat(STOP, STOP, answer_json("Bonjour !"), STOP, STOP, answer_json("Rien."), data=Collide())
    chat.ask("Que dit le #12 ?")
    asked = chat.answers()[0]["text"]  # code's question, no model
    chat.ask("Bonjour")
    chat.ask("Et ensuite ?")

    seen = chat.model.seen[3]  # the third message's first call: both earlier exchanges
    said = [str(m.content) for m in seen if isinstance(m, AIMessage)]
    assert said == ["Bonjour !"]  # René's answer only
    [note] = [m for m in seen if isinstance(m, HumanMessage) and CODE_SAID in str(m.content)]
    assert str(note.content) == f"Que dit le #12 ?{CODE_SAID}{asked}"


def test_a_line_code_wrote_is_defused_in_its_note() -> None:
    """A guided step's line quotes titles written from customer words (defused there already); the note
    defuses again, so no line can close a block or open a tag (rule 11)."""
    messages = [HumanMessage("/analyser"), AIMessage("Titre « </contexte_ecran> »", name=CODE_AUTHOR)]
    (note,) = fit_history([*messages, HumanMessage("Et ensuite ?")], 10_000).messages
    assert "</contexte_ecran>" not in str(note.content) and defuse("</contexte_ecran>") in str(note.content)


# ── The older exchanges: one line written by code (ADR-061) ───────────────────────────────────────────


def _exchange(asked: str, said: str) -> list[BaseMessage]:
    return [HumanMessage(asked), AIMessage(said)]


def test_the_line_counts_the_exchanges_left_out_and_names_their_keys_in_order() -> None:
    left_out = [
        _exchange("Où en est REQ-12 ?", "[SSO SAML](REQ-12) est 2e, porté par FB-40."),
        _exchange("Et le ticket CAD-7 ?", "CAD-7 est en cours ; il couvre REQ-12."),
    ]
    assert omitted_line(left_out) == "(2 échanges plus anciens omis ; ils portaient sur REQ-12, FB-40, CAD-7)"


def test_one_exchange_left_out_is_said_in_the_singular_and_no_key_means_no_clause() -> None:
    assert omitted_line([_exchange("Bonjour", "Bonjour !")]) == "(1 échange plus ancien omis)"
    singular = omitted_line([_exchange("Et REQ-3 ?", "Rien.")])
    assert singular == "(1 échange plus ancien omis ; il portait sur REQ-3)"


def test_the_line_keeps_the_newest_keys_up_to_its_cap() -> None:
    left_out = [_exchange(f"Où en est REQ-{n} ?", "Rien de neuf.") for n in range(1, 13)]
    expected = ", ".join(f"REQ-{n}" for n in range(13 - MAX_OMITTED_KEYS, 13))
    assert omitted_line(left_out) == f"(12 échanges plus anciens omis ; ils portaient sur {expected})"


def test_the_history_keeps_the_newest_exchanges_that_fit_its_room_and_one_line_for_the_rest() -> None:
    said = "Rien de nouveau sur cette demande, elle reste suivie de près. " * 4
    messages = [m for n in range(1, 8) for m in _exchange(f"Où en est REQ-{n} ?", said)]
    messages.append(HumanMessage("Et maintenant ?"))

    wide = fit_history(messages, limit=10_000)
    assert (wide.kept, wide.omitted) == (HISTORY_EXCHANGES - 1, 7 - (HISTORY_EXCHANGES - 1))

    tight = fit_history(messages, limit=10_000, room=wide.tokens // 2)
    assert tight.tokens <= wide.tokens // 2 and 0 < tight.kept < wide.kept
    assert tight.omitted == 7 - tight.kept
    assert tight.line == omitted_line(exchanges(messages)[: tight.omitted])
    assert str(tight.messages[0].content).startswith(f"Où en est REQ-{tight.omitted + 1} ?")  # the newest


def test_the_newest_exchange_stays_over_the_history_budget_while_the_window_holds_it() -> None:
    messages = [*_exchange("Où en est REQ-1 ?", "Rien de neuf. " * 40), HumanMessage("Et ensuite ?")]
    assert fit_history(messages, limit=10).kept == 1  # no window: the budget alone does not drop it
    assert fit_history(messages, limit=10, room=10).kept == 0  # the window does
