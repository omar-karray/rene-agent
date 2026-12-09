"""The LLM providers' configuration (TC.21, ADR-078), offline: neutral `.env` names, the embeddings' own
server, and the console's read-only provider panel with its connection test (mocked HTTP, no model, no
network).

The `local` provider's keys name the role (`LOCAL_LLM_*`), the LM Studio names they replace are still read
when the new one is unset or empty, and neither absent leaves the provider unconfigured with a message naming
the new keys. The embeddings use the `local` server unless `EMBEDDINGS_URL` / `EMBEDDINGS_API_KEY` say
otherwise. The panel says which keys are set, never a value nor a piece of one, and shows URLs without their
credentials.
"""

import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.console.providers import public_url
from app.core.embeddings import ServerEmbedder, own_server, server_config
from app.core.llm import LLMRouter, ProviderConfig, local_env, local_key_source
from app.core.settings import Settings, get_settings
from app.main import app
from app.platform.llm import get_llm_router

CHAT, EMBED = "google/gemma-4-26b-a4b-qat", "text-embedding-embeddinggemma-300m"
NEW = {
    "LOCAL_LLM_URL": "http://new.test:8080/v1",
    "LOCAL_LLM_MODEL": "new-model",
    "LOCAL_LLM_API_KEY": "new-key",
}
OLD = {
    "LMSTUDIO_URL": "http://old.test:1234/v1",
    "LMSTUDIO_MODEL": "old-model",
    "LMSTUDIO_API_KEY": "old-key",
}
SECRETS = ("tok-local-SECRET", "mist-SECRET-key", "embed-SECRET")


# ── the local provider's keys ───────────────────────────────────────────────────────────────────────


def test_the_new_names_win_over_the_legacy_ones() -> None:
    config = ProviderConfig.from_env("local", {**OLD, **NEW})
    assert (config.base_url, config.model, config.api_key) == (
        "http://new.test:8080/v1",
        "new-model",
        "new-key",
    )
    assert local_key_source({**OLD, **NEW}, "URL") == "LOCAL_LLM_URL"


def test_the_legacy_names_still_configure_the_local_provider() -> None:
    config = ProviderConfig.from_env("local", OLD)
    assert (config.base_url, config.model, config.api_key) == (
        "http://old.test:1234/v1",
        "old-model",
        "old-key",
    )
    assert config.configured
    assert local_key_source(OLD, "MODEL") == "LMSTUDIO_MODEL"


def test_an_empty_new_name_does_not_hide_its_legacy_twin() -> None:
    """A `.env` with `LOCAL_LLM_URL=` beside a real `LMSTUDIO_URL` (an append, a hand edit) keeps working."""
    env = {**OLD, "LOCAL_LLM_URL": "", "LOCAL_LLM_MODEL": ""}
    assert local_env(env, "URL") == OLD["LMSTUDIO_URL"]
    assert ProviderConfig.from_env("local", env).configured


def test_neither_name_leaves_the_provider_unconfigured_and_says_the_new_names() -> None:
    config = ProviderConfig.from_env("local", {})
    assert (config.base_url, config.model, config.api_key) == ("", "", "lm-studio")  # any bearer for no auth
    assert not config.configured
    assert local_key_source({}, "URL") is None
    why = LLMRouter({}).refusal("local")
    assert why == "the self-hosted model server is not configured (LOCAL_LLM_URL, LOCAL_LLM_MODEL)"


def test_the_label_names_where_it_runs_with_a_default() -> None:
    assert ProviderConfig.from_env("local", OLD).label == "Mac mini"  # today's: nothing visible changes
    assert ProviderConfig.from_env("local", {**OLD, "LOCAL_LLM_LABEL": "GPU box"}).label == "GPU box"
    assert ProviderConfig.from_env("mistral", {}).label == "Mistral"


# ── the embeddings' server ──────────────────────────────────────────────────────────────────────────


def test_the_embeddings_use_the_local_server_by_default() -> None:
    config = server_config(Settings(), OLD)
    assert (config.base_url, config.api_key, config.model) == (OLD["LMSTUDIO_URL"], "old-key", EMBED)
    assert not own_server(OLD)


