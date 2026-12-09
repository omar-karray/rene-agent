"""System overview, offline (mocked HTTP, fake Postgres probe): one failure never hides the rest."""

import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from app.core.embeddings import cached_model_bytes
from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.core.storage import LocalBackend, Storage
from app.platform.system import collect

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
        ("mac-mini.test", "/v1/models"): {
            "data": [{"id": "gemma"}, {"id": "text-embedding-embeddinggemma-300m"}]
        },
        ("embed.test", "/v1/models"): {"data": [{"id": "text-embedding-embeddinggemma-300m"}]},
    }
    if (host, path) in routes:
        return httpx.Response(200, json=routes[(host, path)])
    if host == "silo":
        return httpx.Response(200, headers={"Server": "Silo"})
    if host == "copilot-web":
        return httpx.Response(200, text="<html></html>")
    if host == "rene-docs.pages.dev":  # public, on Cloudflare Pages
        return httpx.Response(200, text="<html></html>")
    if host == "gated-docs.example.workers.dev":  # behind Cloudflare Access
        login = "https://team.cloudflareaccess.com/cdn-cgi/access/login/gated-docs.example.workers.dev"
        return httpx.Response(302, headers={"location": login})
    if host == "cadenza-wiki.ok-demo.workers.dev":  # public for now
        return httpx.Response(200, text="<html></html>")
    return httpx.Response(404)


async def fake_pg(dsn: str) -> dict[str, str]:
    assert dsn.startswith("postgresql+psycopg://")
    return {"version": "16.10", "pgvector": "0.8.7", "size": "9 MB", "db": "copilot"}


async def run(
    tmp_path: Path,
    down: set[str] = frozenset(),  # type: ignore[assignment]
    *,
    model_pulled: bool = True,
    env: dict[str, str] | None = None,
    **settings_update: object,
) -> dict[str, dict[str, object]]:
    models = tmp_path / "models"
    if model_pulled:
        (models / "models--onnx-community--embeddinggemma-300m-ONNX").mkdir(parents=True)
        (models / "blobs").mkdir()
        (models / "blobs" / "model.onnx").write_bytes(b"0" * 1000)
    settings = SETTINGS.model_copy(update={"embeddings_cache_dir": models, **settings_update})
    storage = Storage({"local": LocalBackend(tmp_path / "storage")}, active="local")
    transport = httpx.MockTransport(lambda r: stack(r, down=down))
    llm_env = {**LOCAL_ENV, **(env or {})}
    llm = LLMRouter(llm_env, transport=transport)
    async with httpx.AsyncClient(transport=transport) as client:
        overview = await collect(settings, client, llm, storage, api_version="0.1.0", pg_probe=fake_pg)
    return {c.id: c.model_dump() for c in overview.components}


async def test_every_component_reports_status_version_and_details(tmp_path: Path) -> None:
    cards = await run(tmp_path)

    assert {k: v["status"] for k, v in cards.items() if v["status"] != "planned"} == {
        "traefik": "ok", "web": "ok", "api": "ok", "postgres": "ok", "silo": "ok", "mailpit": "ok",
        "plane": "ok", "llm-local": "ok", "llm-mistral": "degraded",
        "storage-client": "ok", "embeddings": "ok", "docs-site": "ok", "cadenza-wiki": "ok",
    }  # fmt: skip
    assert cards["traefik"]["version"] == "3.8.0"
    assert cards["postgres"]["details"]["pgvector"] == "0.8.7"
    assert cards["mailpit"]["details"]["tagged plane"] == "1"
    assert cards["plane"]["details"]["api key"] == "valid"
    assert cards["llm-local"]["details"]["active"] == "yes"
    assert (
        cards["llm-local"]["name"] == "Mac mini · self-hosted"
    )  # LOCAL_LLM_LABEL's default: no product name
    assert "in the app" not in cards["llm-mistral"]["details"]  # usable since TT.1: PII masked, never locked
    assert cards["storage-client"]["details"]["active"] == "local"
    assert cards["embeddings"]["details"] == {
        "backend": "model server",
        "model": "text-embedding-embeddinggemma-300m",
        "dimension": "768",
        "server": "the self-hosted LLM's",
        "health": "ok",
    }


