"""Embeddings (T1.2, ADR-055): the fake embedder used by every offline test, and the two real runtimes'
contract: the self-hosted model server (`ServerEmbedder`) and the model in process (`FastEmbedEmbedder`).

No model and no network here (hard rule 7): the server is a fake HTTP server (respx), the in-process model a
stub `TextEmbedding`, and the missing-cache test runs with the Hugging Face hub forced offline.
"""

import json
import math
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import pytest
import respx

from app.core.embeddings import (
    DOCUMENT_PROMPT,
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    QUERY_PROMPT,
    Embedder,
    EmbeddingMismatch,
    EmbeddingModelMissing,
    EmbeddingUnavailable,
    FakeEmbedder,
    FastEmbedEmbedder,
    ServerEmbedder,
    build_embedder,
    server_config,
)
from app.core.llm import ProviderConfig
from app.core.settings import Settings


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # both are unit vectors


def test_fake_is_deterministic_across_instances() -> None:
    texts = ["L'export Gantt plante", "Nous voulons le SSO"]
    assert FakeEmbedder().embed(texts) == FakeEmbedder().embed(texts)


def test_fake_returns_unit_vectors_of_the_schema_dimension_in_order() -> None:
    texts = ["un", "deux mots", "trois mots ici"]
    vectors = FakeEmbedder().embed(texts)
    assert len(vectors) == 3
    assert vectors[1] == FakeEmbedder().embed(["deux mots"])[0]
    for v in vectors:
        assert len(v) == EMBEDDING_DIM
        assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0)


def test_fake_puts_texts_sharing_words_closer() -> None:
    gantt_a, gantt_b, sso = FakeEmbedder().embed(
        ["export du diagramme Gantt en PDF", "le Gantt en PDF est vide", "connexion SSO avec SAML"]
    )
    assert cosine(gantt_a, gantt_b) > cosine(gantt_a, sso)


def test_fake_handles_text_without_words() -> None:
    (v,) = FakeEmbedder().embed(["  ... !!"])
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0)


def test_fake_query_shares_the_document_space() -> None:
    fake: Embedder = FakeEmbedder()  # satisfies the protocol the graphs depend on
    assert fake.embed_query("export Gantt") == fake.embed(["export Gantt"])[0]


class StubTextEmbedding:
    """Stands in for fastembed's `TextEmbedding`: records what it is asked, returns fixed vectors."""

    instances: list["StubTextEmbedding"] = []  # noqa: RUF012

    def __init__(self, model_name: str, **kwargs: Any) -> None:
        self.model_name = model_name
        self.kwargs = kwargs
        self.embedding_size = EMBEDDING_DIM
        self.seen: list[str] = []
        StubTextEmbedding.instances.append(self)

    def embed(self, documents: Iterable[str], batch_size: int = 256) -> Iterator[np.ndarray]:
        for d in documents:
            self.seen.append(d)
            yield np.full(EMBEDDING_DIM, 0.5, dtype=np.float32)


@pytest.fixture
def stub_fastembed(monkeypatch: pytest.MonkeyPatch) -> type[StubTextEmbedding]:
    import fastembed

    StubTextEmbedding.instances = []
    monkeypatch.setattr(fastembed, "TextEmbedding", StubTextEmbedding)
    return StubTextEmbedding


def test_real_embedder_loads_from_cache_only_by_default(
    stub_fastembed: type[StubTextEmbedding], tmp_path: Path
) -> None:
    FastEmbedEmbedder(tmp_path)
    FastEmbedEmbedder(tmp_path, allow_download=True)
    runtime, pull = stub_fastembed.instances
    assert runtime.model_name == EMBEDDING_MODEL
    assert runtime.kwargs == {"cache_dir": str(tmp_path), "local_files_only": True}
    assert pull.kwargs["local_files_only"] is False


def test_real_embedder_adds_the_model_prompts(
    stub_fastembed: type[StubTextEmbedding], tmp_path: Path
) -> None:
    embedder = FastEmbedEmbedder(tmp_path)
    vectors = embedder.embed(["l'export plante", "SSO"])
    query = embedder.embed_query("export Gantt")
    assert stub_fastembed.instances[0].seen == [
        f"{DOCUMENT_PROMPT}l'export plante",
        f"{DOCUMENT_PROMPT}SSO",
        f"{QUERY_PROMPT}export Gantt",
    ]
    assert len(vectors) == 2
    assert isinstance(query, list) and isinstance(query[0], float) and len(query) == EMBEDDING_DIM


