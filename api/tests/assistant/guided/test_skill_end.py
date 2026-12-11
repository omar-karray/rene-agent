"""« Analyser les retours » ends with its session (rev 2 L6.3): on « Arrêter » or once the queue went through,
the thread leaves the skill and René says so in code's line, never while the PO pinned it. Offline, on the
guided session's in-memory world (`test_guided.py`)."""

import asyncio
from typing import Any

from langchain_core.messages import AIMessage

from app.assistant.checkpoint import read_entries, read_focus, write_pin
from app.assistant.graph.build import compiled, thread_config
from app.assistant.memory.focus import Focus
from tests.analysis.support.guided import PRAISE, SMS, TWO
from tests.assistant.guided.test_guided import GuidedChat, chat_on
from tests.assistant.support.chat import THREAD

END = "Je quitte le mode Analyse."


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def focus(chat: GuidedChat) -> Focus:
    return run(read_focus(chat.saver, THREAD))


def skill_events(chat: GuidedChat) -> list[dict[str, Any]]:
    return [{k: e[k] for k in ("name", "by", "reason", "line")} for e in chat.events if e["type"] == "skill"]


def test_arreter_ends_the_skill_with_rene_s_line_and_the_button_takes_the_session_on() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    chat.ask("Arrêter")

    assert chat.step()["view"]["status"] == "paused" and focus(chat).skill is None
    assert skill_events(chat) == [
        {"name": "analyser", "by": "po", "reason": "start", "line": None},
        {"name": None, "by": "rene", "reason": "end", "line": END},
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


def test_a_pinned_skill_outlives_its_end_event() -> None:
    chat = chat_on(TWO, SMS)
    chat.ask("/analyser")
    run(write_pin(chat.context(), THREAD, True))
    chat.ask("Arrêter")

    assert chat.step()["view"]["status"] == "paused"
    assert (focus(chat).skill, focus(chat).pinned) == ("analyser", True)
    assert [e["reason"] for e in skill_events(chat)] == ["start"]  # no end, no line
    chat.ask("Reprendre")  # still in the skill: the typed word is a step
    assert chat.step()["view"]["status"] == "waiting"


def test_the_end_line_never_enters_the_transcript_as_a_message() -> None:
    chat = chat_on(PRAISE)
    chat.ask("/analyser")

    state = run(compiled(chat.saver).aget_state(thread_config(THREAD)))
    said = [str(m.content) for m in state.values["messages"] if isinstance(m, AIMessage)]
    assert said and all(END not in text for text in said)
