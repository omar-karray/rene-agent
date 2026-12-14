"""The chat's model menu (rev 3): what the PO may pick, and a choice checked against it, offline.

The menu holds every model that is enabled, of scope `product` and verified for the chat (its last
verification passed every step the chat needs), from any provider: the environment's (`local`, `mistral`)
and a console one (`google-ai-studio`). A lab model, a disabled one, one whose verification failed or that was
never verified (on a console provider) is left out; an environment model never verified stays (owner,
2026-12-11). A choice the menu does not offer is not refused: the console's choice answers. A Google AI
Studio choice reaches the turn's client.
"""

import asyncio
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.assistant.models import OfferedModel, OfferedProvider, admitted, offered
from app.core.llm import LLMRouter
from app.kit.llm.catalog import Catalog, ModelEntry, ProbeStep, ProviderEntry, StepResult, Verification
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.secrets import SecretBox, new_master_key
from app.main import app
from app.platform.llm import chat_catalog
from tests.assistant.support.api import connect, follow, thread_of
from tests.assistant.support.chat import STOP, Chat
from tests.kit.support.memory import MemoryCatalogStore
from tests.platform.support.models import KEYED_ENV, MemoryAssignments, NoMasking
from tests.support.fakes import answer_json

GOOGLE = ProviderEntry(
    "google-ai-studio",
    "Google AI Studio",
    "openai_compatible",
    "https://generativelanguage.googleapis.com/v1beta/openai",
    concurrency=4,
)
FLASH_LITE = "gemini-3.5-flash-lite"
STEPS: tuple[ProbeStep, ...] = ("tool_call", "tool_loop", "json_schema")
AT = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def verification(*failed: ProbeStep) -> Verification:
    return Verification(AT, tuple(StepResult(s, s not in failed, "", "", 0.1) for s in STEPS))


async def catalogued(models: dict[str, Any] | None = None) -> tuple[LLMRouter, Catalog]:
    """The environment's two providers and Google AI Studio with four models, each in another state."""
    box = SecretBox(new_master_key())
    store = MemoryCatalogStore()
    await store.add_provider(GOOGLE, box.seal(GOOGLE.id, "gai-not-a-real-key-0123456789"))
    await store.add_models(
        [
            ModelEntry(GOOGLE.id, FLASH_LITE, "Gemini 3.5 Flash-Lite"),  # verified: offered
            ModelEntry(GOOGLE.id, "gemma-4-26b-a4b-it", "Gemma 4 26B"),  # its tool loop failed
            ModelEntry(GOOGLE.id, "gemini-3-pro-preview", "Gemini 3 Pro", scope="lab"),  # the bench's
            ModelEntry(GOOGLE.id, "gemini-flash-latest", "Gemini Flash", enabled=False),  # disabled
            ModelEntry(GOOGLE.id, "gemini-pro-latest", "Gemini Pro"),  # never verified
        ]
    )
    await store.record_verification(f"{GOOGLE.id}/{FLASH_LITE}", verification())
    await store.record_verification(f"{GOOGLE.id}/gemma-4-26b-a4b-it", verification("tool_loop"))
    for lab_or_off in ("gemini-3-pro-preview", "gemini-flash-latest"):
        await store.record_verification(f"{GOOGLE.id}/{lab_or_off}", verification())
    source = CatalogProviders(store, KEYED_ENV, lambda: box)
    served = httpx.MockTransport(lambda _: httpx.Response(200, json={"data": []}))  # the health: no network
    router = LLMRouter(
        KEYED_ENV,
        models=models,
        source=source,
        masker=NoMasking(),
        assignments=MemoryAssignments({}),
        transport=served,
    )
    await router.reload()
    return router, await source.catalog()


