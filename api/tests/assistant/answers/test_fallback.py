"""When the answer is refused (`app/assistant/answers/fallback.py`, ADR-099): a computation asked ends
with the figures read, never a vague question; a refused figure on another question ends with code's
question; the question names what the PO pointed at."""

from typing import Any

from langchain_core.messages import HumanMessage

from app.assistant.answers.check import NO_COMPUTING
from app.assistant.answers.fallback import CLARIFY, NO_COMPUTATION, clarifying_question, is_fallback
from app.assistant.graph.hints import (
    COMPUTE_NOTE,
)
from tests.assistant.support.chat import STOP, Chat
from tests.assistant.support.hints import MULTIPLY
from tests.support.fakes import answer_json


def last_human(chat: Chat) -> str:
    return str(next(m for m in reversed(chat.model.seen[-1]) if isinstance(m, HumanMessage)).content)


def test_the_fallback_asks_about_the_named_module_its_docs_its_requests_and_the_bug_on_screen() -> None:
    state: dict[str, Any] = {
        "named": [{"type": "module", "id": "spart_ai"}],
        "context": {"page": "accueil", "selection": {"type": "request", "id": 264}},
        "focus": {
            "cards": [{"type": "module", "id": "spart_ai", "label": "l'assistant Spart AI", "facts": {}}]
        },
        "messages": [],
    }
    asked = clarifying_question(state, frozenset({264}), {"request": [264]})  # type: ignore[arg-type]
    assert asked.reponse == (
        f"{CLARIFY} à propos de l'assistant Spart AI : ce qu'en dit la documentation, les demandes qui le "
        "concernent, ou le bug REQ-264 ?"
    )
    assert asked.refs == ["REQ-264"]
    alone = clarifying_question({"messages": []}, frozenset(), {})  # type: ignore[arg-type]
    assert "reformuler" in alone.reponse


def test_a_computed_figure_is_refused_with_what_to_write_and_the_retry_gives_the_figure_read() -> None:
    chat = Chat(
        STOP,
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) multiplié par deux est 8,4."),
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) est 4,2, tel que le code l'a calculé."),
    )
    chat.ask(MULTIPLY)

    assert COMPUTE_NOTE in chat.screen_seen(0)  # code says it beside her message, both calls read it
    retry = last_human(chat)
    assert "chiffres absents des données : 8,4" in retry and NO_COMPUTING in retry
    (answer,) = chat.answers()
    assert answer["fallback"] is False and "4,2" in answer["text"] and "8,4" not in answer["text"]


def test_a_model_that_computes_twice_ends_with_the_figures_read_not_a_question() -> None:
    chat = Chat(
        STOP,
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) multiplié par deux est 8,4."),
        answer_json("Le RICE de [Export Gantt PDF](REQ-11) est 4,2, ce qui donne 8,4."),
    )
    chat.ask(MULTIPLY)

    (answer,) = chat.answers()
    text = answer["text"]
    assert text.startswith(NO_COMPUTATION) and not text.startswith(CLARIFY) and not is_fallback(text)
    assert "[Export Gantt PDF](REQ-11) : position 1 · rice 4.2" in text and "8,4" not in text
    assert answer["refs"] == [{"type": "request", "id": 11}]


def test_a_figure_refused_on_a_question_that_asks_no_computation_still_ends_with_the_question() -> None:
    chat = Chat(
        STOP,
        answer_json("[Export Gantt PDF](REQ-11) touche 99 comptes."),
        answer_json("[Export Gantt PDF](REQ-11) touche 98 comptes."),
    )
    chat.ask("Combien de comptes touche REQ-11 ?")
    assert chat.answers()[0]["text"].startswith(CLARIFY)
