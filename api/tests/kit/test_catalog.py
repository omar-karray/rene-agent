"""The catalog as the router's providers (ADR-121): the environment's imported once and read-only, a console
provider wholly the catalog's, masking decided by the privacy class, costs by code."""

from decimal import Decimal
from typing import cast

import pytest
from langchain_core.language_models.chat_models import BaseChatModel

from app.core.llm import LLMRouter, ModelLimits
from app.core.llm.config import MAX_OUTPUT_TOKENS
from app.kit.llm.catalog import ModelEntry, ProviderEntry, cost_of, provider_id_refusal, split_model_id
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.secrets import SecretBox, new_master_key
from app.kit.llm.store import ReadOnlyProvider
from tests.kit.support.memory import MemoryCatalogStore, RecordingMasker
from tests.support.llm import ScriptedModel, Verdict, ok

pytestmark = pytest.mark.anyio

ENV = {
    "LOCAL_LLM_URL": "http://box.test:1234/v1",
    "LOCAL_LLM_MODEL": "gemma-local",
    "MISTRAL_API_KEY": "mk-not-a-real-key",
    "MISTRAL_MODELS": "mistral-medium-2604, mistral-small-2603",
    "MISTRAL_LAB_MODELS": "mistral-large-2512",
}
KEY = "gk-test-key-0123456789"
GOOGLE = ProviderEntry(
    id="google-ai-studio",
    label="Google AI Studio",
    protocol="openai_compatible",
    base_url="https://generativelanguage.test/v1beta/openai",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def source(store: MemoryCatalogStore, box: SecretBox | None = None) -> CatalogProviders:
    return CatalogProviders(store, ENV, lambda: box)


async def test_the_environment_providers_are_imported_once_and_stay_read_only() -> None:
    store = MemoryCatalogStore(env=ENV)
    providers = source(store)

    await providers.configs()
    await source(store).configs()  # another process, the same database

    assert store.imports == 1
    assert {p.id: (p.source, p.privacy, p.key_env) for p in store.providers.values()} == {
        "local": ("env", "self_hosted", "LOCAL_LLM_API_KEY"),
        "mistral": ("env", "third_party", "MISTRAL_API_KEY"),
    }
    assert sorted(store.models) == [
        "local/gemma-local",
        "mistral/mistral-large-2512",
        "mistral/mistral-medium-2604",
        "mistral/mistral-small-2603",
    ]
    assert store.models["mistral/mistral-large-2512"].scope == "lab"
    with pytest.raises(ReadOnlyProvider, match=r"change it in \.env"):
        await store.update_provider("mistral", {"label": "Autre"})
    with pytest.raises(ReadOnlyProvider):
        await store.set_key("local", SecretBox(new_master_key()).seal("local", KEY))
    keys = (await store.load()).keys
    assert keys["mistral"].set and keys["mistral"].via == "env" and not keys["local"].set


async def test_an_imported_catalog_leaves_the_environment_providers_as_they_were() -> None:
    plain = LLMRouter(ENV)
    configs = await source(MemoryCatalogStore(env=ENV)).configs()

    assert configs["local"] == plain.configs["local"]
    assert configs["mistral"] == plain.configs["mistral"]


async def test_the_catalog_adds_and_disables_an_environment_providers_models() -> None:
    store = MemoryCatalogStore(env=ENV)
    await source(store).configs()
    await store.add_models([ModelEntry("mistral", "ministral-8b-2512")])
    await store.update_model("mistral/mistral-small-2603", {"enabled": False})

    mistral = (await source(store).configs())["mistral"]

    assert mistral.allowed == ("mistral-medium-2604", "ministral-8b-2512")
    assert mistral.api_key == "mk-not-a-real-key"  # still `.env`'s


async def test_the_imported_local_gemma_4_runs_with_its_tool_call_quirk() -> None:
    """`.env`'s Gemma 4 on the self-hosted server enters the catalog with `recover_tool_calls` (ADR-121); the
    router builds its client with it."""
    gemma = "google/gemma-4-26b-a4b-qat"
    env = {**ENV, "LOCAL_LLM_MODEL": gemma}
    store = MemoryCatalogStore(env=env)
    router = LLMRouter(env, source=CatalogProviders(store, env, lambda: None), masker=RecordingMasker())
    await router.reload()

    assert store.models[f"local/{gemma}"].quirks == ("recover_tool_calls",)
    assert store.models["mistral/mistral-medium-2604"].quirks == ()
    assert router.client("local").config.quirks == ("recover_tool_calls",)


async def test_a_model_s_window_and_output_cap_in_the_catalog_reach_its_turn() -> None:
    """The context window and output cap the console sets on a model are what the chat fits its calls in
    (ADR-061): the router carries them per model, like the quirks; a model with none declares nothing."""
    store = MemoryCatalogStore(env=ENV)
    router = LLMRouter(ENV, source=source(store), masker=RecordingMasker())
    await router.reload()
    await store.update_model("local/gemma-local", {"context": 32_768, "max_output": 1500})
    await router.reload()

    declared = ModelLimits(context=32_768, max_output=1500)
    assert router.configs["local"].model_limits == {"gemma-local": declared}
    assert router.limits == declared and router.limits.output_cap == 1500
    assert router.client("local").config.limits.context == 32_768
    mistral = await router.for_graph("assistant", chosen="mistral")
    assert mistral.limits == ModelLimits() and mistral.limits.output_cap == MAX_OUTPUT_TOKENS


def test_a_console_provider_is_third_party_until_said_otherwise() -> None:
    assert GOOGLE.privacy == "third_party" and GOOGLE.masked and GOOGLE.source == "console"


async def test_a_console_provider_runs_on_its_sealed_key_and_its_enabled_models() -> None:
    box = SecretBox(new_master_key())
    store = MemoryCatalogStore(env=ENV)
    await source(store, box).configs()
    await store.add_provider(GOOGLE, box.seal(GOOGLE.id, KEY))
    await store.add_models(
        [
            ModelEntry(GOOGLE.id, "gemma-4-26b-a4b-it", quirks=("strip_thought",)),
            ModelEntry(GOOGLE.id, "off", enabled=False),
        ]
    )

    config = (await source(store, box).configs())[GOOGLE.id]

    assert (config.api_key, config.model, config.allowed) == (
        KEY,
        "gemma-4-26b-a4b-it",
        ("gemma-4-26b-a4b-it",),
    )
    assert config.cloud and config.privacy == "third_party" and config.configured
    assert config.model_quirks == {"gemma-4-26b-a4b-it": ("strip_thought",)}
    assert KEY not in repr(config)
    closed = (await source(store, SecretBox(new_master_key())).configs())[GOOGLE.id]
    assert closed.api_key == "" and not closed.configured  # another master key opens nothing


async def test_masking_follows_the_privacy_class_whatever_the_name() -> None:
    """Hard rule 12: a third-party provider named like a home server is masked; a self-hosted one is not."""
    store = MemoryCatalogStore(env=ENV)
    await source(store).configs()
    for entry in (
        ProviderEntry("local-ish", "Looks local", "openai_compatible", "http://x.test/v1", key_env="X_KEY"),
        ProviderEntry("gpu-box", "GPU box", "openai_compatible", "http://gpu.test/v1", privacy="self_hosted"),
    ):
        await store.add_provider(entry)
        await store.add_models([ModelEntry(entry.id, "m")])
    model = ScriptedModel([ok(), ok()])
    masker = RecordingMasker()
    router = LLMRouter(
        {**ENV, "X_KEY": "x"},
        source=CatalogProviders(store, {**ENV, "X_KEY": "x"}, lambda: None),
        masker=masker,
        models={"local-ish": cast(BaseChatModel, model), "gpu-box": cast(BaseChatModel, model)},
    )
    await router.reload()

    third, own = router.client("local-ish"), router.client("gpu-box")
    await third.structured(Verdict, [])
    await own.structured(Verdict, [])

    assert third._masker is masker and own._masker is None
    assert masker.begun == 1


async def test_a_router_reads_its_source_again_as_a_run_starts_and_rebuilds_a_changed_client() -> None:
    box = SecretBox(new_master_key())
    store = MemoryCatalogStore(env=ENV)
    router = LLMRouter(ENV, source=source(store, box), masker=RecordingMasker())
    await router.reload()
    assert "google-ai-studio" not in router.configs

    await store.add_provider(GOOGLE, box.seal(GOOGLE.id, KEY))
    await store.add_models([ModelEntry(GOOGLE.id, "gemma")])
    view = await router.for_graph("analyze", chosen=GOOGLE.id)
    first = router.client(GOOGLE.id)
    await store.set_key(GOOGLE.id, box.seal(GOOGLE.id, "a-new-key-456789"))
    await router.for_graph("analyze")

    assert view.active == GOOGLE.id and view.model_name == "gemma"
    assert (
        router.client(GOOGLE.id) is not first
        and router.client(GOOGLE.id).config.api_key == "a-new-key-456789"
    )


async def test_a_disabled_or_unknown_provider_is_refused_by_name() -> None:
    store = MemoryCatalogStore(env=ENV)
    router = LLMRouter(ENV, source=source(store), masker=RecordingMasker())
    await router.reload()
    await store.add_provider(GOOGLE)
    await store.add_models([ModelEntry(GOOGLE.id, "gemma")])
    await store.update_provider(GOOGLE.id, {"enabled": False})
    await router.reload()

    assert router.refusal(GOOGLE.id) == "Google AI Studio is disabled in the console (Settings → Providers)"
    assert router.refusal("nowhere", None) is not None and "unknown provider 'nowhere'" in str(
        router.refusal("nowhere")
    )


async def test_a_source_that_cannot_be_read_leaves_the_providers_as_they_were() -> None:
    class Down:
        async def configs(self) -> dict[str, object]:
            raise ConnectionError("database down")

    router = LLMRouter(ENV, source=Down())  # type: ignore[arg-type]
    await router.reload()

    assert set(router.configs) == {"local", "mistral"}


def test_ids_and_costs_are_code() -> None:
    assert provider_id_refusal("google-ai-studio") is None
    assert (
        provider_id_refusal("Google AI") is not None
        and provider_id_refusal("a-much-too-long-provider-id") is not None
    )
    assert split_model_id("openrouter/meta/llama-4") == ("openrouter", "meta/llama-4")
    priced = ModelEntry("p", "m", price_in=Decimal("0.40"), price_out=Decimal("2.00"))
    assert cost_of(priced, 1_000_000, 500_000) == Decimal("1.40")
    assert cost_of(ModelEntry("p", "m", price_in=Decimal(1)), 10, 10) is None