def test_the_embeddings_can_have_a_server_and_a_key_of_their_own() -> None:
    env = {**NEW, "EMBEDDINGS_URL": "http://embed.test:8081/v1", "EMBEDDINGS_API_KEY": "embed-key"}
    config = server_config(Settings(), env)
    assert (config.base_url, config.api_key, config.model) == (
        "http://embed.test:8081/v1",
        "embed-key",
        EMBED,
    )
    assert own_server(env)
    # per key: a second server on the same machine usually shares the first one's key
    shared_key = server_config(Settings(), {**NEW, "EMBEDDINGS_URL": "http://embed.test:8081/v1"})
    assert shared_key.api_key == "new-key"


def test_the_embedder_posts_to_its_own_server() -> None:
    seen: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [1.0] + [0.0] * 767}]})

    config = server_config(Settings(), {**NEW, "EMBEDDINGS_URL": "http://embed.test:8081/v1"})
    ServerEmbedder(config, transport=httpx.MockTransport(answer)).embed(["un retour"])
    assert seen == ["http://embed.test:8081/v1/embeddings"]


# ── public_url ──────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("http://user:pass@models.test:1234/v1", "http://models.test:1234/v1"),
        ("https://api.mistral.ai/v1", "https://api.mistral.ai/v1"),
        ("http://models.test/v1?api_key=abc#frag", "http://models.test/v1"),
        ("http://[::1]:8080/v1", "http://[::1]:8080/v1"),
        ("http://<model-server-host>:1234/v1", "http://<model-server-host>:1234/v1"),
        ("", None),
        ("models.test", "(not a URL)"),
    ],
)
def test_a_url_is_shown_without_credentials_query_or_fragment(url: str, shown: str | None) -> None:
    assert public_url(url) == shown


# ── GET /console/providers, POST /console/providers/{id}/check ─────────────────────────────────────


def models_of(*ids: str) -> httpx.Response:
    return httpx.Response(200, json={"data": [{"id": i} for i in ids]})


Route = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def panel() -> Iterator[Callable[..., tuple[TestClient, list[str]]]]:
    """A client on a router built from `env`, its servers answering through `route`; the hosts it reached."""

    def build(
        env: dict[str, str], route: Route | None = None, **settings: Any
    ) -> tuple[TestClient, list[str]]:
        hosts: list[str] = []

        def handle(request: httpx.Request) -> httpx.Response:
            hosts.append(request.url.host)
            return (route or (lambda _: httpx.Response(404)))(request)

        llm = LLMRouter(env, transport=httpx.MockTransport(handle))
        app.dependency_overrides[get_llm_router] = lambda: llm
        app.dependency_overrides[get_settings] = lambda: Settings(**settings)
        return TestClient(app), hosts

    try:
        yield build
    finally:
        app.dependency_overrides.clear()


LIVE_ENV = {
    "LMSTUDIO_URL": "http://deployer:tok-local-SECRET@mac-mini.test:1234/v1",
    "LMSTUDIO_API_KEY": "tok-local-SECRET",
    "LMSTUDIO_MODEL": CHAT,
    "MISTRAL_API_KEY": "mist-SECRET-key",
    "MISTRAL_MODELS": "mistral-medium-2604",
    "MISTRAL_LAB_MODELS": "mistral-small-2603",  # the lab's only (TC.30)
    "EMBEDDINGS_API_KEY": "embed-SECRET",
}


def test_the_panel_says_which_keys_are_set_never_their_values(panel: Any) -> None:
    client, hosts = panel(LIVE_ENV)
    response = client.get("/console/providers")

    assert response.status_code == 200 and hosts == []  # no network call
    body = response.json()
    dumped = json.dumps(body)
    assert not any(secret in dumped for secret in SECRETS)
    assert "deployer" not in dumped  # the URL's user too
    local, mistral = body["providers"]
    assert (local["id"], local["label"], local["kind"], local["masked"]) == (
        "local",
        "Mac mini",
        "self-hosted",
        False,
    )
    assert local["base_url"] == "http://mac-mini.test:1234/v1"
    assert (local["model"], local["models"], local["configured"], local["concurrency"]) == (
        CHAT,
        [CHAT],
        True,
        1,
    )
    keys = {k["name"]: k for k in local["keys"]}
    assert keys["LOCAL_LLM_URL"] == {
        "name": "LOCAL_LLM_URL",
        "set": True,
        "secret": False,
        "via": "LMSTUDIO_URL",
    }
    assert keys["LOCAL_LLM_API_KEY"]["secret"] and keys["LOCAL_LLM_API_KEY"]["via"] == "LMSTUDIO_API_KEY"
    assert (keys["LOCAL_LLM_LABEL"]["set"], keys["LLM_LOCAL_CONCURRENCY"]["set"]) == (False, False)
    assert (mistral["kind"], mistral["masked"], mistral["base_url"]) == (
        "cloud",
        True,
        "https://api.mistral.ai/v1",
    )
    assert (mistral["models"], mistral["lab_models"]) == (["mistral-medium-2604"], ["mistral-small-2603"])
    mistral_keys = {k["name"]: k["set"] for k in mistral["keys"]}
    assert mistral_keys["MISTRAL_API_KEY"] is True and mistral_keys["MISTRAL_LAB_MODELS"] is True
    assert mistral["refusal"] is None and mistral["configured"]
    embeddings = body["embeddings"]
    assert (embeddings["backend"], embeddings["model"], embeddings["server"]) == ("server", EMBED, "local")
    assert embeddings["base_url"] == "http://mac-mini.test:1234/v1"
    assert {k["name"]: k["set"] for k in embeddings["keys"]}["EMBEDDINGS_URL"] is False
    assert body["apply"] == "docker compose up -d copilot-api"


