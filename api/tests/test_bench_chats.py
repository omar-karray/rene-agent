"""The workbench's two chats (lane D): `web/app/console/questions/bench-chats.ts`, run under Node, as
`test_bench_layout` runs `bench-layout.ts`.

Each chat holds a model or « No model »; the browser's key reads back field by field. A chat's header names
its model from the settings the API lists (`GET /health/llm`), never a placeholder once they are known; the
menu offers every provider's models and keeps a choice the API no longer lists. « Launch all » asks only the
chats with a model, and a session's label names what it compares. In conversation, a question is found by its
latest turn in the current thread, and that turn by its first line among the thread's lines as drawn (tool
calls grouped). Skipped where Node cannot run TypeScript; `make lint-web` still type-checks the module."""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tests.test_bench_layout import NODE, _node_strips_types

MODULE = Path(__file__).resolve().parents[2] / "web/app/console/questions/bench-chats.ts"

pytestmark = pytest.mark.skipif(not _node_strips_types(), reason="needs Node that runs TypeScript (22.6+)")

PROVIDERS = [
    {
        "provider": "local",
        "label": "Mac mini",  # LOCAL_LLM_LABEL (TC.21)
        "model": "google/gemma-4-26b-a4b-qat",
        "models": ["google/gemma-4-26b-a4b-qat"],
        "refusal": None,
    },
    {
        "provider": "mistral",
        "label": "Mistral",
        "model": "mistral-medium-2604",
        "models": ["mistral-medium-2604", "mistral-small-2603"],
        "refusal": None,
    },
]
LOCAL = {"provider": "local", "model": None, "tools": None}  # tools: None, the API's global setting
SMALL = {"provider": "mistral", "model": "mistral-small-2603", "tools": None}


