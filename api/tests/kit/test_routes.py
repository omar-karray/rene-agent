"""The console's provider and model routes (ADR-121), on the memory store and a router that reads it: offline.

The rules they keep: a key never appears in a response, a log line, an activity line or an error text; a
console-added provider is third-party (masked) unless an admin says self-hosted; an environment provider is
read-only; « Add from provider » reads the served ids (a recorded `/models`); « Verify » runs the probe on the
provider's own client and stores it; the model file round-trips; a reviewer sees « set », nothing more.
"""

import logging
from collections.abc import Iterator
from dataclasses import replace
from typing import Any, cast

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage

from app.console.catalog import plug_console
from app.core.llm import LLMRouter
from app.core.llm.quirks import REGISTRY
from app.kit.console.plug import ConsolePlug, get_plug, plug
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.probe import HARBOUR, HIGH_TIDE
from app.kit.llm.secrets import SecretBox, SecretsUnavailable, new_master_key
from app.main import app
from tests.console.support.read_only import REVIEWER
from tests.kit.support.memory import MemoryCatalogStore, RecordingMasker
from tests.support.fakes import ScriptedToolModel

ENV = {
    "LOCAL_LLM_URL": "http://box.test:1234/v1",
    "LOCAL_LLM_MODEL": "gemma-local",
    "MISTRAL_API_KEY": "mk-not-a-real-key",
}
KEY = "gk-SECRET-a1b2c3d4e5f6g7h8"
BASE = "https://models.example.test/v1"
NEW = {"id": "gx", "label": "Gateway X", "base_url": BASE, "key": KEY}


class Kit:
    def __init__(self, *, box: SecretBox | None, script: list[Any] | None = None) -> None:
        self.store = MemoryCatalogStore(env=ENV)
        self.box = box
        self.model = ScriptedToolModel(script=script or [])
        self.router = LLMRouter(
            ENV,
            source=CatalogProviders(self.store, ENV, lambda: box),
            masker=RecordingMasker(),
            models={"gx": cast(BaseChatModel, self.model)},
        )


@pytest.fixture
def kit() -> Iterator[Kit]:
    yield from _plugged(Kit(box=SecretBox(new_master_key())))


