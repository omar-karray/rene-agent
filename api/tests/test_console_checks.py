"""The console's Checks (TC.9): the same functions as `make llm-check`, `connectors-check`, `storage-check`
and `db-check`, run in the API and shown as pass/fail lines. Offline: fake models, local storage, fakes."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from app.console_checks import CheckBoard, get_board, get_checks
from app.core.checks import CheckLine, passed, render, timed
from app.core.llm import LLMRouter, llm_check
from app.core.storage import LocalBackend, Storage, storage_check
from app.graph_runs import GraphRunner, get_analysis_runner, get_prioritize_runner
from app.main import app

pytestmark = pytest.mark.anyio

LOCAL_ENV = {
    "LLM_PROVIDER": "local",
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


# ── the shared shape ────────────────────────────────────────────────────────────────────────────────


async def test_a_failing_check_becomes_a_failed_line_and_the_next_one_still_runs() -> None:
    async def broken() -> str:
        raise ConnectionError("refused")

    async def fine() -> str:
        return "3 rows"

    lines = [await timed("schema", broken), await timed("vectors", fine)]
    assert [(line.name, line.ok) for line in lines] == [("schema", False), ("vectors", True)]
    assert lines[0].detail == "ConnectionError: refused"
    assert not passed(lines)


def test_an_optional_line_never_fails_the_check(capsys: pytest.CaptureFixture[str]) -> None:
    lines = [
        CheckLine("provider local", True, "ok"),
        CheckLine("provider mistral", False, "locked", required=False),
    ]
    assert passed(lines)
    assert render(lines) == 0
    assert capsys.readouterr().out.splitlines() == [
        "ok   provider local: ok",
        "warn provider mistral: locked",
    ]


# ── the model check, on a fake model ────────────────────────────────────────────────────────────────


def ping_model() -> BaseChatModel:
    from app.core.llm import _Ping

    def call(_: Any) -> dict[str, Any]:
        value = {"kind": "bug", "summary": "L'export CSV est vide."}
        return {"parsed": _Ping.model_validate(value), "raw": AIMessage("{}")}

    return cast(BaseChatModel, _Structured(call))


class _Structured:
    """The smallest stand-in for a chat model's `with_structured_output`."""

    def __init__(self, call: Any) -> None:
        self._call = call

    def with_structured_output(self, *args: Any, **kwargs: Any) -> Any:
        return RunnableLambda(self._call)


async def test_the_model_check_reports_each_provider_then_one_structured_call() -> None:
    router = LLMRouter(LOCAL_ENV, models={"local": ping_model()})

    def provider(name: str, status: str, latency: int | None, locked: bool) -> dict[str, Any]:
        return {
            "provider": name,
            "status": status,
            "model": "gemma",
            "latency_ms": latency,
            "detail": "",
            "locked": locked,
        }

    async def healthy() -> dict[str, Any]:
        return {
            "active": "local",
            "providers": [
                provider("local", "ok", 12, False),
                provider("mistral", "misconfigured", None, True),
            ],
            "replay": {"recordings": 0, "recording": False},
        }

    router.health = healthy  # type: ignore[method-assign]  # no network
    lines = await llm_check(router)
    assert [(line.name, line.ok, line.required) for line in lines] == [
        ("provider local", True, True),
        ("provider mistral", False, False),
        ("structured call on local", True, True),
    ]
    assert "locked" in lines[1].detail and "12 ms" in lines[0].detail
    assert lines[2].detail.startswith("local (gemma) answered bug")


# ── the storage check, on a local directory ─────────────────────────────────────────────────────────


async def test_the_storage_check_round_trips_on_the_active_backend_and_leaves_nothing(tmp_path: Path) -> None:
    storage = Storage({"local": LocalBackend(tmp_path)}, active="local")
    lines = await storage_check(storage)
    assert [(line.name, line.ok) for line in lines] == [
        ("backend local", True),
        ("round trip on local", True),
    ]
    assert await storage.list_objects("probe/") == []


# ── routes ──────────────────────────────────────────────────────────────────────────────────────────


class Busy(GraphRunner):
    busy = True  # type: ignore[assignment]


@pytest.fixture
def ran() -> list[str]:
    return []


@pytest.fixture
def client(ran: list[str]) -> Iterator[TestClient]:
    def check(name: str, lines: list[CheckLine]) -> Any:
        async def run() -> list[CheckLine]:
            ran.append(name)
            await asyncio.sleep(0)
            return lines

        return run

    checks = {
        "model": check("model", [CheckLine("structured call on local", True, "ok", 2.1)]),
        "connectors": check(
            "connectors",
            [
                CheckLine("plane", True, "1 project(s): CAD"),
                CheckLine("mailpit", False, "ConnectError: refused"),
            ],
        ),
        "storage": check("storage", [CheckLine("round trip on s3", True, "ok")]),
        "database": check("database", [CheckLine("schema", True, "at head")]),
        "knowledge": check("knowledge", [CheckLine("freshness", False, "3 stale")]),
        "privacy": check("privacy", [CheckLine("people's names", True, "0 found")]),
    }
    board = CheckBoard()
    app.dependency_overrides[get_checks] = lambda: checks
    app.dependency_overrides[get_board] = lambda: board
    app.dependency_overrides[get_analysis_runner] = lambda: GraphRunner("analyze")
    app.dependency_overrides[get_prioritize_runner] = lambda: GraphRunner("prioritize")
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_a_check_answers_with_its_lines_and_is_remembered(client: TestClient) -> None:
    assert client.get("/console/checks").json() == {
        "model": None,
        "connectors": None,
        "storage": None,
        "database": None,
        "knowledge": None,
        "privacy": None,
    }
    report = client.post("/console/checks/connectors").json()
    assert report["check"] == "connectors" and report["target"] == "connectors-check"
    assert report["ok"] is False  # mailpit failed
    assert [(line["name"], line["ok"]) for line in report["lines"]] == [("plane", True), ("mailpit", False)]
    assert client.get("/console/checks").json()["connectors"] == report


def test_an_unknown_check_is_refused(client: TestClient) -> None:
    assert client.post("/console/checks/docker").status_code == 422


def test_the_model_check_waits_for_a_run_that_uses_the_model(client: TestClient, ran: list[str]) -> None:
    app.dependency_overrides[get_analysis_runner] = lambda: Busy("analyze")
    refused = client.post("/console/checks/model")
    assert refused.status_code == 409 and "model" in refused.json()["detail"]
    assert client.post("/console/checks/database").json()["ok"] is True  # no model: runs anyway
    assert ran == ["database"]


def test_a_check_already_running_is_refused(client: TestClient) -> None:
    board = CheckBoard(running={"storage"})
    app.dependency_overrides[get_board] = lambda: board
    assert client.post("/console/checks/storage").status_code == 409
