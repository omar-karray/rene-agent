"""`keep_thought_signature` (ADR-121): Gemini 3 on Google AI Studio gets its tool calls' signatures back.

Offline, on `tests/fixtures/google_ai_studio/gemini_3_signatures.json` (hand-written in Google's documented
shape): a server that answers 400 « missing a thought_signature » like Google when a tool call comes back
without it. Through the real OpenAI-compatible adapter and client, masked (third party): « Verify » passes its
tool loop with the quirk, fails it without; the signature crosses a rebuilt adapter; code-made calls take
Google's documented dummy; a parallel set gets its signature back on its first call only.
"""

import copy
import json
from pathlib import Path
from typing import Any

import httpx2
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.core.llm import LLMClient, LLMRouter, ProviderConfig
from app.core.llm.adapters import chat_model
from app.core.llm.quirks import known_quirks
from app.core.llm.quirks.signatures import DUMMY_SIGNATURE, KeepThoughtSignature, SignatureBook, signature_of
from app.kit.llm.catalog import ModelEntry, ProviderEntry
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.probe import TIDE_TOOL, probe
from app.kit.llm.secrets import SecretBox, new_master_key
from tests.kit.support.memory import MemoryCatalogStore, RecordingMasker

pytestmark = pytest.mark.anyio

FIXTURE = json.loads(
    (Path(__file__).parents[1] / "fixtures/google_ai_studio/gemini_3_signatures.json").read_text()
)
SIGNATURE = FIXTURE["signature"]
BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI = "gemini-3.5-flash-lite"
GOOGLE = ProviderEntry("google-ai-studio", "Google AI Studio", "openai_compatible", BASE, concurrency=4)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def assistant_calls(body: dict[str, Any]) -> list[dict[str, Any]]:
    return [c for m in body["messages"] if m.get("role") == "assistant" for c in m.get("tool_calls") or []]


