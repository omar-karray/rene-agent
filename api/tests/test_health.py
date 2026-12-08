"""Liveness and readiness (T0.4), offline: pure status rules, the checks on a mocked stack, the endpoints."""

import asyncio
import json
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.core.storage import LocalBackend, S3Backend, Storage
from app.health import (
    Check,
    CheckStatus,
    collect_checks,
    failure_detail,
    overall_status,
    provider_verdict,
    replay_verdict,
    required_checks,
    run_checks,
)
from app.llm_routes import get_llm_router
from app.main import app
from app.probes import PgProbe

pytestmark = pytest.mark.anyio

SECRETS = ("db-password", "plane-key-secret", "s3-secret", "lmstudio-secret", "mistral-secret")
SETTINGS = Settings(
    database_url=SecretStr("postgresql+psycopg://copilot:db-password@postgres:5432/copilot"),
    plane_api_key=SecretStr("plane-key-secret"),
    s3_secret_access_key=SecretStr("s3-secret"),
)
ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma",
    "LMSTUDIO_API_KEY": "lmstudio-secret",
    "MISTRAL_API_KEY": "mistral-secret",
    "LLM_PROVIDER": "local",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def check(id: str, status: CheckStatus, required: bool = False) -> Check:
    return Check.model_validate({"id": id, "label": id, "status": status, "required": required})


# ── Status rules ────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([("ok", True), ("ok", False)], "ok"),
        ([("ok", True), ("disabled", False), ("disabled", True)], "ok"),
        ([("ok", True), ("down", False)], "degraded"),
        ([("degraded", True), ("ok", False)], "degraded"),
        ([("down", True), ("ok", False)], "down"),
    ],
)
def test_overall_status(statuses: list[tuple[CheckStatus, bool]], expected: str) -> None:
    checks = [check("plane", status, required) for status, required in statuses]
    assert overall_status(checks) == expected


def test_required_checks_follow_the_active_provider() -> None:
    assert required_checks("local") == {"database", "storage", "llm_local"}
    assert required_checks("replay") == {"database", "storage", "llm_replay"}


def test_a_locked_provider_is_disabled_whatever_its_server_says() -> None:
    assert provider_verdict({"status": "ok"}, locked=True) == (
        "disabled",
        "verrouillé jusqu'à la pseudonymisation (TT.1)",
    )


def test_provider_verdicts() -> None:
    def health(status: str, detail: str = "") -> dict[str, str]:
        return {"status": status, "model": "gemma", "detail": detail}

    assert provider_verdict(health("ok"), locked=False) == ("ok", "gemma")
    assert provider_verdict(health("unreachable", "ConnectTimeout"), locked=False) == (
        "down",
        "injoignable (ConnectTimeout)",
    )
    assert provider_verdict(health("model_missing"), locked=False) == (
        "down",
        "modèle gemma non servi",
    )
    failed = provider_verdict(None, locked=False, failure="pas de réponse")
    assert failed == ("down", "pas de réponse")
    # an inactive provider with no key in .env is a choice, not a failure (Mistral is never locked since TT.1)
    assert provider_verdict(health("misconfigured"), locked=False, unset=True) == (
        "disabled",
        "non configuré",
    )


def test_empty_replay_is_a_missing_fallback_or_a_dead_provider() -> None:
    assert replay_verdict(3, active=False) == ("ok", "3 réponses enregistrées")
    assert replay_verdict(0, active=False)[0] == "disabled"  # not set up yet: not a failure
    assert replay_verdict(0, active=True)[0] == "down"


def test_failure_details_name_the_error_type_only() -> None:
    assert failure_detail(TimeoutError(), 3.5) == "pas de réponse en 3,5 s"
    assert failure_detail(OSError("postgres:5432 password=db-password"), 3.5) == "injoignable (OSError)"


# ── Checks on a mocked stack ────────────────────────────────────────────────────────────────────────


def stack(request: httpx.Request, *, down: frozenset[str] = frozenset()) -> httpx.Response:
    host, path = request.url.host, request.url.path
    if host in down:
        raise httpx.ConnectError("refused", request=request)
    routes = {
        ("mailpit", "/api/v1/info"): {"Version": "v1.34.1", "Messages": 3, "Unread": 1},
        ("plane-proxy", "/api/instances/"): {"instance": {"current_version": "1.5.1", "is_setup_done": True}},
        ("plane-proxy", "/api/v1/users/me/"): {"email": "admin@cadenza.test"},
        ("plane-proxy", "/api/v1/workspaces/cadenza/projects/"): {"results": [{"id": "p1"}, {"id": "p2"}]},
        ("mac-mini.test", "/v1/models"): {"data": [{"id": "gemma"}]},
        ("api.mistral.ai", "/v1/models"): {"data": [{"id": "mistral-medium-2604"}]},
    }
    if (host, path) in routes:
        return httpx.Response(200, json=routes[(host, path)])
    return httpx.Response(404)


async def healthy_pg(dsn: str) -> dict[str, str]:
    return {"version": "16.10", "pgvector": "0.8.7", "size": "9 MB", "db": "copilot"}