def test_missing_model_files_fail_fast_with_the_fix(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")  # belt and braces: nothing may reach the network here
    with pytest.raises(EmbeddingModelMissing, match="make embeddings-pull"):
        FastEmbedEmbedder(tmp_path)


# ── The self-hosted model server (ADR-055) ──────────────────────────────────────────────────────────

SERVER = "http://models.test:1234/v1"
SERVER_MODEL = "text-embedding-embeddinggemma-300m"


def config(base_url: str = SERVER) -> ProviderConfig:
    return ProviderConfig(
        name="local", base_url=base_url, api_key="key-test", model=SERVER_MODEL, cloud=False, concurrency=1
    )


def raw(text: str, scale: float = 3.0) -> list[float]:
    """A server's vector for `text`: not unit length (`scale`), as a server may answer."""
    return [scale * x for x in FakeEmbedder().embed([text])[0]]


class FakeServer:
    """`POST /embeddings` as an OpenAI-compatible server answers it; records each request's body."""

    def __init__(self, *, dimension: int = EMBEDDING_DIM, shuffle: bool = False) -> None:
        self.bodies: list[dict[str, Any]] = []
        self.dimension, self.shuffle = dimension, shuffle

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.bodies.append(body)
        data = [
            {"object": "embedding", "index": i, "embedding": raw(text)[: self.dimension]}
            for i, text in enumerate(body["input"])
        ]
        answer = {"data": data[::-1] if self.shuffle else data, "model": body["model"]}
        return httpx.Response(200, json=answer)


@respx.mock
def test_the_server_gets_the_model_s_prompts_and_many_texts_per_call() -> None:
    server = FakeServer()
    route = respx.post(f"{SERVER}/embeddings").mock(side_effect=server)
    embedder = ServerEmbedder(config(), batch_size=2)

    vectors = embedder.embed(["un", "deux", "trois"])
    query = embedder.embed_query("export Gantt")

    assert [b["input"] for b in server.bodies] == [
        [f"{DOCUMENT_PROMPT}un", f"{DOCUMENT_PROMPT}deux"],
        [f"{DOCUMENT_PROMPT}trois"],
        [f"{QUERY_PROMPT}export Gantt"],
    ]
    assert {b["model"] for b in server.bodies} == {SERVER_MODEL}
    assert route.calls[0].request.headers["Authorization"] == "Bearer key-test"
    assert len(vectors) == 3 and len(query) == EMBEDDING_DIM
    assert embedder.model == SERVER_MODEL  # what each stored vector records


@respx.mock
def test_server_vectors_come_back_in_order_and_at_unit_length() -> None:
    respx.post(f"{SERVER}/embeddings").mock(side_effect=FakeServer(shuffle=True))
    vectors = ServerEmbedder(config()).embed(["export du Gantt", "connexion SSO"])

    expected = FakeEmbedder().embed([f"{DOCUMENT_PROMPT}export du Gantt", f"{DOCUMENT_PROMPT}connexion SSO"])
    assert vectors[0] == pytest.approx(expected[0]) and vectors[1] == pytest.approx(expected[1])
    assert all(math.isclose(math.sqrt(sum(x * x for x in v)), 1.0) for v in vectors)


@respx.mock
def test_nothing_to_embed_reaches_no_server() -> None:
    route = respx.post(f"{SERVER}/embeddings").mock(side_effect=FakeServer())
    assert ServerEmbedder(config()).embed([]) == []
    assert not route.called


@respx.mock
def test_another_dimension_is_refused_never_stored() -> None:
    respx.post(f"{SERVER}/embeddings").mock(side_effect=FakeServer(dimension=512))
    with pytest.raises(EmbeddingMismatch, match=f"512 dimensions, the database holds {EMBEDDING_DIM}"):
        ServerEmbedder(config()).embed(["un"])


@respx.mock
def test_a_missing_vector_or_a_zero_one_is_refused() -> None:
    route = respx.post(f"{SERVER}/embeddings")
    route.respond(json={"data": [{"index": 0, "embedding": raw("un")}]})
    with pytest.raises(EmbeddingMismatch, match="2 texts sent, 1 vectors back"):
        ServerEmbedder(config()).embed(["un", "deux"])
    route.respond(json={"data": [{"index": 0, "embedding": [0.0] * EMBEDDING_DIM}]})
    with pytest.raises(EmbeddingMismatch, match=r"norm 0\.0"):
        ServerEmbedder(config()).embed(["un"])
    route.respond(json={"error": "not an embeddings answer"})
    with pytest.raises(EmbeddingMismatch, match="not an embeddings answer"):
        ServerEmbedder(config()).embed(["un"])


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (httpx.ConnectError("refused"), "unreachable \\(ConnectError\\)"),
        (httpx.ReadTimeout("slow"), "did not answer in time \\(ReadTimeout\\)"),
        (httpx.Response(404, json={"error": "model not loaded"}), "HTTP 404: .*model not loaded"),
        (httpx.Response(500, text="boom"), "HTTP 500: boom"),
    ],
)
@respx.mock
def test_a_server_that_cannot_answer_is_unavailable_and_its_address_is_not_said(
    failure: Exception | httpx.Response, message: str
) -> None:
    respx.post(f"{SERVER}/embeddings").mock(side_effect=[failure])
    with pytest.raises(EmbeddingUnavailable, match=message) as error:
        ServerEmbedder(config()).embed_query("export Gantt")
    assert "models.test" not in str(error.value)  # rule 14: a run's stats or a log line may show it


def test_an_unconfigured_server_is_unavailable_without_a_call() -> None:
    with pytest.raises(EmbeddingUnavailable, match="not configured"):
        ServerEmbedder(config("http://<model-server-host>:1234/v1")).embed(["un"])


def test_the_server_is_the_local_provider_s_and_the_model_a_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LMSTUDIO_URL", SERVER)
    monkeypatch.setenv("LMSTUDIO_API_KEY", "key-test")
    monkeypatch.setenv("LMSTUDIO_MODEL", "google/gemma-chat")  # the chat model: not the embedder's
    settings = Settings()
    assert settings.embeddings_backend == "server" and settings.embeddings_model == SERVER_MODEL
    server = server_config(settings)
    assert (server.base_url, server.api_key, server.model) == (SERVER, "key-test", SERVER_MODEL)
    embedder = build_embedder(settings)
    assert isinstance(embedder, ServerEmbedder) and embedder.model == SERVER_MODEL


def test_the_in_process_fallback_is_a_deliberate_setting(
    stub_fastembed: type[StubTextEmbedding], tmp_path: Path
) -> None:
    settings = Settings(embeddings_backend="local", embeddings_cache_dir=tmp_path)
    embedder = build_embedder(settings)
    assert isinstance(embedder, FastEmbedEmbedder) and embedder.model == EMBEDDING_MODEL
    assert isinstance(build_embedder(Settings(), "local"), FastEmbedEmbedder)
