"""`recover_tool_calls` (ADR-121, amended 2026-12-11): a tool call Gemma 4 wrote as text, read back as a call.

The parser on each value shape, the 31 answers Gemma gave live (`tests/fixtures/gemma_leaked_tool_calls.json`:
the PO's question, the raw text, the call it means), and what it leaves alone; then the client: a JSON
completion in LM Studio's shape through the real OpenAI-compatible adapter, the masking, the log line.
"""

import json
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from app.core.llm import LLMClient, ProviderConfig, ToolSpec
from app.core.llm.adapters import chat_model
from app.core.llm.quirks import LeakedCall, known_quirks, leaked_calls, recover_tool_calls
from app.core.redaction import Names, Pseudonymizer, StaticNames
from tests.support.fakes import ScriptedToolModel

SAMPLES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[1] / "fixtures/gemma_leaked_tool_calls.json").read_text()
)
TOOLS = {s["expected"]["name"] for s in SAMPLES}
Q = '<|"|>'  # Gemma's string mark


def call(text: str, *bound: str) -> list[tuple[str, dict[str, Any]]]:
    return [(c.name, c.args) for c in leaked_calls(text, bound or ("t", "u"))]


# ── the syntax, shape by shape ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (f"{Q}REQ-263{Q}", "REQ-263"),
        (f"{Q}a, b {{c}} [d] « e » \"f\" 'g'\nh: i{Q}", "a, b {c} [d] « e » \"f\" 'g'\nh: i"),
        (f"{Q}{Q}", ""),
        ("0", 0),
        ("42", 42),
        ("-3", -3),
        ("2.5", 2.5),
        ("1e3", 1000.0),
        ("true", True),
        ("false", False),
        ("null", None),
        ("[]", []),
        (f"[{Q}REQ-1{Q},{Q}FB-2{Q}]", ["REQ-1", "FB-2"]),
        (f"[1, [true, null], {{k:{Q}v{Q}}}]", [1, [True, None], {"k": "v"}]),
        ("{}", {}),
        (
            f"{{change:{{request:{Q}REQ-9{Q},effort_points:2}}}}",
            {"change": {"request": "REQ-9", "effort_points": 2}},
        ),
    ],
)
def test_each_value_shape_is_read_as_its_json_value(value: str, expected: Any) -> None:
    assert call(f"t{{v:{value}}}<tool_call|>") == [("t", {"v": expected})]


def test_the_call_marks_whitespace_and_several_calls() -> None:
    assert call("t{}<tool_call|>") == [("t", {})]
    assert call(f"<|tool_call>call:t{{a:{Q}x{Q}}}<tool_call|>") == [("t", {"a": "x"})]
    assert call("call:t{a:1}<tool_call|>") == [("t", {"a": 1})]
    assert call("  \nt{ a : 1 , b : [ 2 , 3 ] }\n<tool_call|>  ") == [("t", {"a": 1, "b": [2, 3]})]
    assert call(f"t{{a:1}}<tool_call|>\n<|tool_call>call:u{{b:{Q}y{Q}}}<tool_call|>") == [
        ("t", {"a": 1}),
        ("u", {"b": "y"}),
    ]


def test_a_quoted_key_and_a_key_after_one_stray_mark_are_read() -> None:
    assert call(f"t{{{Q}a{Q}:1,{Q}b:2}}<tool_call|>") == [("t", {"a": 1, "b": 2})]


@pytest.mark.parametrize(
    "sample", SAMPLES, ids=[f"{i:02}-{s['expected']['name']}" for i, s in enumerate(SAMPLES)]
)
def test_every_answer_gemma_gave_live_is_recovered(sample: dict[str, Any]) -> None:
    assert leaked_calls(sample["response"], TOOLS) == (
        LeakedCall(sample["expected"]["name"], sample["expected"]["args"]),
    )