async def run(
    tmp_path: Path,
    *,
    down: frozenset[str] = frozenset(),
    pg_probe: PgProbe = healthy_pg,
    storage_active: str = "local",
    limit_s: float = 3.5,
) -> list[Check]:
    transport = httpx.MockTransport(lambda r: stack(r, down=down))
    replay = tmp_path / "replay"
    replay.mkdir(exist_ok=True)
    (replay / "recorded.json").write_text("{}")
    llm = LLMRouter({**ENV, "LLM_REPLAY_DIR": str(replay)}, transport=transport)
    s3 = S3Backend(  # no endpoint: `misconfigured` without any network call
        endpoint_url="", region="us-east-1", access_key_id="", secret_access_key="s3-secret", bucket="b"
    )
    storage = Storage({"s3": s3, "local": LocalBackend(tmp_path / "storage")}, active=storage_active)
    async with httpx.AsyncClient(transport=transport) as client:
        return await collect_checks(SETTINGS, client, llm, storage, pg_probe=pg_probe, limit_s=limit_s)


async def test_a_healthy_stack_is_ok_with_mistral_available(tmp_path: Path) -> None:
    checks = await run(tmp_path)

    assert {c.id: (c.status, c.required) for c in checks} == {
        "database": ("ok", True), "storage": ("ok", True), "mailpit": ("ok", False), "plane": ("ok", False),
        "llm_local": ("ok", True), "llm_mistral": ("ok", False), "llm_replay": ("ok", False),
    }  # fmt: skip
    by_id = {c.id: c for c in checks}
    assert by_id["storage"].label == "Stockage (local)"
    assert by_id["database"].detail == "PostgreSQL 16.10, pgvector 0.8.7"
    assert by_id["plane"].detail == "2 projets"
    assert by_id["llm_mistral"].detail == "mistral-medium-2604"  # usable since TT.1 (PII masked)
    assert overall_status(checks) == "ok"


async def test_optional_dependencies_degrade_required_ones_take_the_app_down(tmp_path: Path) -> None:
    degraded = await run(tmp_path, down=frozenset({"plane-proxy", "mailpit"}))
    assert overall_status(degraded) == "degraded"

    down = await run(tmp_path, down=frozenset({"mac-mini.test"}))
    local = next(c for c in down if c.id == "llm_local")
    assert (local.status, local.detail) == ("down", "injoignable (ConnectError)")
    assert overall_status(down) == "down"

    no_storage = await run(tmp_path, storage_active="s3")
    storage = next(c for c in no_storage if c.id == "storage")
    assert (storage.label, storage.status, storage.required) == ("Stockage (silo)", "down", True)


async def test_a_stalled_dependency_is_cut_at_the_timeout(tmp_path: Path) -> None:
    async def stalled_pg(dsn: str) -> dict[str, str]:
        await asyncio.sleep(30)
        raise AssertionError("not reached")

    started = time.monotonic()
    checks = await run(tmp_path, pg_probe=stalled_pg, limit_s=0.2)

    assert time.monotonic() - started < 1.0
    database = next(c for c in checks if c.id == "database")
    assert (database.status, database.detail) == ("down", "pas de réponse en 0,2 s")


async def test_no_secret_in_the_checks_even_when_an_error_message_carries_one(tmp_path: Path) -> None:
    async def leaky_pg(dsn: str) -> dict[str, str]:
        raise OSError(f"cannot connect with {dsn}")

    dumped = json.dumps([c.model_dump() for c in await run(tmp_path, pg_probe=leaky_pg, storage_active="s3")])

    assert not [s for s in SECRETS if s in dumped]


# ── Endpoints (fake checks) ─────────────────────────────────────────────────────────────────────────


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    router = LLMRouter({**ENV, "LLM_REPLAY_DIR": str(tmp_path)})
    app.dependency_overrides[get_llm_router] = lambda: router
    yield TestClient(app)
    app.dependency_overrides.clear()


def serve(*checks: Check) -> None:
    app.dependency_overrides[run_checks] = lambda: list(checks)


def test_ready_answers_200_with_the_contract(client: TestClient) -> None:
    serve(check("database", "ok", True), check("llm_mistral", "disabled"))

    response = client.get("/health")

    body = response.json()
    assert response.status_code == 200
    assert set(body) == {"status", "version", "checked_at", "llm", "checks"}
    assert (body["status"], body["version"]) == ("ok", "0.1.0")
    assert body["llm"] == {"active": "local", "model": "gemma"}
    assert body["checked_at"].endswith("Z")
    assert set(body["checks"][0]) == {"id", "label", "status", "required", "latency_ms", "detail"}


def test_degraded_still_answers_200(client: TestClient) -> None:
    serve(check("database", "ok", True), check("plane", "down"))

    response = client.get("/health")

    assert (response.status_code, response.json()["status"]) == (200, "degraded")


def test_a_required_dependency_down_answers_503_with_the_same_body(client: TestClient) -> None:
    serve(check("database", "down", True), check("plane", "ok"))

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "down"
    assert [c["id"] for c in response.json()["checks"]] == ["database", "plane"]


def test_liveness_checks_nothing(client: TestClient) -> None:
    def explode() -> list[Check]:
        raise AssertionError("liveness must not run the readiness checks")

    app.dependency_overrides[run_checks] = explode

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "copilot-api", "version": "0.1.0"}
