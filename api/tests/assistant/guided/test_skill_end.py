"""« Analyser les retours » ends with its session (rev 2 L6.3): on « Arrêter » or once the queue went through,
the thread leaves the skill, silently: the chip says it, no line (ADR-127 (1)), and no pin keeps it. Offline,
on the guided session's in-memory world (`test_guided.py`)."""

import asyncio
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from app.assistant.checkpoint import read_entries, read_focus
from app.assistant.graph.build import compiled, thread_config
from app.assistant.memory.focus import Focus
from tests.analysis.support.guided import PRAISE, SMS, TWO
from tests.assistant.guided.test_guided import GuidedChat, chat_on
from tests.assistant.support.chat import THREAD

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def focus(chat: GuidedChat) -> Focus:
    return run(read_focus(chat.saver, THREAD))


def skill_events(chat: GuidedChat) -> list[dict[str, Any]]:
    assert all("line" not in e for e in chat.events if e["type"] == "skill")
    return [{k: e[k] for k in ("name", "by", "reason")} for e in chat.events if e["type"] == "skill"]


def test_arreter_ends_the_skill_silently_and_the_button_takes_the_session_on() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Arrêter")

    assert chat.step()["view"]["status"] == "paused" and focus(chat).skill is None
    assert skill_events(chat) == [
        {"name": "analyser", "by": "po", "reason": "start"},
        {"name": None, "by": "rene", "reason": "end"},
    ]
    assert chat.kinds()[-1] == "skill"  # after the step's answer
    entries = run(read_entries(chat.saver, THREAD))
    assert [(e["kind"], e["turn"]) for e in entries if e["kind"] == "skill"] == [("skill", 1), ("skill", 2)]

    chat.press("Reprendre", action="resume")  # the session waited where it stopped
    assert chat.step()["view"]["status"] == "waiting" and focus(chat).skill == "analyser"


def test_a_queue_gone_through_ends_the_skill() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser")

    assert chat.step()["view"]["status"] == "done" and focus(chat).skill is None
    assert [e["reason"] for e in skill_events(chat)] == ["start", "end"]


def test_the_end_says_nothing_in_the_transcript() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser")

    state = run(compiled(chat.saver).aget_state(thread_config(THREAD)))
    said = [str(m.content) for m in state.values["messages"] if isinstance(m, AIMessage)]
    assert said and all("mode Analyse" not in text for text in said)