@pytest.mark.anyio
async def test_the_menu_keeps_product_enabled_verified_models_of_every_provider() -> None:
    router, catalog = await catalogued()

    menu = offered(router, catalog)

    assert [(p.provider, p.privacy, [m.id for m in p.models]) for p in menu] == [
        ("local", "self_hosted", ["gemma-test"]),  # an environment model never verified: still offered
        ("mistral", "third_party", [router.configs["mistral"].model]),
        ("google-ai-studio", "third_party", [FLASH_LITE]),
    ]
    assert menu[2] == OfferedProvider(
        "google-ai-studio",
        "Google AI Studio",
        "third_party",
        (OfferedModel(FLASH_LITE, "Gemini 3.5 Flash-Lite"),),
    )


@pytest.mark.anyio
async def test_an_unreadable_catalog_offers_nothing_and_no_catalog_the_product_lists() -> None:
    router, _ = await catalogued()
    assert offered(router, Catalog()) == ()
    plain = LLMRouter(KEYED_ENV, masker=NoMasking())
    assert [(p.provider, [m.id for m in p.models]) for p in offered(plain, None)] == [
        ("local", ["gemma-test"]),
        ("mistral", [plain.configs["mistral"].model]),
    ]


@pytest.mark.anyio
async def test_a_choice_outside_the_menu_falls_back_to_the_console_s() -> None:
    router, catalog = await catalogued()
    menu = offered(router, catalog)

    assert admitted(menu, GOOGLE.id, FLASH_LITE) == (GOOGLE.id, FLASH_LITE)
    assert admitted(menu, GOOGLE.id, None) == (GOOGLE.id, FLASH_LITE)  # a provider alone: its first model
    for stale in (("google-ai-studio", "gemma-4-26b-a4b-it"), ("google-ai-studio", "gemini-3-pro-preview")):
        assert admitted(menu, *stale) == (None, None)
    assert admitted(menu, "retired-cloud", "x") == (None, None)
    assert admitted(menu, None, None) == (None, None)


@pytest.fixture
def google_chat() -> Iterator[tuple[TestClient, Chat]]:
    """The API on the catalogued router, every provider answering with the chat's scripted model."""
    chat = Chat(STOP, answer_json("Bonjour."))
    every = {"local": chat.model, "mistral": chat.model, GOOGLE.id: chat.model}
    router, catalog = asyncio.run(catalogued(every))
    for client in connect(chat, router):
        app.dependency_overrides[chat_catalog] = lambda: catalog
        yield client, chat


def test_a_google_ai_studio_choice_reaches_the_turn_s_client(
    google_chat: tuple[TestClient, Chat],
) -> None:
    client, chat = google_chat
    thread = thread_of(client)

    sent = client.post(
        f"/assistant/threads/{thread}/messages",
        json={"text": "Bonjour", "provider": GOOGLE.id, "model": FLASH_LITE},
    )
    follow(client, thread)

    assert sent.status_code == 202
    assert (chat.runs.runs[1]["provider"], chat.runs.runs[1]["model"]) == (GOOGLE.id, FLASH_LITE)


def test_a_choice_no_longer_offered_answers_on_the_console_s_never_refused(
    google_chat: tuple[TestClient, Chat],
) -> None:
    client, chat = google_chat
    thread = thread_of(client)

    sent = client.post(
        f"/assistant/threads/{thread}/messages",
        json={
            "text": "Bonjour",
            "provider": GOOGLE.id,
            "model": "gemma-4-26b-a4b-it",
        },  # failed its tool loop
    )
    follow(client, thread)

    assert sent.status_code == 202
    assert (chat.runs.runs[1]["provider"], chat.runs.runs[1]["model"]) == ("local", "gemma-test")


def test_the_health_carries_the_chat_s_menu(google_chat: tuple[TestClient, Chat]) -> None:
    client, _ = google_chat

    menu = client.get("/health/llm").json()["chat_models"]

    assert [(p["provider"], p["label"], p["privacy"]) for p in menu][2] == (
        GOOGLE.id,
        "Google AI Studio",
        "third_party",
    )
    assert menu[2]["models"] == [{"id": FLASH_LITE, "label": "Gemini 3.5 Flash-Lite"}]
