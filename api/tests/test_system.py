"""System overview, offline (mocked HTTP, fake Postgres probe): one failure never hides the rest."""

import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.system import collect

pytestmark = pytest.mark.anyio

SETTINGS = Settings(
    database_url=SecretStr("postgresql+psycopg://u:p@postgres:5432/copilot"), plane_api_key=SecretStr("k")
)
LOCAL_ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma",
    "LLM_PROVIDER": "local",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def stack(request: httpx.Request, *, down: set[str] = frozenset()) -> httpx.Response:  # type: ignore[assignment]
    host, path = request.url.host, request.url.path
    if host in down:
        raise httpx.ConnectError("refused", request=request)
    routes = {
        ("traefik", "/api/version"): {"Version": "3.8.0"},
        ("traefik", "/api/overview"): {"http": {"routers": {"total": 7, "warnings": 0, "errors": 0}}},
        ("mailpit", "/api/v1/info"): {"Version": "v1.34.1", "Messages": 3, "Unread": 2, "Tags": {"plane": 1}},
        ("plane-proxy", "/api/instances/"): {"instance": {"current_version": "1.5.1", "is_setup_done": True}},
        ("plane-proxy", "/api/v1/users/me/"): {"email": "admin@cadenza.test"},
        ("plane-proxy", "/api/v1/workspaces/cadenza/projects/"): {"results": [{"id": "p1"}]},
        ("mac-mini.test", "/v1/models"): {"data": [{"id": "gemma"}]},
    }
    if (host, path) in routes:
        return httpx.Response(200, json=routes[(host, path)])
    if host == "silo":
        return httpx.Response(200, headers={"Server": "Silo"})
    if host == "copilot-web":
        return httpx.Response(200, text="<html></html>")
    return httpx.Response(404)


async def fake_pg(dsn: str) -> dict[str, str]:
    assert dsn.startswith("postgresql+psycopg://")
    return {"version": "16.10", "pgvector": "0.8.7", "size": "9 MB", "db": "copilot"}


async def run(tmp_path: Path, down: set[str] = frozenset()) -> dict[str, dict[str, object]]:  # type: ignore[assignment]
    transport = httpx.MockTransport(lambda r: stack(r, down=down))
    llm = LLMRouter({**LOCAL_ENV, "LLM_REPLAY_DIR": str(tmp_path)}, transport=transport)
    async with httpx.AsyncClient(transport=transport) as client:
        overview = await collect(SETTINGS, client, llm, api_version="0.1.0", pg_probe=fake_pg)
    return {c.id: c.model_dump() for c in overview.components}


async def test_every_component_reports_status_version_and_details(tmp_path: Path) -> None:
    cards = await run(tmp_path)

    assert {k: v["status"] for k, v in cards.items() if v["status"] != "planned"} == {
        "traefik": "ok", "web": "ok", "api": "ok", "postgres": "ok", "silo": "ok", "mailpit": "ok",
        "plane": "ok", "llm-local": "ok", "llm-mistral": "degraded", "llm-replay": "ok",
    }  # fmt: skip
    assert cards["traefik"]["version"] == "3.8.0"
    assert cards["postgres"]["details"]["pgvector"] == "0.8.7"
    assert cards["mailpit"]["details"]["tagged plane"] == "1"
    assert cards["plane"]["details"]["api key"] == "valid"
    assert cards["llm-local"]["details"]["active"] == "yes"
    assert cards["llm-mistral"]["details"]["in the app"].startswith("locked")
    assert {cards[k]["details"]["task"] for k in ("embeddings", "storage-client", "docs-site")} == {
        "T1.2", "S2", "S4"
    }  # fmt: skip


async def test_a_down_service_is_one_red_card_not_a_broken_page(tmp_path: Path) -> None:
    cards = await run(tmp_path, down={"plane-proxy", "mac-mini.test"})

    assert cards["plane"]["status"] == "down"
    assert "ConnectError" in cards["plane"]["details"]["error"]
    assert cards["llm-local"]["status"] == "down"
    assert cards["mailpit"]["status"] == "ok"


async def test_no_secret_leaks_into_the_overview(tmp_path: Path) -> None:
    cards = await run(tmp_path)
    dumped = json.dumps(cards)
    assert "u:p@" not in dumped
    assert '"k"' not in dumped
