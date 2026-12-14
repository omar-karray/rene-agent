"""Every model call of a turn fits its model's window (ADR-061), offline on the scripted model.

A long conversation and a turn of three tool rounds, in a window too small for all of it: before each call
code cuts the history first (its older exchanges become one line it writes), then the results; no call's
estimate passes its room. A newest result the window cannot hold is cut too, its note saying so, and the turn
goes on. A call that cannot fit even so (its fixed part and tool calls) fails the turn in words, before
anything is sent.
The window here is computed from what the same conversation needs in a wide one, so the test holds when a
prompt grows.
"""

import math
from typing import Any

import pytest
from langchain_core.messages import HumanMessage

from app.assistant.failure import TOO_SMALL
from app.assistant.memory.budget import DEFAULT_WINDOW, MARGIN_SHARE, ContextOverflow, Window
from app.core.llm.config import MAX_OUTPUT_TOKENS
from tests.assistant.support.chat import STOP, WIDE_WINDOW, Chat
from tests.support.fakes import answer_json, tool_call

EARLIER = 19  # exchanges before the last one: a 20-turn conversation
KEYS = ("REQ-11", "REQ-12", "REQ-14", "REQ-15", "REQ-16")
SAID = "Rien de nouveau : elle reste suivie de près, sans changement notable depuis la dernière revue. " * 6
LAST = "Fais le point sur les thèmes, le classement et les retours sur le Gantt."
LEFT_OUT = "plus anciens omis"  # code's line for the older exchanges
FRENCH_8192 = "8\N{NARROW NO-BREAK SPACE}192"  # the default window as the PO reads it


def conversation(window: int | None) -> tuple[Chat, list[dict[str, Any]]]:
    """Nineteen exchanges, then a turn of three tool rounds; the last turn's call reports."""
    script: list[Any] = []
    for _ in range(EARLIER):
        script += [STOP, answer_json(SAID)]
    script += [
        tool_call("list_items", type="theme", sort="trend"),
        tool_call("list_items", type="request", sort="rank"),
        tool_call("search", scope="feedback", query="Gantt"),
        STOP,
        answer_json("Voici le point."),
    ]
    chat = Chat(*script, window=window)
    for n in range(EARLIER):
        chat.ask(f"Parle-moi de {KEYS[n % len(KEYS)]}.")
    outcome = chat.ask(LAST)
    return chat, chat.runs.runs[outcome.run_id]["stats"]["context"]


def fixed(report: dict[str, Any]) -> int:
    """What no cut shortens: the call's estimate but its history and its results."""
    return int(report["total"] - report["blocks"]["history"] - report["blocks"]["results"])


def window_for(room: int) -> int:
    """The smallest window whose room (output and margin kept free) holds `room` tokens."""
    size = MAX_OUTPUT_TOKENS + math.ceil(room / (1 - MARGIN_SHARE))
    while Window(size, "model", MAX_OUTPUT_TOKENS).room < room:
        size += 1
    return size


def _wide() -> list[dict[str, Any]]:
    return conversation(WIDE_WINDOW)[1]


def test_no_call_of_a_long_conversation_passes_its_room_in_a_small_window() -> None:
    wide = _wide()
    agent = [r for r in wide if r["call"] == "agent"]
    floor, need = max(map(fixed, agent)), max(r["total"] for r in agent)
    size = window_for((floor + need) // 2)  # halfway: the agent's calls must cut, the minimum still fits

    chat, reports = conversation(size)

    assert [r["call"] for r in reports] == ["agent"] * 4 + ["answer"]  # three tool rounds, then the answer
    for report in [r for run in chat.runs.runs.values() for r in run["stats"]["context"]]:
        assert report["total"] <= report["room"] and report["window"] == size  # every call of every turn
        assert report["window_source"] == "model"
    last = reports[3]
    assert last["cut"]["history"] > wide[3]["cut"]["history"]  # the window, not the budget, cut more
    assert last["cut"].get("results", 0) > 0  # and the older results gave way after it
    assert last["kept"]["results"]["whole"] >= 1  # never the newest


def test_the_older_exchanges_are_one_line_in_every_call() -> None:
    chat, reports = conversation(WIDE_WINDOW)
    calls = chat.model.seen[-len(reports) :]  # the last turn's calls, in order
    for seen, report in zip(calls, reports, strict=True):
        lines = [m for m in seen if LEFT_OUT in str(m.content)]
        assert len(lines) == 1 and isinstance(lines[0], HumanMessage)  # once, on the PO's side
        assert str(lines[0].content).startswith(f"({report['cut']['history']} échanges {LEFT_OUT} ;")
        assert str(lines[0].content).count(LEFT_OUT) == 1


def test_a_window_too_small_for_a_first_question_fails_the_turn_in_words() -> None:
    chat = Chat(STOP, answer_json("Bonjour."), window=None)  # no window declared, none in the settings

    with pytest.raises(ContextOverflow) as raised:
        chat.ask("Quels thèmes montent ?")

    assert raised.value.fresh and raised.value.window.size == DEFAULT_WINDOW
    assert chat.model.seen == []  # refused before anything was sent
    (error,) = [e for e in chat.events if e["type"] == "error"]
    assert error["summary"] == TOO_SMALL.format(window=FRENCH_8192) and error["retryable"] is False


def test_a_newest_result_too_big_for_the_window_is_cut_with_a_note_and_the_turn_goes_on() -> None:
    # 14 Dec: the local model loaded with an 8k window; the organiser's `get_items` result pushed the agent's
    # call past it and the turn failed. The window now shortens the newest result too, never the turn.
    agent = [r for r in _wide() if r["call"] == "agent"]
    size = window_for(max(map(fixed, agent)) + 300)  # the fixed part fits, not one newest result whole

    chat, reports = conversation(size)

    assert [r["call"] for r in reports] == ["agent"] * 4 + ["answer"]  # the turn went to its answer
    assert all(r["total"] <= r["room"] for r in reports)
    cut = [r for r in reports if "results_ceiling" in r["kept"]]
    assert cut and all(r["kept"]["results"]["whole"] == 0 for r in cut)  # the window shortened the newest
    sent = "\n".join(str(m.content) for seen in chat.model.seen[-len(reports) :] for m in seen)
    assert "fenêtre de contexte du modèle" in sent  # and the model read that it was cut


def test_a_turn_that_no_cut_fits_fails_in_words_without_sending_it() -> None:
    agent = [r for r in _wide() if r["call"] == "agent"]
    size = window_for(max(map(fixed, agent)) + 50)  # the fixed part fits, not the tool calls with any result

    with pytest.raises(ContextOverflow) as raised:
        conversation(size)

    assert not raised.value.fresh and raised.value.call == "agent"
