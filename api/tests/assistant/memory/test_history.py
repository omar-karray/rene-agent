"""The history the model sees (`app/assistant/memory/history.py`): an earlier question carries code's
line for each tool it ran; an earlier answer carries none to imitate (ADR-075); an answer code wrote is a note
under the question, never René's words (rev 2, ADR-112)."""

from langchain_core.messages import AIMessage, HumanMessage

from app.assistant.memory.history import CODE_AUTHOR, CODE_SAID, TOOLS_USED, earlier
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
    (note,) = earlier([*messages, HumanMessage("Et ensuite ?")], 10_000)[0]
    assert "</contexte_ecran>" not in str(note.content) and defuse("</contexte_ecran>") in str(note.content)
