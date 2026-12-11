"""What a provider serves (ADR-121): `GET {base}/models`, the OpenAI-compatible list both protocols answer,
and each served model's context window as the provider itself reports it (ADR-061, amended: never guessed).

« Test connection » and « Add from provider » read it: the status, the latency, the ids it serves and their
windows. No text is sent, the key goes only in the `Authorization` header, and nothing of the answer but the
ids and the window numbers is kept.

Where a window comes from, per protocol:
- **Mistral**: its `/v1/models` gives `max_context_length` per model, the window a call gets.
- **A self-hosted OpenAI-compatible server**: its `/v1/models` gives no window. When it is LM Studio, its
  native list (`GET {base without /v1}/api/v0/models`) gives `loaded_context_length`, the window the model is
  loaded with now (the one that matters: a longer prompt is cut by the server), and `max_context_length`, the
  most it could be loaded with. A model not loaded has no window yet. Any other server answers that path with
  an error and its windows stay unknown. A third-party OpenAI-compatible API is not asked: it is not LM
  Studio, and its key goes to no path but the one it documents.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx

from app.core.llm.config import CONNECT_TIMEOUT_S, ProviderProtocol

ConnectionStatus = Literal["ok", "unreachable", "refused", "not_openai"]
OPENAI_SUFFIX = "/v1"
LM_STUDIO_MODELS = "/api/v0/models"


@dataclass(frozen=True)
class Window:
    """A served model's context window as its provider reports it, in tokens. `context`: the window a call
    gets now (LM Studio: the length the model is loaded with; Mistral: its maximum); `max_context`: the most
    it could be loaded with, when the server says both. None: not reported."""

    context: int | None
    max_context: int | None = None


@dataclass(frozen=True)
class Served:
    status: ConnectionStatus
    latency_ms: int | None
    detail: str
    ids: tuple[str, ...] = ()
    windows: Mapping[str, Window] = field(default_factory=dict, hash=False)  # served id → its window


def lm_studio_models_url(base_url: str) -> str | None:
    """LM Studio's native model list beside an OpenAI-compatible base (`http://host:1234/v1`); None when the
    base does not end in `/v1` (not LM Studio's layout)."""
    base = base_url.rstrip("/")
    if not base.endswith(OPENAI_SUFFIX):
        return None
    return base.removesuffix(OPENAI_SUFFIX) + LM_STUDIO_MODELS


def _tokens(value: object) -> int | None:
    """A token count as a server wrote it: a positive whole number, else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _listed(body: Any) -> list[dict[str, Any]]:
    data = body.get("data", []) if isinstance(body, dict) else []
    return [m for m in data if isinstance(m, dict) and m.get("id")] if isinstance(data, list) else []


def _served_id(model: Mapping[str, Any]) -> str:
    # Google's OpenAI endpoint names its models `models/<id>` in this list and `<id>` in a chat call
    return str(model["id"]).removeprefix("models/")


def mistral_windows(body: Any) -> dict[str, Window]:
    """Mistral's `/v1/models`: each model's `max_context_length`, the window a call gets."""
    windows = {_served_id(m): Window(_tokens(m.get("max_context_length"))) for m in _listed(body)}
    return {i: w for i, w in windows.items() if w.context is not None}


def lm_studio_windows(body: Any) -> dict[str, Window]:
    """LM Studio's `/api/v0/models`: each model's loaded window and the most it could be loaded with."""
    windows = {
        _served_id(m): Window(_tokens(m.get("loaded_context_length")), _tokens(m.get("max_context_length")))
        for m in _listed(body)
    }
    return {i: w for i, w in windows.items() if w.context is not None or w.max_context is not None}


async def _lm_studio(c: httpx.AsyncClient, base_url: str, headers: Mapping[str, str]) -> dict[str, Window]:
    """The native list's windows; none when the server is not LM Studio (an error status, not its JSON)."""
    url = lm_studio_models_url(base_url)
    if url is None:
        return {}
    try:
        response = await c.get(url, headers=headers)
        return lm_studio_windows(response.json()) if response.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        return {}


async def served_models(
    base_url: str,
    api_key: str,
    *,
    protocol: ProviderProtocol = "openai_compatible",
    self_hosted: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Served:
    """The ids `base_url` serves, sorted, with the windows its provider reports. `refused`: the server
    answered with an error status (a wrong key, a wrong path); its body is not read back, it may quote the
    key."""
    if not base_url.startswith("http"):
        return Served("unreachable", None, "no base URL")
    headers = {"Authorization": f"Bearer {api_key}"}
    t0 = time.monotonic()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(5.0, connect=CONNECT_TIMEOUT_S), transport=transport
    ) as c:
        try:
            response = await c.get(f"{base_url.rstrip('/')}/models", headers=headers)
        except httpx.HTTPError as e:
            return Served("unreachable", None, type(e).__name__)
        latency = round((time.monotonic() - t0) * 1000)
        if response.status_code != 200:
            return Served("refused", latency, f"HTTP {response.status_code}")
        try:
            body = response.json()
            listed = body.get("data", [])
        except (ValueError, AttributeError):
            return Served("not_openai", latency, "not an OpenAI-compatible /models")
        ids = {_served_id(m) for m in listed if isinstance(m, dict) and m.get("id")}
        if protocol == "mistral":
            windows = mistral_windows(body)
        elif self_hosted:
            windows = await _lm_studio(c, base_url, headers)
        else:
            windows = {}
    return Served("ok", latency, "", tuple(sorted(ids)), {i: w for i, w in windows.items() if i in ids})
