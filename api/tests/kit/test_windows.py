"""Each catalog model's window, read from its provider (ADR-061 and ADR-121, amended 2026-12-11), offline.

LM Studio's native list gives the window a model is loaded with (and the most it could be); Mistral's
`/v1/models` gives each model's; a plain OpenAI-compatible server gives none: unknown, never guessed. A model
entering the catalog takes its provider's reading; « Test » refreshes a reading, never the PO's own value; the
store keeps who set the window without a column.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from app.core.llm import LLMRouter, ModelLimits
from app.core.llm.config import ProviderConfig
from app.db.models import CatalogModel, ModelScope
from app.kit.llm.catalog import Catalog, ModelEntry, ProviderEntry
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.discovery import Window, lm_studio_models_url, served_models
from app.kit.llm.model_file import export, parse
from app.kit.llm.store import CONTEXT_SOURCE_KEY, _model, _model_columns, _model_values
from app.kit.llm.windows import read_windows, window_refreshes, with_window
from tests.kit.support.memory import MemoryCatalogStore, RecordingMasker
from tests.kit.support.servers import LM_STUDIO_BASE, MISTRAL_BASE, FakeServers, lm_studio, mistral

pytestmark = pytest.mark.anyio

KEY = "lk-not-a-real-key"
ORCA = "acme/orca-chat-12b"  # loaded at 32,768 of 131,072
ORCA_4B = "acme/orca-chat-4b"  # not loaded: no window yet, 65,536 at most
ENV = {
    "LOCAL_LLM_URL": LM_STUDIO_BASE,
    "LOCAL_LLM_MODEL": ORCA,
    "MISTRAL_BASE_URL": MISTRAL_BASE,
    "MISTRAL_API_KEY": "mk-not-a-real-key",
    "MISTRAL_MODELS": "brise-medium-2604, brise-gone-2501",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── reading ─────────────────────────────────────────────────────────────────────────────────────────


def test_lm_studios_native_list_sits_beside_its_v1_base() -> None:
    assert lm_studio_models_url("http://box.test:1234/v1") == "http://box.test:1234/api/v0/models"
    assert lm_studio_models_url("http://box.test:1234/v1/") == "http://box.test:1234/api/v0/models"
    assert lm_studio_models_url("https://gateway.example.test/v1beta/openai") is None


async def test_lm_studio_reports_the_loaded_window_and_the_most_it_could_load() -> None:
    servers = FakeServers(lm_studio())

    served = await served_models(LM_STUDIO_BASE, KEY, self_hosted=True, transport=servers.transport)

    assert served.status == "ok" and served.ids == (ORCA, ORCA_4B, "text-embedding-acme-small")
    assert served.windows[ORCA] == Window(context=32_768, max_context=131_072)
    assert served.windows[ORCA_4B] == Window(context=None, max_context=65_536)  # not loaded: no window yet
    assert servers.seen == [
        (f"{LM_STUDIO_BASE}/models", f"Bearer {KEY}"),
        ("http://box.test:1234/api/v0/models", f"Bearer {KEY}"),
    ]


async def test_mistral_reports_each_models_window_in_its_own_list() -> None:
    servers = FakeServers(mistral())

    served = await served_models(MISTRAL_BASE, KEY, protocol="mistral", transport=servers.transport)

    assert served.windows["brise-medium-2604"] == Window(131_072)
    assert served.windows["brise-small-2603"] == Window(32_768)
    assert servers.urls() == [f"{MISTRAL_BASE}/models"]  # one read, nothing else asked


async def test_a_plain_openai_compatible_server_leaves_every_window_unknown() -> None:
    """Self-hosted but not LM Studio: its native path answers 404, the ids are listed, no window."""
    servers = FakeServers({f"{LM_STUDIO_BASE}/models": {"data": [{"id": "llama-y"}]}})

    served = await served_models(LM_STUDIO_BASE, KEY, self_hosted=True, transport=servers.transport)

    assert (served.status, served.ids, dict(served.windows)) == ("ok", ("llama-y",), {})


async def test_a_third_party_openai_compatible_api_is_never_asked_for_lm_studios_list() -> None:
    servers = FakeServers(lm_studio())

    served = await served_models(LM_STUDIO_BASE, KEY, transport=servers.transport)

    assert served.status == "ok" and dict(served.windows) == {}
    assert servers.urls() == [f"{LM_STUDIO_BASE}/models"]  # its key goes to its documented path only


async def test_a_provider_that_cannot_be_read_gives_no_window() -> None:
    servers = FakeServers({})  # every path 404
    config = ProviderConfig.from_env("local", ENV)

    assert await read_windows(config, transport=servers.transport) == {}


# ── filling and refreshing ──────────────────────────────────────────────────────────────────────────

READING: Mapping[str, Window] = {ORCA: Window(32_768, 131_072), ORCA_4B: Window(None, 65_536)}


def test_a_model_enters_with_its_providers_window_unless_the_po_set_one() -> None:
    read = with_window(ModelEntry("local", ORCA), READING)
    own = with_window(ModelEntry("local", ORCA, context=16_384), READING)
    unloaded = with_window(ModelEntry("local", ORCA_4B), READING)

    assert (read.context, read.context_source) == (32_768, "provider")
    assert (own.context, own.context_source) == (16_384, "po")
    assert (unloaded.context, unloaded.context_source) == (None, None)  # no window reported: unknown


def test_test_refreshes_a_providers_reading_and_never_the_pos_value() -> None:
    models = [
        ModelEntry("local", ORCA, context=8_192, context_source="provider"),  # reloaded since: refreshed
        ModelEntry("local", "acme/other", context=4_096, context_source="po"),  # the PO's: kept
        ModelEntry("local", "acme/unknown"),  # unknown: filled
        ModelEntry("local", ORCA_4B, context=65_536, context_source="provider"),  # not loaded now: kept
    ]
    reading = {
        **READING,
        "acme/other": Window(32_768),
        "acme/unknown": Window(16_384),
    }

    assert window_refreshes(models, reading) == {
        "local/acme/orca-chat-12b": 32_768,
        "local/acme/unknown": 16_384,
    }
    assert window_refreshes([replace(models[0], context=32_768)], reading) == {}  # the same: nothing to do


def test_a_window_without_a_source_is_the_pos_and_no_window_has_none() -> None:
    assert ModelEntry("local", ORCA, context=32_768).context_source == "po"  # typed before sources existed
    assert ModelEntry("local", ORCA, context_source="provider").context_source is None
    assert (
        replace(ModelEntry("local", ORCA, context=1, context_source="provider"), context=None).context_source
        is None
    )


def test_the_store_keeps_the_source_in_params_and_never_shows_it() -> None:
    entry = ModelEntry("local", ORCA, context=32_768, context_source="provider", params={"temperature": 0.2})
    values = _model_values(entry)
    row = CatalogModel(**{**values, "scope": ModelScope(values["scope"])})

    assert values["params"] == {"temperature": 0.2, CONTEXT_SOURCE_KEY: "provider"}
    back = _model(row)
    assert (back.context, back.context_source, dict(back.params)) == (
        32_768,
        "provider",
        {"temperature": 0.2},
    )
    assert _model_values(replace(entry, context=None))["params"] == {"temperature": 0.2}
    assert _model_columns({"context_source"}) == {"context", "params"}
    assert _model_columns({"label"}) == {"label"}


# ── the environment's first import ──────────────────────────────────────────────────────────────────


async def test_the_environments_models_enter_with_their_providers_windows_once() -> None:
    servers = FakeServers({**lm_studio(), **mistral()})
    read: list[str] = []

    async def reader(config: ProviderConfig) -> Mapping[str, Window]:
        read.append(config.name)
        return await read_windows(config, transport=servers.transport)

    store = MemoryCatalogStore(env=ENV)
    router = LLMRouter(
        ENV, source=CatalogProviders(store, ENV, lambda: None, windows=reader), masker=RecordingMasker()
    )
    await router.reload()

    windows = {m.id: (m.context, m.context_source) for m in store.models.values()}
    assert windows == {
        f"local/{ORCA}": (32_768, "provider"),
        "mistral/brise-medium-2604": (131_072, "provider"),
        "mistral/brise-gone-2501": (None, None),  # not served: unknown
    }
    assert router.client("local").config.limits == ModelLimits(context=32_768)
    await CatalogProviders(store, ENV, lambda: None, windows=reader).configs()  # another process
    assert read == ["local", "mistral"] and store.imports == 1  # read once, at the import only


async def test_an_unconfigured_provider_is_not_read_at_the_import() -> None:
    env = {"LOCAL_LLM_URL": LM_STUDIO_BASE, "LOCAL_LLM_MODEL": ORCA}  # no Mistral key
    read: list[str] = []

    async def reader(config: ProviderConfig) -> Mapping[str, Window]:
        read.append(config.name)
        return {}

    await CatalogProviders(MemoryCatalogStore(env=env), env, lambda: None, windows=reader).configs()

    assert read == ["local"]


def test_the_model_file_carries_who_set_each_window() -> None:
    catalog = Catalog(
        providers=(ProviderEntry("local", "Box", "openai_compatible", LM_STUDIO_BASE, source="env"),),
        models=(
            ModelEntry("local", ORCA, context=32_768, context_source="provider"),
            ModelEntry("local", ORCA_4B, context=16_384),
        ),
    )

    _, models = parse(export(catalog))
    legacy = "version: 1\nmodels:\n- id: local/acme/old\n  context: 8192\n"

    assert [(m.served_id, m.context_source) for m in models] == [(ORCA, "provider"), (ORCA_4B, "po")]
    assert parse(legacy)[1][0].context_source == "po"  # a file without sources: the PO's windows
