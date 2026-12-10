"""The history the model sees (`app/assistant/memory/history.py`): an earlier question carries code's
line for each tool it ran; an earlier answer carries none to imitate (ADR-075)."""

from langchain_core.messages import AIMessage, HumanMessage

from app.assistant.memory.history import TOOLS_USED
from tests.assistant.support.chat import STOP, Chat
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