def test_the_panel_names_an_unconfigured_provider_and_the_in_process_embeddings(panel: Any) -> None:
    client, _ = panel({"LOCAL_LLM_LABEL": "GPU box"}, embeddings_backend="local")
    body = client.get("/console/providers").json()

    local, mistral = body["providers"]
    assert (local["label"], local["configured"], local["base_url"]) == ("GPU box", False, None)
    assert "LOCAL_LLM_URL" in local["refusal"]
    assert all(k["via"] is None and not k["set"] for k in local["keys"] if k["name"] != "LOCAL_LLM_LABEL")
    assert mistral["refusal"] == "no Mistral API key is set (MISTRAL_API_KEY)"
    assert (body["embeddings"]["backend"], body["embeddings"]["server"]) == ("local", None)


def test_the_check_lists_what_the_server_serves_and_the_embedding_model(panel: Any) -> None:
    client, hosts = panel(LIVE_ENV, lambda _: models_of(EMBED, CHAT, "other"))
    body = client.post("/console/providers/local/check").json()

    assert (body["id"], body["status"], body["detail"]) == ("local", "ok", "")
    assert body["latency_ms"] is not None
    assert body["served"] == sorted([EMBED, CHAT, "other"])
    assert body["models"] == [{"model": CHAT, "default": True, "lab": False, "served": True}]
    assert body["embeddings"] == {
        "model": EMBED, "server": "local", "status": "ok", "latency_ms": body["latency_ms"], "detail": "",
        "served": True,
    }  # fmt: skip
    assert hosts == ["mac-mini.test"]  # one request: the embeddings share the chat's server
    assert not any(secret in json.dumps(body) for secret in SECRETS)


def test_the_check_says_which_allowed_model_is_missing(panel: Any) -> None:
    client, _ = panel(LIVE_ENV, lambda _: models_of("mistral-medium-2604"))
    body = client.post("/console/providers/mistral/check").json()

    assert (body["status"], body["embeddings"]) == ("ok", None)
    assert body["models"] == [  # the product's, then the lab's (TC.30)
        {"model": "mistral-medium-2604", "default": True, "lab": False, "served": True},
        {"model": "mistral-small-2603", "default": False, "lab": True, "served": False},
    ]


def test_embeddings_on_their_own_server_are_checked_there(panel: Any) -> None:
    def route(request: httpx.Request) -> httpx.Response:
        if request.url.host == "embed.test":
            return models_of("another-embedder")
        raise httpx.ConnectError("refused", request=request)

    client, hosts = panel({**LIVE_ENV, "EMBEDDINGS_URL": "http://embed.test:8081/v1"}, route)
    body = client.post("/console/providers/local/check").json()

    assert (body["status"], body["served"]) == ("unreachable", [])
    assert body["embeddings"]["server"] == "own"
    assert (body["embeddings"]["status"], body["embeddings"]["served"]) == ("model_missing", False)
    assert body["embeddings"]["detail"] == f"{EMBED} is not among the served models"
    assert sorted(hosts) == ["embed.test", "mac-mini.test"]


def test_an_unconfigured_provider_is_checked_without_a_request(panel: Any) -> None:
    client, hosts = panel({})
    body = client.post("/console/providers/mistral/check").json()

    assert (body["status"], body["served"], body["latency_ms"]) == ("misconfigured", [], None)
    assert hosts == []


def test_an_unknown_provider_is_404(panel: Any) -> None:
    client, _ = panel(LIVE_ENV)
    assert client.post("/console/providers/openrouter/check").status_code == 404