def _plugged(kit: Kit) -> Iterator[Kit]:
    from app.activity.roles import is_admin

    plug(
        ConsolePlug(
            store=kit.store, router=lambda: kit.router, secrets=lambda: kit.box, admin=is_admin, env=ENV
        )
    )
    try:
        yield kit
    finally:
        plug_console()  # back to René's own plug


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_a_console_provider_is_added_third_party_and_its_key_never_comes_back(
    kit: Kit, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    added = client.post("/console/llm/providers", json=NEW)
    listed = client.get("/console/llm/providers")
    bad = client.post("/console/llm/providers", json={**NEW, "id": "Not An Id"})
    invalid = client.post("/console/llm/providers", json={**NEW, "concurrency": "many"})

    assert added.status_code == 201
    body = added.json()
    assert (body["privacy"], body["masked"], body["source"]) == ("third_party", True, "console")
    assert body["key"] == {
        "set": True,
        "via": "console",
        "env_name": None,
        "set_by": "admin-1",
        "set_at": body["key"]["set_at"],
    }
    assert [p["id"] for p in listed.json()] == ["local", "mistral", "gx"]
    assert bad.status_code == 409 and invalid.status_code == 422
    texts = [added.text, listed.text, bad.text, invalid.text, caplog.text, repr(kit.store.events)]
    assert not [t for t in texts if KEY in t or "a1b2c3d4" in t]
    assert kit.store.events == [
        ("provider.added", {"provider": "gx"}),
        ("provider.key_set", {"provider": "gx"}),
    ]
    assert (
        kit.router.configs["gx"].api_key == KEY and kit.router.configs["gx"].cloud
    )  # sealed, opened, masked


def test_self_hosted_needs_the_admins_confirmation(kit: Kit, client: TestClient) -> None:
    plain = {k: v for k, v in NEW.items() if k != "key"}
    refused = client.post("/console/llm/providers", json={**plain, "privacy": "self_hosted"})
    confirmed = client.post(
        "/console/llm/providers", json={**plain, "privacy": "self_hosted", "self_hosted_confirmed": True}
    )

    assert refused.status_code == 409 and "not masked" in refused.json()["detail"]
    assert confirmed.status_code == 201 and confirmed.json()["masked"] is False


def test_an_environment_provider_is_edited_in_env_only(kit: Kit, client: TestClient) -> None:
    client.get("/console/llm/providers")  # the first read imports the environment's providers

    renamed = client.patch("/console/llm/providers/mistral", json={"label": "Autre"})
    keyed = client.put("/console/llm/providers/local/key", json={"key": KEY})

    assert renamed.status_code == 409 and ".env" in renamed.json()["detail"]
    assert keyed.status_code == 409 and KEY not in keyed.text
    assert client.patch("/console/llm/providers/nowhere", json={"label": "x"}).status_code == 404


def test_without_a_master_key_no_key_can_be_set(client: TestClient) -> None:
    for kit in _plugged(Kit(box=None)):
        refused = client.post("/console/llm/providers", json=NEW)
        assert refused.status_code == 409 and "SECRETS_KEY" in refused.json()["detail"]
        assert KEY not in refused.text and not kit.store.providers.get("gx")


def test_a_malformed_master_key_refuses_with_a_409_not_a_crash(kit: Kit, client: TestClient) -> None:
    def broken() -> SecretBox:
        raise SecretsUnavailable("SECRETS_KEY_VERSION is not a number")

    plug(replace(get_plug(), secrets=broken))
    refused = client.put("/console/llm/providers/gx/key", json={"key": KEY})

    assert refused.status_code == 409 and "master key cannot be used" in refused.json()["detail"]
    assert KEY not in refused.text


def test_a_reviewer_sees_set_and_nothing_more(kit: Kit, client: TestClient) -> None:
    client.post("/console/llm/providers", json=NEW)

    (gx,) = [p for p in client.get("/console/llm/providers", headers=REVIEWER).json() if p["id"] == "gx"]
    refused = client.put("/console/llm/providers/gx/key", json={"key": "another"}, headers=REVIEWER)

    assert gx["key"] == {"set": True, "via": "console", "env_name": None, "set_by": None, "set_at": None}
    assert refused.status_code == 403


def test_add_from_provider_reads_the_served_ids_and_adds_the_checked_ones(
    kit: Kit, client: TestClient
) -> None:
    client.post("/console/llm/providers", json=NEW)
    with respx.mock:
        route = respx.get(f"{BASE}/models").mock(
            return_value=httpx.Response(200, json={"data": [{"id": "models/gemma-x"}, {"id": "llama-y"}]})
        )
        seen = client.get("/console/llm/providers/gx/connection").json()
    added = client.post(
        "/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x", "gemma-x"]}
    )
    again = client.get("/console/llm/models").json()

    assert (
        route.calls.last.request.headers["Authorization"] == f"Bearer {KEY}"
    )  # the key goes to its server only
    assert KEY not in str(seen)
    assert seen["status"] == "ok" and seen["served"] == [
        {"id": "gemma-x", "in_catalog": False},
        {"id": "llama-y", "in_catalog": False},
    ]
    assert added.json() == {"added": ["gx/gemma-x"], "already": []}
    assert [m["id"] for m in again if m["provider_id"] == "gx"] == ["gx/gemma-x"]
    assert kit.router.configs["gx"].model == "gemma-x"


def test_gemma_4_added_to_a_self_hosted_provider_comes_with_its_tool_call_quirk(
    kit: Kit, client: TestClient
) -> None:
    """`known_quirks` (ADR-121): Gemma 4 on a server we run gets `recover_tool_calls`; a third-party one,
    and another family, get none. The console edits them afterwards."""
    client.get("/console/llm/providers")  # the environment's providers imported
    gemma = "google/gemma-4-31b-qat"
    client.post("/console/llm/models", json={"provider_id": "local", "served_ids": [gemma, "qwen/qwen3-8b"]})
    client.post("/console/llm/providers", json=NEW)  # third-party
    client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": [gemma]})

    quirks = {m["id"]: m["quirks"] for m in client.get("/console/llm/models").json()}
    assert (quirks[f"local/{gemma}"], quirks["local/qwen/qwen3-8b"], quirks[f"gx/{gemma}"]) == (
        ["recover_tool_calls"],
        [],
        [],
    )
    edited = client.patch(f"/console/llm/models/local/{gemma}", json={"quirks": []})
    assert edited.status_code == 200 and edited.json()["quirks"] == []