def test_the_fixture_holds_the_31_live_answers_reads_and_writes() -> None:
    assert len(SAMPLES) == 31
    assert {"get_items", "list_items", "draft_story", "propose_rename", "propose_priority"} <= TOOLS


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "Je n'ai pas encore rédigé la story : souhaitez-vous que je le fasse ?",
        "t{a:1}",  # never closed
        "t{a:1}<tool_call|> voilà",  # text after the call
        "Je cherche : t{a:1}<tool_call|>",  # text before it
        f"t{{a:{Q}x}}<tool_call|>",  # a string never closed
        "t{a:1,}<tool_call|>",  # a trailing comma
        "t{a:1,a:2}<tool_call|>",  # a key twice
        "t{a:maybe}<tool_call|>",  # a bare word
        "t{a:01}<tool_call|>",  # not a number
        "t{1:2}<tool_call|>",  # a key that is not a name
        "t(a:1)<tool_call|>",
        '{"name": "t", "arguments": {"a": 1}}',  # JSON: not Gemma's syntax
        "t{a:" + "[" * 20 + "]" * 20 + "}<tool_call|>",  # nested beyond reason
    ],
)
def test_anything_else_is_not_a_call(text: str) -> None:
    assert leaked_calls(text, ("t",)) == ()


def test_a_call_to_a_tool_not_bound_leaves_the_whole_text() -> None:
    text = "t{a:1}<tool_call|>u{b:2}<tool_call|>"
    assert leaked_calls(text, ("t", "u")) != ()
    assert leaked_calls(text, ("t",)) == ()  # one call names an unbound tool: nothing is recovered
    assert leaked_calls("delete_everything{}<tool_call|>", ("t",)) == ()


# ── the message ─────────────────────────────────────────────────────────────────────────────────────


def test_the_message_gets_tool_calls_with_their_own_ids_and_no_text() -> None:
    usage = {"input_tokens": 9, "output_tokens": 3, "total_tokens": 12}
    message = AIMessage(f"t{{a:{Q}x{Q}}}<tool_call|>t{{a:{Q}y{Q}}}<tool_call|>", usage_metadata=usage)

    recovered = recover_tool_calls(message, {"t"})

    assert recovered is not None and recovered.content == ""
    assert [(c["name"], c["args"]) for c in recovered.tool_calls] == [("t", {"a": "x"}), ("t", {"a": "y"})]
    ids = [c["id"] for c in recovered.tool_calls]
    assert all(i and i.startswith("call-") for i in ids) and len(set(ids)) == 2
    assert recovered.usage_metadata == usage  # the call's tokens still count


def test_a_message_with_calls_already_or_with_plain_text_is_left_as_it_was() -> None:
    with_call = AIMessage("t{a:1}<tool_call|>", tool_calls=[{"name": "t", "args": {"a": 2}, "id": "c"}])
    assert recover_tool_calls(with_call, {"t"}) is None
    assert recover_tool_calls(AIMessage("Bonjour."), {"t"}) is None
    assert recover_tool_calls(AIMessage([{"type": "text", "text": "t{}<tool_call|>"}]), {"t"}) is None


def test_gemma_4_on_the_self_hosted_server_is_given_the_quirk() -> None:
    assert known_quirks("google/gemma-4-26b-a4b-qat", "self_hosted") == ("recover_tool_calls",)
    assert known_quirks("google/gemma-4-26b-a4b-qat", "third_party") == ()
    # Google AI Studio's Gemma: its <thought> text removed, no thinking switch sent (not this quirk)
    assert known_quirks("gemma-4-26b-a4b-it", "third_party") == ("strip_thought", "no_thinking_switch")
    assert known_quirks("mistralai/magistral-small", "self_hosted") == ()


# ── the client: LM Studio's JSON completion, through the real adapter ───────────────────────────────