async def test_the_self_hosted_card_is_named_after_where_it_runs(tmp_path: Path) -> None:
    """TC.21: LOCAL_LLM_LABEL names the card, down or not; the server product is never in it."""
    cards = await run(tmp_path, env={"LOCAL_LLM_LABEL": "GPU box"})
    assert cards["llm-local"]["name"] == "GPU box · self-hosted"
    cards = await run(tmp_path / "down", down={"mac-mini.test"}, env={"LOCAL_LLM_LABEL": "GPU box"})
    assert cards["llm-local"]["name"] == "GPU box · self-hosted"


async def test_embeddings_on_their_own_server_are_checked_there(tmp_path: Path) -> None:
    """EMBEDDINGS_URL (ADR-078): the card checks that server, so the chat server being down does not touch
    it."""
    cards = await run(tmp_path, down={"mac-mini.test"}, env={"EMBEDDINGS_URL": "http://embed.test/v1"})
    assert cards["llm-local"]["status"] == "down"
    assert cards["embeddings"]["status"] == "ok"
    assert cards["embeddings"]["details"]["server"] == "its own (EMBEDDINGS_URL)"


async def test_the_embedding_model_not_served_is_a_degraded_card_naming_what_is(tmp_path: Path) -> None:
    cards = await run(tmp_path, embeddings_model="text-embedding-other")

    assert cards["embeddings"]["status"] == "degraded"
    assert str(cards["embeddings"]["details"]["health"]).startswith("model_missing: served: ['gemma'")


async def test_the_in_process_fallback_shows_its_files(tmp_path: Path) -> None:
    cards = await run(tmp_path, embeddings_backend="local")

    assert cards["embeddings"]["status"] == "ok"
    assert cards["embeddings"]["details"]["backend"] == "in process"
    assert cards["embeddings"]["details"]["in this process"] == "loads on first use"


def test_linked_model_files_are_counted_once(tmp_path: Path) -> None:
    blob = tmp_path / "blobs" / "model.onnx"
    blob.parent.mkdir()
    blob.write_bytes(b"0" * 1000)
    snapshot = tmp_path / "models--onnx-community--embeddinggemma-300m-ONNX" / "snapshots"
    snapshot.mkdir(parents=True)
    (snapshot / "model.onnx").symlink_to(blob)
    (snapshot / "model.onnx_data").hardlink_to(blob)
    assert cached_model_bytes(tmp_path) == 1000


async def test_published_sites_carry_their_link_and_who_can_read_them(tmp_path: Path) -> None:
    cards = await run(tmp_path)

    assert cards["docs-site"]["url"] == "https://rene-docs.pages.dev"
    assert cards["docs-site"]["details"]["access"] == "public"
    assert cards["cadenza-wiki"]["details"]["access"] == "public"
    assert cards["cadenza-wiki"]["details"]["deploy"] == "make cadenza-deploy"


async def test_a_docs_site_behind_cloudflare_access_says_a_login_is_needed(tmp_path: Path) -> None:
    cards = await run(tmp_path, docs_site_url="https://gated-docs.example.workers.dev")

    assert cards["docs-site"]["details"]["access"] == "Cloudflare Access (login)"


async def test_an_unreachable_site_keeps_its_link(tmp_path: Path) -> None:
    cards = await run(tmp_path, down={"cadenza-wiki.ok-demo.workers.dev"})

    assert cards["cadenza-wiki"]["status"] == "down"
    assert cards["cadenza-wiki"]["url"] == "https://cadenza-wiki.ok-demo.workers.dev"


async def test_a_missing_embedding_model_says_how_to_fix_it(tmp_path: Path) -> None:
    cards = await run(tmp_path, model_pulled=False, embeddings_backend="local")

    assert cards["embeddings"]["status"] == "down"
    assert cards["embeddings"]["details"]["fix"] == "make embeddings-pull"


async def test_a_down_service_is_one_red_card_not_a_broken_page(tmp_path: Path) -> None:
    cards = await run(tmp_path, down={"plane-proxy", "mac-mini.test"})

    assert cards["plane"]["status"] == "down"
    assert "ConnectError" in cards["plane"]["details"]["error"]
    assert cards["llm-local"]["status"] == "down"
    assert cards["embeddings"]["status"] == "down"  # the same server: both cards say so
    assert cards["mailpit"]["status"] == "ok"


async def test_no_secret_leaks_into_the_overview(tmp_path: Path) -> None:
    cards = await run(tmp_path)
    dumped = json.dumps(cards)
    assert "u:p@" not in dumped
    assert '"k"' not in dumped
