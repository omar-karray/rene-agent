"""Each catalog model's context window, from its provider (ADR-061 and ADR-121, amended 2026-12-11).

René fits every chat call in its model's window; a window typed by hand drifts (LM Studio reloads a model with
another context), and an unknown one falls back to a default too small for the chat. So the window is the
provider's reading (`discovery.served_models`), never a guess nor a table of published values:

- **at entry**: a model added to the catalog (`POST /models`, the environment's first import) takes the
  window its provider reports, when the PO did not set one (`with_window`);
- **at « Test »**: a model whose window came from the provider, or is still unknown, takes the one it reports
  now when it differs (`window_refreshes`); the PO's own value is never overwritten, and a model the provider
  reports no window for (LM Studio: not loaded now) keeps its last reading.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import replace

import httpx

from app.core.llm.config import ProviderConfig
from app.kit.llm.catalog import ModelEntry
from app.kit.llm.discovery import Window, served_models

type WindowReader = Callable[[ProviderConfig], Awaitable[Mapping[str, Window]]]


async def read_windows(
    config: ProviderConfig, *, transport: httpx.AsyncBaseTransport | None = None
) -> Mapping[str, Window]:
    """The windows `config`'s provider reports, by served id; none when it cannot be read now."""
    served = await served_models(
        config.base_url,
        config.api_key,
        protocol=config.protocol,
        self_hosted=not config.cloud,
        transport=transport,
    )
    return served.windows if served.status == "ok" else {}


def with_window(model: ModelEntry, windows: Mapping[str, Window]) -> ModelEntry:
    """`model` as it enters the catalog: its own window when it has one, else its provider's reading."""
    window = windows.get(model.served_id)
    if model.context is not None or window is None or window.context is None:
        return model
    return replace(model, context=window.context, context_source="provider")


def window_refreshes(models: Sequence[ModelEntry], windows: Mapping[str, Window]) -> dict[str, int]:
    """Catalog id → the window to store, for each model whose provider now reports another than it holds and
    whose window is not the PO's."""
    refreshes: dict[str, int] = {}
    for model in models:
        window = windows.get(model.served_id)
        if model.context_source == "po" or window is None or window.context is None:
            continue
        if window.context != model.context:
            refreshes[model.id] = window.context
    return refreshes