GEMMA = "google/gemma-4-26b-a4b-qat"
LOCAL = ProviderConfig.from_env("local", {"LOCAL_LLM_URL": "http://llm.test/v1", "LOCAL_LLM_MODEL": GEMMA})
LEAKED = f"draft_story{{request:{Q}REQ-263{Q}}}<tool_call|>"  # sample 18: « Rédige la story de REQ-263 »


class Story(BaseModel):
    request: str


class Search(BaseModel):
    query: str


DRAFT = ToolSpec("draft_story", "Rédige la story d'une demande.", Story)
SEARCH = ToolSpec("search", "Cherche des retours.", Search)


def lm_studio(content: str) -> tuple[httpx2.MockTransport, list[dict[str, Any]]]:
    """A chat completion in LM Studio's shape: the call left in `content`, no `tool_calls` (2026-12-11)."""
    sent: list[dict[str, Any]] = []

    def server(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        return httpx2.Response(
            200,
            json={
                "id": "chatcmpl-leak",
                "object": "chat.completion",
                "created": 1765443600,
                "model": GEMMA,
                "choices": [
                    {
                        "index": 0,
                        "logprobs": None,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content, "tool_calls": []},
                    }
                ],
                "usage": {"prompt_tokens": 2400, "completion_tokens": 18, "total_tokens": 2418},
            },
        )

    return httpx2.MockTransport(server), sent


@pytest.mark.anyio
async def test_a_completion_with_a_leaked_call_becomes_a_tool_call(caplog: pytest.LogCaptureFixture) -> None:
    config = replace(LOCAL, quirks=("recover_tool_calls",))
    transport, sent = lm_studio(LEAKED)
    client = LLMClient(config, chat_model(config, transport=transport))

    with caplog.at_level(logging.INFO, logger="app.core.llm.client"):
        turn = await client.tool_turn([HumanMessage("Rédige la story de REQ-263")], [DRAFT, SEARCH])

    assert [t["function"]["name"] for t in sent[0]["tools"]] == ["draft_story", "search"]
    assert [(c["name"], c["args"]) for c in turn.message.tool_calls] == [
        ("draft_story", {"request": "REQ-263"})
    ]
    assert turn.message.content == "" and turn.recovered == 1
    assert turn.tokens == {"input_tokens": 2400, "output_tokens": 18}
    (line,) = [r.getMessage() for r in caplog.records if "recovered" in r.getMessage()]
    assert line == f"local/{GEMMA}: a tool call written as text recovered: draft_story"  # never its arguments


@pytest.mark.anyio
async def test_without_the_quirk_or_with_the_tool_unbound_the_completion_is_untouched() -> None:
    for config, tools in ((LOCAL, [DRAFT]), (replace(LOCAL, quirks=("recover_tool_calls",)), [SEARCH])):
        transport, _ = lm_studio(LEAKED)
        turn = await LLMClient(config, chat_model(config, transport=transport)).tool_turn(
            [HumanMessage("Rédige la story de REQ-263")], tools
        )
        assert (turn.message.content, turn.message.tool_calls, turn.recovered) == (LEAKED, [], 0)


@pytest.mark.anyio
async def test_a_recovered_call_on_a_masked_provider_gets_its_real_values_back() -> None:
    """Recovered first, restored after: the tool runs on the real name, never the placeholder."""
    cloud = replace(
        ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"}), quirks=("recover_tool_calls",)
    )
    masker = Pseudonymizer(StaticNames(Names.of(organisations=[("Groupe Hexalis", "hexalis.test")])))
    model = ScriptedToolModel(
        script=[AIMessage(f"search{{query:{Q}[ORGANISATION_1] export{Q}}}<tool_call|>")]
    )

    turn = await LLMClient(cloud, model, masker=masker).tool_turn(
        [HumanMessage("Que dit Groupe Hexalis de l'export ?")], [SEARCH]
    )

    assert "Groupe Hexalis" not in repr(model.seen[0])
    assert turn.message.tool_calls[0]["args"] == {"query": "Groupe Hexalis export"} and turn.recovered == 1