def google() -> tuple[httpx2.MockTransport, list[dict[str, Any]]]:
    """The fixture's replies in order, and Google's 400 for a tool call sent back without its signature."""
    sent: list[dict[str, Any]] = []
    replies = FIXTURE["chat"]

    def server(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        sent.append(body)
        if any(signature_of(c) is None for c in assistant_calls(body)):
            return httpx2.Response(400, json=FIXTURE["missing_signature"])
        return httpx2.Response(200, json=replies[min(len(sent), len(replies)) - 1])

    return httpx2.MockTransport(server), sent


async def gemini_config(*, quirks: tuple[Any, ...] | None = None) -> tuple[ProviderConfig, RecordingMasker]:
    """Gemini 3 through the catalog, with the quirks it enters with (`known_quirks`) unless told otherwise."""
    box = SecretBox(new_master_key())
    store = MemoryCatalogStore()
    await store.add_provider(GOOGLE, box.seal(GOOGLE.id, "gai-not-a-real-key-0123456789"))
    given = known_quirks(GEMINI, "third_party") if quirks is None else quirks
    await store.add_models([ModelEntry(GOOGLE.id, GEMINI, "Gemini 3.5 Flash-Lite", quirks=given)])
    masker = RecordingMasker()
    router = LLMRouter({}, source=CatalogProviders(store, {}, lambda: box), masker=masker)
    await router.reload()
    return router.client(GOOGLE.id, GEMINI).config, masker


def test_gemini_3_and_google_s_aliases_enter_with_both_quirks() -> None:
    both = ("no_thinking_switch", "keep_thought_signature")
    for served in (GEMINI, "gemini-3-pro-preview", "gemini-flash-latest", "gemini-flash-lite-latest"):
        assert known_quirks(served, "third_party") == both, served
    assert known_quirks("gemini-pro-latest", "third_party") == both
    assert known_quirks(GEMINI, "self_hosted") == ()
    assert known_quirks("gemini-2.5-flash", "third_party") == ()


async def test_verify_passes_its_tool_loop_with_the_signature_given_back() -> None:
    config, masker = await gemini_config()
    transport, sent = google()

    verification = await probe(LLMClient(config, chat_model(config, transport=transport), masker=masker))

    assert config.quirks == ("no_thinking_switch", "keep_thought_signature")
    assert [(s.name, s.passed) for s in verification.steps] == [
        ("tool_call", True),
        ("tool_loop", True),
        ("json_schema", True),
    ], [s.detail for s in verification.steps]
    # round 2 gives the call back with the very signature round 1 carried, under its own id
    [call] = assistant_calls(sent[1])
    assert call["id"] == "function-call-6170273927481862215"
    assert call["extra_content"] == {"google": {"thought_signature": SIGNATURE}}
    assert all("reasoning_effort" not in body for body in sent)  # its reasoning cannot be turned off
    assert masker.begun == 3  # third party: every call masked (rule 12)


async def test_without_the_quirk_the_tool_loop_fails_with_google_s_400() -> None:
    config, masker = await gemini_config(quirks=("no_thinking_switch",))
    transport, sent = google()

    steps = (await probe(LLMClient(config, chat_model(config, transport=transport), masker=masker))).steps

    assert [s.passed for s in steps] == [True, False, True]
    assert "missing a thought_signature" in steps[1].detail
    assert all("extra_content" not in c for body in sent for c in assistant_calls(body))


async def test_the_signature_crosses_a_rebuilt_adapter() -> None:
    """The router builds the chat model anew per call: round 2 runs on another adapter than round 1."""
    config, _ = await gemini_config()
    transport, sent = google()
    asked = [HumanMessage("When is the next high tide at Port Vellane?")]

    first = await chat_model(config, transport=transport).bind_tools([TIDE_TOOL.schema()]).ainvoke(asked)
    assert isinstance(first, AIMessage) and first.tool_calls
    result = ToolMessage('{"high_tide": "06:42"}', tool_call_id=first.tool_calls[0]["id"] or "")
    second = await chat_model(config, transport=transport).ainvoke([*asked, first, result])

    assert "06:42" in str(second.content)
    assert assistant_calls(sent[1])[0]["extra_content"]["google"]["thought_signature"] == SIGNATURE


def test_calls_code_made_take_google_s_dummy_and_a_parallel_set_its_first_call_only() -> None:
    book = SignatureBook()
    quirk = KeepThoughtSignature(book)

    def call(id_: str, harbour: str, signature: str | None = None) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": id_,
            "type": "function",
            "function": {"name": "tide_time", "arguments": json.dumps({"harbour": harbour})},
        }
        if signature is not None:
            out["extra_content"] = {"google": {"thought_signature": signature}}
        return out

    answer = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "tool_calls": [call("a", "North", "sig-a"), call("b", "South")],
                }
            }
        ]
    }
    quirk.incoming(answer)
    bare = [
        {k: v for k, v in c.items() if k != "extra_content"}
        for c in answer["choices"][0]["message"]["tool_calls"]
    ]
    request = {
        "messages": [
            {"role": "user", "content": "?"},
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [call("pre-1", "East")],
            },  # a prefetch: code's
            {"role": "tool", "tool_call_id": "pre-1", "content": "{}"},
            {"role": "assistant", "content": None, "tool_calls": copy.deepcopy(bare)},
        ]
    }

    sent = quirk.outgoing(request)["messages"]

    assert signature_of(sent[1]["tool_calls"][0]) == DUMMY_SIGNATURE
    assert [signature_of(c) for c in sent[3]["tool_calls"]] == ["sig-a", None]  # as Google gave them
    assert "extra_content" not in sent[0] and "extra_content" not in sent[2]


def test_a_call_without_id_is_found_by_its_name_and_arguments_and_the_book_forgets_the_oldest() -> None:
    book = SignatureBook(size=2)
    no_id = {"type": "function", "function": {"name": "tide_time", "arguments": '{"b": 1, "a": 2}'}}
    book.keep(no_id, "sig-0")
    same = {
        "id": None,
        "type": "function",
        "function": {"name": "tide_time", "arguments": '{"a": 2, "b": 1}'},
    }
    assert book.find(same) == "sig-0"  # LangChain writes the arguments back in its own order
    assert book.find({**same, "id": "x"}) is None  # a call with an id is matched by its id only
    book.keep({"id": "1", "function": {}}, "sig-1")
    book.keep({"id": "2", "function": {}}, "sig-2")
    assert book.find(same) is None and book.find({"id": "2"}) == "sig-2"
