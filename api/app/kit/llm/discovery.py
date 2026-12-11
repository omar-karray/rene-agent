"""What a provider serves (ADR-121): `GET {base}/models`, the OpenAI-compatible list both protocols answer.

« Test connection » and « Add from provider » read it: the status, the latency, the ids it serves. No text is
sent, the key goes only in the `Authorization` header, and nothing of the answer but its ids is kept.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Literal

import httpx

from app.core.llm.config import CONNECT_TIMEOUT_S

ConnectionStatus = Literal["ok", "unreachable", "refused", "not_openai"]


@dataclass(frozen=True)
class Served:
    status: ConnectionStatus
    latency_ms: int | None
    detail: str
    ids: tuple[str, ...] = ()


async def served_models(
    base_url: str, api_key: str, *, transport: httpx.AsyncBaseTransport | None = None
) -> Served:
    """The ids `base_url` serves, sorted. `refused`: the server answered with an error status (a wrong key, a
    wrong path); its body is not read back, it may quote the key."""
    if not base_url.startswith("http"):
        return Served("unreachable", None, "no base URL")
    t0 = time.monotonic()
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(5.0, connect=CONNECT_TIMEOUT_S), transport=transport
        ) as c:
            response = await c.get(
                f"{base_url.rstrip('/')}/models", headers={"Authorization": f"Bearer {api_key}"}
            )
    except httpx.HTTPError as e:
        return Served("unreachable", None, type(e).__name__)
    latency = round((time.monotonic() - t0) * 1000)
    if response.status_code != 200:
        return Served("refused", latency, f"HTTP {response.status_code}")
    try:
        listed = response.json().get("data", [])
    except (ValueError, AttributeError):
        return Served("not_openai", latency, "not an OpenAI-compatible /models")
    # Google's OpenAI endpoint names its models `models/<id>` in this list and `<id>` in a chat call
    ids = {str(m["id"]).removeprefix("models/") for m in listed if isinstance(m, dict) and m.get("id")}
    return Served("ok", latency, "", tuple(sorted(ids)))
