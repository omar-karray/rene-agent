"""The guarded assignment (ADR-121): with the catalog read, a graph is only given a model whose verification
passed that graph's needs. René's chat needs tools; his other graphs need JSON. The page greys the rest, with
the reason; a write that cannot read the catalog is refused (fail closed)."""

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.console.catalog import RENE_NEEDS
from app.console.models import get_assignment_store, get_catalog_loader, get_evals_dir
from app.core.llm import LLMRouter
from app.kit.llm.catalog import Catalog, ModelEntry, StepResult, Verification
from app.kit.llm.needs import declare
from app.main import app
from app.platform.llm import get_llm_router
from tests.platform.support.models import MemoryAssignments, NoMasking

ENV = {"LOCAL_LLM_URL": "http://box.test:1234/v1", "LOCAL_LLM_MODEL": "gemma-local", "MISTRAL_API_KEY": "k"}
AT = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def verified(*passed: str) -> Verification:
    names = ("tool_call", "tool_loop", "json_schema")
    return Verification(AT, tuple(StepResult(n, n in passed, "", "", 0.1) for n in names))  # type: ignore[arg-type]


CATALOG = Catalog(
    models=(
        ModelEntry("local", "gemma-local", verification=verified("json_schema")),  # failed tools
        ModelEntry(
            "mistral", "mistral-medium-2604", verification=verified("tool_call", "tool_loop", "json_schema")
        ),
    )
)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[tuple[TestClient, MemoryAssignments]]:
    store = MemoryAssignments({})
    declare(RENE_NEEDS)

    async def catalog() -> Catalog | None:
        return CATALOG

    app.dependency_overrides[get_llm_router] = lambda: LLMRouter(ENV, assignments=store, masker=NoMasking())
    app.dependency_overrides[get_assignment_store] = lambda: store
    app.dependency_overrides[get_evals_dir] = lambda: tmp_path
    app.dependency_overrides[get_catalog_loader] = lambda: catalog
    try:
        yield TestClient(app), store
    finally:
        app.dependency_overrides.clear()


def test_a_model_that_failed_tools_cannot_take_the_chat_but_takes_a_json_graph(
    client: tuple[TestClient, MemoryAssignments],
) -> None:
    http, store = client
    chat = http.put("/console/models/assistant", json={"provider": "local"})
    analysis = http.put("/console/models/analyze", json={"provider": "local"})
    cloud = http.put("/console/models/assistant", json={"provider": "mistral"})

    assert chat.status_code == 409
    assert chat.json()["detail"] == (
        "assistant cannot run on local/gemma-local did not pass a tool call, the two-round tool loop at its "
        "last verification (needs tools and JSON)"
    )
    assert analysis.status_code == 200 and cloud.status_code == 200
    assert {g: c.provider for g, c in store.rows.items()} == {"analyze": "local", "assistant": "mistral"}  # type: ignore[union-attr]


def test_the_page_greys_what_each_graph_cannot_take_and_says_why(
    client: tuple[TestClient, MemoryAssignments],
) -> None:
    http, _ = client
    graphs = {g["graph"]: g for g in http.get("/console/models").json()["graphs"]}

    assert graphs["assistant"]["tools"] is True and graphs["analyze"]["tools"] is False
    assert (
        graphs["assistant"]["window"] is True and graphs["analyze"]["window"] is False
    )  # warned, not greyed
    assert set(graphs["assistant"]["blocked"]) == {"local/gemma-local"}
    assert graphs["analyze"]["blocked"] == {}
    assert graphs["seedgen"]["blocked"] == {}  # Mistral only: its one listed model passed


def test_a_model_never_verified_is_greyed_until_verified(
    client: tuple[TestClient, MemoryAssignments],
) -> None:
    http, _ = client
    app.dependency_overrides[get_llm_router] = lambda: LLMRouter(
        {**ENV, "MISTRAL_MODELS": "mistral-medium-2604, mistral-small-2603"}, masker=NoMasking()
    )

    graphs = {g["graph"]: g for g in http.get("/console/models").json()["graphs"]}
    refused = http.put("/console/models/stories", json={"provider": "mistral", "model": "mistral-small-2603"})

    assert graphs["stories"]["blocked"] == {
        "mistral/mistral-small-2603": "mistral/mistral-small-2603 is not in the catalog: add it in Models"
    }
    assert refused.status_code == 409 and "not in the catalog" in refused.json()["detail"]


def test_a_write_that_cannot_read_the_catalog_is_refused(
    client: tuple[TestClient, MemoryAssignments],
) -> None:
    http, store = client

    async def down() -> Catalog | None:
        raise ConnectionError("database down")

    app.dependency_overrides[get_catalog_loader] = lambda: down
    refused = http.put("/console/models/analyze", json={"provider": "local"})
    listed = http.get("/console/models")

    assert refused.status_code == 503 and store.rows == {}
    assert listed.status_code == 200 and all(g["blocked"] == {} for g in listed.json()["graphs"])
