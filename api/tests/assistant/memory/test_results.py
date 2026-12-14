"""This turn's results held to the model's window (ADR-072): a newest result too big for it is cut, its note
saying so, and the turn goes on. Pure: messages built here, no graph, no model."""

from typing import Any

from langchain_core.messages import AIMessage, ToolMessage

from app.assistant.memory.history import message_tokens
from app.assistant.memory.results import CUT, KEYS_NOTE, fit_results, rows_cut
from app.assistant.tools.tool import render_result


def result(name: str, data: dict[str, Any], call_id: str = "c1") -> ToolMessage:
    refs = {"request": [int(r["ref"].split("-")[1]) for r in data.get("items", [])]}
    artifact = {"data": data, "count": len(data.get("items", [])), "refs": refs}
    return ToolMessage(render_result(name, data), tool_call_id=call_id, name=name, artifact=artifact)


ROWS = [
    {"ref": f"REQ-{n}", "label": f"Demande {n}", "accounts": n % 7, "description": "Un long texte. " * 20}
    for n in range(1, 81)
]
ITEMS = result("get_items", {"type": "request", "total": 80, "items": ROWS})
CALL = AIMessage("", tool_calls=[{"name": "get_items", "args": {"type": "request"}, "id": "c1"}])


def test_a_list_result_too_big_for_the_window_goes_as_its_first_rows_with_a_note() -> None:
    whole = message_tokens(ITEMS)
    room = 600

    fitted = fit_results([CALL, ITEMS], limit=4000, ceiling=room)

    (sent,) = fitted.tool_results
    assert whole > room and fitted.forms == ["cut"] and fitted.window_cut
    assert fitted.tokens <= room  # the call and the cut result fit the window's room
    data = sent.artifact["data"]
    shown = len(data["items"])
    assert 0 < shown < 80 and data["items"][0]["ref"] == "REQ-1"  # the first rows, in their order
    note = f"{shown} lignes sur 80 montrées"
    assert CUT in str(sent.content) and note in str(sent.content)  # the model reads that it was cut
    assert "description" not in data["items"][0]  # abridged rows: facts only
    assert fitted.counts() == {"whole": 0, "abridged": 0, "keys": 0, "cut": 1}


def test_the_newest_result_stays_whole_past_the_budget_when_the_window_holds_it() -> None:
    fitted = fit_results([CALL, ITEMS], limit=500, ceiling=100_000)

    assert fitted.forms == ["whole"] and not fitted.window_cut
    assert fitted.tool_results[0].content == ITEMS.content
    assert "cut" not in fitted.counts()


def test_a_result_that_is_not_a_list_falls_to_its_keys_with_their_note() -> None:
    big = result("get_object", {"ref": "REQ-9", **{f"chiffre_{n}": n for n in range(300)}})

    fitted = fit_results([CALL, big], limit=4000, ceiling=200)

    assert fitted.forms == ["keys"] and KEYS_NOTE in str(fitted.tool_results[0].content)
    assert rows_cut(big, 200) is None