def test_the_quirks_are_served_from_the_registry_to_every_reader(client: TestClient) -> None:
    """`GET /console/llm/quirks`: the model editor's boxes and help lines, in the registry's order; a read."""
    served = client.get("/console/llm/quirks")
    as_reviewer = client.get("/console/llm/quirks", headers=REVIEWER)

    assert served.status_code == 200 and as_reviewer.json() == served.json()
    assert served.json() == [{"name": q.name, "stage": q.stage, "help": q.help} for q in REGISTRY]
    assert [(q["name"], q["stage"]) for q in served.json()] == [
        ("strip_thought", "stream"),
        ("recover_tool_calls", "answer"),
    ]


def test_verify_runs_the_probe_and_stores_it_with_its_date(client: TestClient) -> None:
    call = AIMessage("", tool_calls=[{"name": "tide_time", "args": {"harbour": HARBOUR}, "id": "c1"}])
    answer = AIMessage(f"Pleine mer à {HIGH_TIDE}.")
    json_ = AIMessage(f'{{"harbour": "{HARBOUR}", "high_tide": "{HIGH_TIDE}"}}')
    for kit in _plugged(Kit(box=SecretBox(new_master_key()), script=[call, answer, json_])):
        client.post("/console/llm/providers", json=NEW)
        client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x"]})

        verified = client.post("/console/llm/models/gx/gemma-x/verify")
        detail = client.get("/console/llm/models/gx/gemma-x").json()

        assert verified.status_code == 200
        assert detail["status"] == "passed" and detail["passed"] == ["json_schema", "tool_call", "tool_loop"]
        assert [s["name"] for s in detail["steps"]] == ["tool_call", "tool_loop", "json_schema"]
        assert kit.store.events[-1] == (
            "model.verified",
            {"provider": "gx", "model": "gx/gemma-x", "passed": True},
        )
        assert client.post("/console/llm/models/gx/unknown/verify").status_code == 404


def test_the_model_file_round_trips_and_never_holds_a_key(kit: Kit, client: TestClient) -> None:
    client.post("/console/llm/providers", json={**NEW, "key": None, "key_env": "GX_API_KEY"})
    client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x"]})
    client.patch(
        "/console/llm/models/gx/gemma-x",
        json={"price_in": "0.1", "price_out": "0.4", "quirks": ["strip_thought"], "context": 128000},
    )
    exported = client.get("/console/llm/model-file")

    for other in _plugged(Kit(box=None)):
        client.get("/console/llm/providers")  # a fresh project: its environment imported first
        imported = client.post("/console/llm/model-file", content=exported.text)
        again = client.get("/console/llm/model-file")

        assert imported.status_code == 200
        assert imported.json()["providers_added"] == ["gx"] and imported.json()["providers_skipped"] == []
        assert again.text == exported.text
        assert other.store.models["gx/gemma-x"].quirks == ("strip_thought",)
    assert "key_env: GX_API_KEY" in exported.text and KEY not in exported.text
    assert exported.text.startswith("# Model file") and "René" not in exported.text  # the host names it
    refused = client.post("/console/llm/model-file", content="providers:\n- id: gy\n  key: sk-x\n")
    assert refused.status_code == 422 and "sk-x" not in refused.text


# ── edit and delete (the providers seal pass) ───────────────────────────────────────────────────────


def _used_by(graphs: dict[str, tuple[str, ...]]) -> None:
    """The host's « used by »: each catalog model id → the graphs assigned to it."""

    async def usage() -> dict[str, tuple[str, ...]]:
        return graphs

    plug(replace(get_plug(), usage=usage))


def test_a_console_provider_is_edited_and_self_hosted_still_needs_the_confirmation(
    kit: Kit, client: TestClient
) -> None:
    client.post("/console/llm/providers", json=NEW)

    edited = client.patch(
        "/console/llm/providers/gx",
        json={"label": "Gateway Y", "base_url": "https://other.example.test/v1", "concurrency": 3},
    )
    unconfirmed = client.patch("/console/llm/providers/gx", json={"privacy": "self_hosted"})
    with_credentials = client.patch(
        "/console/llm/providers/gx", json={"base_url": "https://u:p@other.example.test/v1"}
    )
    confirmed = client.patch(
        "/console/llm/providers/gx", json={"privacy": "self_hosted", "self_hosted_confirmed": True}
    )

    assert edited.status_code == 200
    body = edited.json()
    assert (body["label"], body["base_url"], body["concurrency"]) == (
        "Gateway Y",
        "https://other.example.test/v1",
        3,
    )
    assert unconfirmed.status_code == 409 and "not masked" in unconfirmed.json()["detail"]
    assert with_credentials.status_code == 409
    assert confirmed.status_code == 200 and confirmed.json()["masked"] is False
    assert KEY not in edited.text + confirmed.text
    assert kit.router.configs["gx"].concurrency == 3 and not kit.router.configs["gx"].cloud


