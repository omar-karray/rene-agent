"""The first new provider (ADR-121, plan step 5): Google AI Studio added as data, no code of its own.

Offline, on `tests/fixtures/google_ai_studio/probe.json`: « Add from provider » reads its `/models` (ids
prefixed `models/`), the model carries the `strip_thought` quirk, and « Verify » passes three steps through
the real OpenAI-compatible client, masked (third-party), its `<thought>` text removed before the SDK reads it.
Without the quirk the same replies fail the JSON step: the quirk is what makes the model usable.
"""

import json
from pathlib import Path
from typing import Any

import httpx
import httpx2
import pytest
import respx

from app.core.llm import LLMClient, LLMRouter, ProviderConfig
from app.core.llm.adapters import chat_model
from app.kit.llm.catalog import ModelEntry, ProviderEntry
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.discovery import served_models
from app.kit.llm.probe import probe
from app.kit.llm.secrets import SecretBox, new_master_key
from tests.kit.support.memory import MemoryCatalogStore, RecordingMasker

pytestmark = pytest.mark.anyio

FIXTURE = json.loads((Path(__file__).parents[1] / "fixtures/google_ai_studio/probe.json").read_text())
BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
KEY = "gai-not-a-real-key-0123456789"
GEMMA = "gemma-4-26b-a4b-it"
GOOGLE = ProviderEntry("google-ai-studio", "Google AI Studio", "openai_compatible", BASE, concurrency=4)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def replay() -> tuple[httpx2.MockTransport, list[dict[str, Any]]]:
    """The fixture's chat replies in order (the last one again for a retry); what was sent, kept."""
    sent: list[dict[str, Any]] = []
    replies = FIXTURE["chat"]

    def server(request: httpx2.Request) -> httpx2.Response:
        sent.append({"auth": request.headers.get("authorization"), "body": json.loads(request.content)})
        return httpx2.Response(200, json=replies[min(len(sent), len(replies)) - 1])

    return httpx2.MockTransport(server), sent


async def google_config(*, quirks: bool = True) -> tuple[ProviderConfig, RecordingMasker]:
    """Google AI Studio through the catalog, as the router builds its client of Gemma."""
    box = SecretBox(new_master_key())
    store = MemoryCatalogStore()
    await store.add_provider(GOOGLE, box.seal(GOOGLE.id, KEY))
    quirk: tuple[Any, ...] = ("strip_thought",) if quirks else ()
    await store.add_models([ModelEntry(GOOGLE.id, GEMMA, "Gemma 4 26B", quirks=quirk)])
    masker = RecordingMasker()
    router = LLMRouter({}, source=CatalogProviders(store, {}, lambda: box), masker=masker)
    await router.reload()
    return router.client(GOOGLE.id, GEMMA).config, masker


@respx.mock
async def test_add_from_provider_reads_googles_ids_without_their_prefix() -> None:
    respx.get(f"{BASE}/models").mock(return_value=httpx.Response(200, json=FIXTURE["models"]))

    served = await served_models(BASE, KEY)

    assert served.status == "ok" and served.ids == (GEMMA, "gemma-4-31b-it")


async def test_gemma_on_google_passes_the_three_steps_with_its_thought_stripped() -> None:
    config, masker = await google_config()
    transport, sent = replay()

    verification = await probe(LLMClient(config, chat_model(config, transport=transport), masker=masker))

    assert (config.cloud, config.quirks, config.model) == (True, ("strip_thought",), GEMMA)
    assert [(s.name, s.passed) for s in verification.steps] == [
        ("tool_call", True),
        ("tool_loop", True),
        ("json_schema", True),
    ], [s.detail for s in verification.steps]
    assert not [s for s in verification.steps if "<thought>" in s.reply]
    assert len(sent) == 3 and all(r["auth"] == f"Bearer {KEY}" for r in sent)
    assert masker.begun == 3  # third-party: every call masked (rule 12)


async def test_without_the_quirk_the_json_step_fails() -> None:
    config, masker = await google_config(quirks=False)
    transport, _ = replay()

    steps = (await probe(LLMClient(config, chat_model(config, transport=transport), masker=masker))).steps

    # the OpenAI SDK parses the json_schema answer itself: the thought makes it invalid JSON at once
    assert config.quirks == () and [s.passed for s in steps] == [True, True, False]
    assert "Invalid JSON" in steps[2].detail
