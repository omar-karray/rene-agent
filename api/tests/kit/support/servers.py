"""Model servers as a test sees them: an `httpx` transport that answers the fixture of each URL it knows and
404 to the rest, and keeps every request it got (URL and `Authorization` only). No network: the console kit's
`GET /models` and the windows' reads go through it (`ConsolePlug.transport`, `read_windows(transport=)`).

The fixtures (`tests/fixtures/model_servers/`) are LM Studio's `/v1/models` and native `/api/v0/models`, and
Mistral's `/v1/models`, in their documented shape, with invented ids and no real hostnames.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

FIXTURES = Path(__file__).parents[2] / "fixtures/model_servers"
LM_STUDIO_BASE = "http://box.test:1234/v1"
MISTRAL_BASE = "https://cloud.example.test/v1"


def fixture(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text())


def lm_studio(base: str = LM_STUDIO_BASE, native: Any | None = None) -> dict[str, Any]:
    """An LM Studio at `base`: its OpenAI-compatible list and its native one (`native` replaces the fixture's,
    as after a model reloaded with another context)."""
    root = base.removesuffix("/v1")
    return {
        f"{base}/models": fixture("lm_studio_v1_models.json"),
        f"{root}/api/v0/models": fixture("lm_studio_api_v0_models.json") if native is None else native,
    }


def mistral(base: str = MISTRAL_BASE) -> dict[str, Any]:
    return {f"{base}/models": fixture("mistral_v1_models.json")}


def loaded_with(context: int, served_id: str = "acme/orca-chat-12b") -> Any:
    """The native list with `served_id` loaded at `context` tokens."""
    native = fixture("lm_studio_api_v0_models.json")
    for model in native["data"]:
        if model["id"] == served_id:
            model["loaded_context_length"] = context
    return native


@dataclass
class FakeServers:
    """URL → JSON body answered 200; any other URL 404."""

    routes: dict[str, Any] = field(default_factory=dict)
    seen: list[tuple[str, str | None]] = field(default_factory=list)  # (URL, Authorization)

    def answer(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.seen.append((url, request.headers.get("authorization")))
        if url in self.routes:
            return httpx.Response(200, json=self.routes[url])
        return httpx.Response(404, json={"error": "not found"})

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.answer)

    def urls(self) -> list[str]:
        return [url for url, _ in self.seen]
