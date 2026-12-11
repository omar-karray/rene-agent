"""The providers `.env` defines, as catalog entries (ADR-121).

On first start with no provider in the database, the store imports these once (`store.import_environment`),
so the beta changes nothing: `local` (the self-hosted server) and `mistral` (the cloud API), each with the
models `.env` lists. They stay the environment's: the console shows them « from the environment » and edits
them nowhere; their URL, key and default model keep being read from `.env` at each start (`configs.py`). Only
the key's `.env` name is stored, never its value; the base URL without credentials, query or fragment.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import partial

from app.core.llm.config import PROVIDERS, ProviderConfig
from app.core.llm.quirks import known_quirks
from app.kit.llm.catalog import ModelEntry, ProviderEntry
from app.kit.llm.urls import public_url

# The `.env` name of each environment provider's key (the console shows it, set or not).
KEY_ENV: dict[str, str] = {"local": "LOCAL_LLM_API_KEY", "mistral": "MISTRAL_API_KEY"}


def environment_providers(env: Mapping[str, str]) -> tuple[ProviderEntry, ...]:
    return tuple(_entry(ProviderConfig.from_env(name, env)) for name in PROVIDERS)


def _entry(config: ProviderConfig) -> ProviderEntry:
    return ProviderEntry(
        id=config.name,
        label=config.label,
        protocol=config.protocol,
        base_url=public_url(config.base_url) or "",
        privacy=config.privacy,
        concurrency=config.concurrency,
        source="env",
        key_env=KEY_ENV[config.name],
        created_by="system",
    )


def environment_models(env: Mapping[str, str]) -> tuple[ModelEntry, ...]:
    """Each environment provider's models as `.env` lists them: the product's (`allowed`), then the lab's,
    each with the quirks its family is known to need (`known_quirks`: Gemma 4 on the self-hosted server)."""
    models: list[ModelEntry] = []
    for name in PROVIDERS:
        config = ProviderConfig.from_env(name, env)
        quirks = partial(known_quirks, privacy=config.privacy)
        models += [ModelEntry(name, m, quirks=quirks(m)) for m in config.allowed]
        models += [ModelEntry(name, m, scope="lab", quirks=quirks(m)) for m in config.lab_only]
    return tuple(models)
