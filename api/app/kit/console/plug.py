"""How a host plugs the kit's console routes in (ADR-121): one call, `plug`, at start-up.

The kit knows nothing of its host: the host gives it the catalog's store, its LLM router, its master key, who
may see a key's details (an admin), which graphs use which catalog model (« used by », and what keeps a
provider or a model from being deleted), its environment (the models `.env` lists stay), the model file's
title, and where `GET /models` goes (a transport, tests only). René plugs his in `app/console/catalog.py`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

import httpx
from fastapi import Request

from app.core.llm.router import LLMRouter
from app.kit.llm.secrets import SecretBox
from app.kit.llm.store import CatalogStore


def _now() -> datetime:
    return datetime.now(UTC)


async def _nobody() -> Mapping[str, tuple[str, ...]]:
    return {}


@dataclass(frozen=True)
class ConsolePlug:
    store: CatalogStore
    router: Callable[[], LLMRouter]
    secrets: Callable[[], SecretBox | None]  # the master key's box; None: `SECRETS_KEY` is not set
    admin: Callable[[Request], bool]  # sees who set a key and when (a reader sees « set », nothing more)
    # each catalog model id → the graphs assigned to it (the model detail's « used by »)
    usage: Callable[[], Awaitable[Mapping[str, tuple[str, ...]]]] = _nobody
    clock: Callable[[], datetime] = _now  # a verification's date: the real clock
    env: Mapping[str, str] = field(default_factory=dict)  # the host's environment (`.env`'s models)
    model_file_title: str = "Model file"  # the exported file's first line names it
    transport: httpx.AsyncBaseTransport | None = field(default=None)  # `GET /models` (tests)


_plugged: list[ConsolePlug] = []


def plug(console: ConsolePlug) -> None:
    """The host's parts for the kit's routes; a second call replaces the first (tests)."""
    _plugged[:] = [console]


def get_plug() -> ConsolePlug:
    if not _plugged:
        raise RuntimeError("the kit's console is not plugged: call app.kit.console.plug.plug() at start-up")
    return _plugged[0]