def run(expression: str) -> Any:
    """Evaluates `expression` with the module's exports in scope; returns its JSON value."""
    script = f"import * as m from {json.dumps(MODULE.as_uri())};\nconsole.log(JSON.stringify({expression}));"
    out = subprocess.run(
        [NODE, "--no-warnings", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def js(value: Any) -> str:
    return json.dumps(value)


def test_each_chat_reads_back_a_model_or_none_and_garbage_is_the_default() -> None:
    stored = {"a": None, "b": SMALL}
    assert run(f"m.parseChats({js(js(stored))})") == stored
    default = {"a": LOCAL, "b": None}
    for garbage in [None, "", "{", "[]", '"x"']:
        assert run(f"m.parseChats({js(garbage)})") == default
    odd = {"a": {"provider": "openai", "model": "x"}, "b": {"provider": "local", "model": ""}}
    assert run(f"m.parseChats({js(js(odd))})") == {"a": None, "b": LOCAL}


def test_a_header_names_the_real_model_from_the_settings() -> None:
    assert run(f"m.modelLabel({js(LOCAL)}, {js(PROVIDERS)})") == "Mac mini · google/gemma-4-26b-a4b-qat"
    assert run(f"m.modelLabel({js({'provider': 'mistral', 'model': None})}, {js(PROVIDERS)})") == (
        "Mistral · mistral-medium-2604"
    )
    assert run(f"m.modelLabel({js(SMALL)}, {js(PROVIDERS)})") == "Mistral · mistral-small-2603"
    assert run(f"m.modelLabel({js(LOCAL)}, [])") == "Self-hosted"  # until the API says where it runs


def test_a_header_names_the_place_the_api_gives() -> None:
    """TC.21: the self-hosted provider is named by `LOCAL_LLM_LABEL`, never by a name the console writes."""
    elsewhere = [{**PROVIDERS[0], "label": "GPU box"}, PROVIDERS[1]]
    assert run(f"m.modelLabel({js(LOCAL)}, {js(elsewhere)})") == "GPU box · google/gemma-4-26b-a4b-qat"
    unlabelled = [{k: v for k, v in PROVIDERS[0].items() if k != "label"}]  # an API older than TC.21
    assert run(f"m.providerLabel('local', {js(unlabelled)})") == "Self-hosted"


def test_the_menu_offers_every_model_once_and_keeps_a_choice_no_longer_listed() -> None:
    options = run(f"m.modelOptions({js(PROVIDERS)}, null)")
    assert options == [LOCAL, {"provider": "mistral", "model": None, "tools": None}, SMALL]
    gone = {"provider": "mistral", "model": "mistral-large-2411"}
    assert run(f"m.modelOptions({js(PROVIDERS)}, {js(gone)})")[-1] == gone


def test_the_menu_offers_the_labs_models_after_the_products() -> None:
    """TC.30: small left the product (`models`) for the lab (`lab_models`); the workbench is the lab."""
    lab = [
        PROVIDERS[0],
        {**PROVIDERS[1], "models": ["mistral-medium-2604"], "lab_models": ["mistral-small-2603"]},
    ]
    assert run(f"m.modelOptions({js(lab)}, null)") == [
        LOCAL,
        {"provider": "mistral", "model": None, "tools": None},
        SMALL,
    ]


@pytest.mark.parametrize(
    ("choice", "value"),
    [(None, ""), (LOCAL, "local:"), (SMALL, "mistral:mistral-small-2603")],
)
def test_a_menu_value_reads_back_as_its_choice(choice: Any, value: str) -> None:
    assert run(f"m.optionValue({js(choice)})") == value
    assert run(f"m.parseOptionValue({js(value)})") == choice


def test_launch_all_asks_the_chats_with_a_model_and_the_label_names_them() -> None:
    one = {"a": None, "b": SMALL}
    assert run(f"m.chosen({js(one)})") == {"b": SMALL}
    assert run(f"m.activeSlots({js(one)})") == ["b"]
    assert run(f"m.sessionLabel({js(one)}, {js(PROVIDERS)})") == "Mistral · mistral-small-2603"
    both = {"a": LOCAL, "b": SMALL}
    assert run(f"m.sessionLabel({js(both)}, {js(PROVIDERS)})") == (
        "Mac mini · google/gemma-4-26b-a4b-qat vs Mistral · mistral-small-2603"
    )
    assert run(f"m.sessionLabel({js({'a': None, 'b': None})}, {js(PROVIDERS)})") is None


def test_a_recorded_chat_is_never_asked_whatever_its_menu_holds() -> None:
    """TC.31: on a set from a real conversation, René A is the recording; « Launch all » asks René B only."""
    both = {"a": LOCAL, "b": SMALL}
    assert run(f"m.askable({js(both)}, 'a')") == {"a": None, "b": SMALL}
    assert run(f"m.chosen(m.askable({js(both)}, 'a'))") == {"b": SMALL}
    assert run(f"m.askable({js(both)}, null)") == both  # any other set: as chosen


def test_a_chat_picks_its_tool_set_kept_across_a_model_change_and_named_in_the_label() -> None:
    """ADR-073: one model on the classic tools (v1) in A and on the six (v2) in B; the browser's key keeps it.
    A choice kept before ADR-084 names a set by its old name: read as today's."""
    v2 = {**LOCAL, "tools": "v2"}
    assert run(f"m.parseChats({js(js({'a': v2, 'b': None}))})") == {"a": v2, "b": None}
    old = {"a": {**LOCAL, "tools": "six"}, "b": {**LOCAL, "tools": "classic"}}
    assert run(f"m.parseChats({js(js(old))})") == {"a": v2, "b": {**LOCAL, "tools": "v1"}}
    assert run(f"m.parseChats({js(js({'a': {**LOCAL, 'tools': 'nine'}, 'b': None}))})")["a"] == LOCAL
    assert run(f'm.withTools({js(LOCAL)}, "v2")') == v2
    assert run(f'm.withTools({js(v2)}, "")') == LOCAL  # the global setting
    assert run(f"m.toolsValue({js(v2)})") == "v2" and run("m.toolsValue(null)") == ""
    assert run(f"m.withModel({js(v2)}, {js(SMALL)})") == {**SMALL, "tools": "v2"}  # the set is kept
    assert run(f"m.withModel({js(v2)}, null)") is None
    v1 = {**LOCAL, "tools": "v1"}
    assert run(f"m.sessionLabel({js({'a': v1, 'b': v2})}, {js(PROVIDERS)})") == (
        "Mac mini · google/gemma-4-26b-a4b-qat · v1 vs Mac mini · google/gemma-4-26b-a4b-qat · v2"
    )


def test_a_question_is_found_by_its_latest_turn_in_the_current_thread() -> None:
    turns = [
        {"thread_id": "chat-1", "turn": 2},
        {"thread_id": "chat-2", "turn": 1},
        {"thread_id": "chat-1", "turn": 5},
    ]
    assert run(f'm.turnIn({js(turns)}, "chat-1")') == 5
    assert run(f'm.turnIn({js(turns)}, "chat-3")') is None  # not asked in this conversation yet
    assert run(f"m.turnIn({js(turns)}, null)") is None
    # The thread's lines as drawn (lib/chat-view.ts `segments`): a turn's consecutive tool calls are one line.
    lines = [
        {"kind": "entry", "entry": {"kind": "user", "turn": 1}},
        {"kind": "tools", "turn": 1, "tools": [{"kind": "tool", "turn": 1}, {"kind": "tool", "turn": 1}]},
        {"kind": "entry", "entry": {"kind": "answer", "turn": 1}},
        {"kind": "entry", "entry": {"kind": "user", "turn": 2}},
        {"kind": "entry", "entry": {"kind": "answer", "turn": 2}},
    ]
    assert run(f"m.lineOfTurn({js(lines)}, 2)") == 3  # not 4: the two tool calls of turn 1 are one line
    assert run(f"m.lineOfTurn({js(lines)}, 3)") is None
