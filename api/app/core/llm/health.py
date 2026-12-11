"""A provider's health: `GET {base_url}/models`, no customer text sent."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

import httpx

from app.core.llm.config import CONNECT_TIMEOUT_S, ProviderConfig

HealthStatus = Literal["ok", "unreachable", "misconfigured", "model_missing"]


@dataclass(frozen=True)
class Health:
    provider: str
    status: HealthStatus
    model: str
    latency_ms: int | None
    detail: str = ""
    # the model ids the server listed, sorted (empty when it did not answer): the console's connection test
    # reads them (`console/providers.py`); `LLMRouter.health` leaves them out
    served: tuple[str, ...] = ()


async def check_health(
    config: ProviderConfig, *, transport: httpx.AsyncBaseTransport | None = None
) -> Health:
    """`GET {base_url}/models`: reachable, authorised, serving the configured model. No customer text sent."""
    if not config.configured:
        return Health(config.name, "misconfigured", config.model, None, "URL, model or key missing in .env")
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(5.0, connect=CONNECT_TIMEOUT_S), transport=transport
        ) as client:
            response = await client.get(
                f"{config.base_url.rstrip('/')}/models", headers={"Authorization": f"Bearer {config.api_key}"}
            )
    except httpx.HTTPError as e:
        return Health(config.name, "unreachable", config.model, None, type(e).__name__)
    latency = round((time.monotonic() - t0) * 1000)
    if response.status_code != 200:
        return Health(config.name, "misconfigured", config.model, latency, f"HTTP {response.status_code}")
    try:
        listed = response.json().get("data", [])
    except (ValueError, AttributeError):  # not JSON, or not an object: not an OpenAI-compatible `/models`
        return Health(config.name, "misconfigured", config.model, latency, "not an OpenAI-compatible /models")
    served = tuple(sorted({str(m["id"]) for m in listed if isinstance(m, dict) and m.get("id")}))
    if config.model not in served:
        return Health(config.name, "model_missing", config.model, latency, f"served: {list(served)}", served)
    return Health(config.name, "ok", config.model, latency, served=served)
