"""The catalog as the router's providers (`core.llm.ProviderSource`, ADR-121).

- **An environment provider** (`local`, `mistral`) keeps its URL, key, default model, label and concurrency
  from `.env`, read at each start as before; the catalog adds what the console decided: whether it is enabled,
  the models added to it (`Add from provider`), the ones disabled, and each model's quirks, context window and
  maximum output. A model `.env` lists stays allowed unless the catalog disables it, so a beta whose catalog
  holds only the imported models runs exactly as before.
- **A console provider** is wholly the catalog's: its URL, protocol and concurrency, its key opened from
  `provider_secret` (or read from the `.env` name it gives), its enabled models (the first product one is its
  default), and its privacy class, which decides the masking (hard rule 12): `third_party` is masked whatever
  its name.

The environment's providers are imported into the catalog on first need (`store.import_environment`, once),
each model with the window its provider reports then (`windows.py`), when the host gives a reader.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import replace

from app.core.llm.config import (
    DEFAULT_LOCAL_API_KEY,
    PROVIDERS,
    ModelLimits,
    ModelProvider,
    ProviderConfig,
    Quirk,
)
from app.kit.llm.catalog import Catalog, ModelEntry, ProviderEntry
from app.kit.llm.discovery import Window
from app.kit.llm.environment import environment_models, environment_providers
from app.kit.llm.secrets import Sealed, SecretBox, SecretsUnavailable
from app.kit.llm.store import CatalogStore
from app.kit.llm.windows import WindowReader, with_window

log = logging.getLogger(__name__)


def _ids(models: tuple[ModelEntry, ...], scope: str) -> tuple[str, ...]:
    return tuple(m.served_id for m in models if m.enabled and m.scope == scope)


def _quirks(models: tuple[ModelEntry, ...]) -> dict[str, tuple[Quirk, ...]]:
    return {m.served_id: m.quirks for m in models if m.quirks}


def _limits(models: tuple[ModelEntry, ...]) -> dict[str, ModelLimits]:
    """Each model's window and output cap the catalog declares (ADR-061: René fits each call in its model's
    window); a model that declares neither is left out (unknown)."""
    return {
        m.served_id: ModelLimits(context=m.context, max_output=m.max_output)
        for m in models
        if m.context is not None or m.max_output is not None
    }


def environment_config(name: ModelProvider, env: Mapping[str, str], catalog: Catalog) -> ProviderConfig:
    """An environment provider: `.env`'s configuration, the catalog's additions and refusals."""
    base = ProviderConfig.from_env(name, env)
    models = catalog.models_of(name)
    disabled = {m.served_id for m in models if not m.enabled}
    product = tuple(dict.fromkeys(m for m in (*base.allowed, *_ids(models, "product")) if m not in disabled))
    lab = tuple(dict.fromkeys(m for m in (*base.lab_models, *_ids(models, "lab")) if m not in disabled))
    entry = catalog.provider(name)
    return replace(
        base,
        models=base.models if product == base.allowed else product,
        lab_models=lab,
        enabled=True if entry is None else entry.enabled,
        model_quirks=_quirks(models),
        model_limits=_limits(models),
    )


def console_config(entry: ProviderEntry, catalog: Catalog, key: str) -> ProviderConfig:
    """A console provider, wholly the catalog's."""
    models = catalog.models_of(entry.id)
    product = _ids(models, "product")
    return ProviderConfig(
        name=entry.id,
        base_url=entry.base_url,
        # a self-hosted server without auth takes any bearer; the client library needs one
        api_key=key or (DEFAULT_LOCAL_API_KEY if entry.privacy == "self_hosted" else ""),
        model=product[0] if product else "",
        cloud=entry.privacy == "third_party",
        concurrency=entry.concurrency,
        models=product,
        lab_models=_ids(models, "lab"),
        label=entry.label,
        protocol=entry.protocol,
        enabled=entry.enabled,
        listed_in="catalog",
        model_quirks=_quirks(models),
        model_limits=_limits(models),
    )


def open_key(
    entry: ProviderEntry, sealed: Sealed | None, box: SecretBox | None, env: Mapping[str, str]
) -> str:
    """A console provider's key: sealed in the catalog, else the `.env` name it gives; "" when neither opens.
    A key that cannot be opened is logged by provider and reason, never by value."""
    if sealed is not None:
        if box is None:
            log.warning(
                "the key of %s is sealed but SECRETS_KEY is not set: the provider cannot run", entry.id
            )
            return ""
        try:
            return box.open(entry.id, sealed)
        except SecretsUnavailable as e:
            log.warning("%s", e)
            return ""
    return env.get(entry.key_env, "") if entry.key_env else ""


def provider_configs(
    catalog: Catalog, sealed: Mapping[str, Sealed], box: SecretBox | None, env: Mapping[str, str]
) -> dict[str, ProviderConfig]:
    """Every provider the router runs on: the environment's first (always, whatever the catalog holds), then
    each console provider in the catalog's order."""
    configs: dict[str, ProviderConfig] = {name: environment_config(name, env, catalog) for name in PROVIDERS}
    for entry in catalog.providers:
        if entry.source == "console" and entry.id not in configs:
            configs[entry.id] = console_config(
                entry, catalog, open_key(entry, sealed.get(entry.id), box, env)
            )
    return configs


class CatalogProviders:
    """The router's `ProviderSource`: reads the catalog (importing the environment's providers the first
    time) and builds every provider's configuration. `box` is read at each call, so a master key set or
    rotated in `.env` needs only the API's restart that applies `.env`. `windows` reads what each provider
    reports of its models' windows at that first import (None: not read, as in the tests)."""

    def __init__(
        self,
        store: CatalogStore,
        env: Mapping[str, str],
        box: Callable[[], SecretBox | None],
        windows: WindowReader | None = None,
    ) -> None:
        self._store, self._env, self._box, self._windows = store, env, box, windows
        self._imported = False

    async def ensure_imported(self) -> None:
        if not self._imported:
            models = environment_models(self._env)
            if self._windows is not None and not await self._environment_stored():
                models = await self._windowed(models, self._windows)
            await self._store.import_environment(environment_providers(self._env), models)
            self._imported = True

    async def _environment_stored(self) -> bool:
        """Whether the environment's providers are in the catalog already (the import then adds nothing)."""
        return any(p.source == "env" for p in (await self._store.load()).providers)

    async def _windowed(self, models: tuple[ModelEntry, ...], read: WindowReader) -> tuple[ModelEntry, ...]:
        """The environment's models with the windows their configured providers report now."""
        windows: dict[str, Mapping[str, Window]] = {}
        for name in PROVIDERS:
            config = ProviderConfig.from_env(name, self._env)
            if config.configured:
                windows[name] = await read(config)
        return tuple(with_window(m, windows.get(m.provider_id, {})) for m in models)

    async def catalog(self) -> Catalog:
        await self.ensure_imported()
        return await self._store.load()

    async def configs(self) -> Mapping[str, ProviderConfig]:
        catalog = await self.catalog()
        sealed = await self._store.sealed() if any(k.via == "console" for k in catalog.keys.values()) else {}
        try:
            box = self._box()
        except SecretsUnavailable as e:  # a malformed master key: the console providers' keys stay closed
            log.warning("%s", e)
            box = None
        return provider_configs(catalog, sealed, box, self._env)