def test_a_console_provider_is_deleted_with_its_models_and_its_key(
    kit: Kit, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    client.post("/console/llm/providers", json=NEW)
    client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x", "llama-y"]})

    deleted = client.delete("/console/llm/providers/gx")
    listed = client.get("/console/llm/providers").json()

    assert deleted.status_code == 200
    assert deleted.json() == {"provider": "gx", "models": ["gx/gemma-x", "gx/llama-y"]}
    assert [p["id"] for p in listed] == ["local", "mistral"]
    assert "gx" not in kit.store.secrets and not [m for m in kit.store.models if m.startswith("gx/")]
    assert "gx" not in kit.router.configs
    assert kit.store.events[-1] == ("provider.deleted", {"provider": "gx", "models": 2})
    assert KEY not in deleted.text + caplog.text + repr(kit.store.events)
    assert client.delete("/console/llm/providers/gx").status_code == 404


def test_a_provider_whose_model_a_graph_runs_on_is_not_deleted_and_says_which_graph(
    kit: Kit, client: TestClient
) -> None:
    client.post("/console/llm/providers", json=NEW)
    client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x"]})
    _used_by({"gx/gemma-x": ("stories", "assistant"), "mistral/mistral-medium-2604": ("analyze",)})

    refused = client.delete("/console/llm/providers/gx")

    assert refused.status_code == 409
    assert "assistant, stories" in refused.json()["detail"] and "analyze" not in refused.json()["detail"]
    assert "gx" in kit.store.providers and "gx/gemma-x" in kit.store.models and "gx" in kit.store.secrets
    assert "provider.deleted" not in [kind for kind, _ in kit.store.events]


def test_an_environment_provider_is_never_deleted_and_a_reviewer_deletes_nothing(
    kit: Kit, client: TestClient
) -> None:
    client.post("/console/llm/providers", json=NEW)

    env = client.delete("/console/llm/providers/mistral")
    reviewer = client.delete("/console/llm/providers/gx", headers=REVIEWER)

    assert env.status_code == 409 and ".env" in env.json()["detail"]
    assert reviewer.status_code == 403 and "gx" in kit.store.providers


def test_a_model_is_deleted_unless_a_graph_runs_on_it_or_env_lists_it(kit: Kit, client: TestClient) -> None:
    client.post("/console/llm/providers", json=NEW)
    client.post("/console/llm/models", json={"provider_id": "gx", "served_ids": ["gemma-x", "llama-y"]})
    client.post("/console/llm/models", json={"provider_id": "local", "served_ids": ["lab-extra"]})
    _used_by({"gx/llama-y": ("assistant",)})
    before = len(kit.store.events)

    deleted = client.delete("/console/llm/models/gx/gemma-x")
    used = client.delete("/console/llm/models/gx/llama-y")
    listed = client.delete("/console/llm/models/local/gemma-local")  # `LOCAL_LLM_MODEL` names it
    extra = client.delete("/console/llm/models/local/lab-extra")  # added in the console: it goes

    assert deleted.json() == {"model": "gx/gemma-x"} and "gx/gemma-x" not in kit.store.models
    assert used.status_code == 409 and "assistant" in used.json()["detail"]
    assert listed.status_code == 409 and "LOCAL_LLM_MODEL" in listed.json()["detail"]
    assert extra.status_code == 200 and "local/lab-extra" not in kit.store.models
    assert sorted(m for m in kit.store.models if not m.startswith("mistral/")) == [
        "gx/llama-y",
        "local/gemma-local",
    ]
    assert kit.router.configs["gx"].models == ("llama-y",)
    assert client.delete("/console/llm/models/gx/nowhere").status_code == 404
    # one line per model gone, by id and provider; none for a refused one
    assert kit.store.events[before:] == [
        ("model.deleted", {"provider": "gx", "model": "gx/gemma-x"}),
        ("model.deleted", {"provider": "local", "model": "local/lab-extra"}),
    ]
