"""Embeddings (T1.2): the fake embedder used by every offline test, and the real one's contract.

No model and no network here (hard rule 7): the real model is replaced by a stub `TextEmbedding`, and the
missing-cache test runs with the Hugging Face hub forced offline.
"""

import math
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.core.embeddings import (
    DOCUMENT_PROMPT,
    EMBEDDING_DIM,
    EMBEDDING_MODEL,
    QUERY_PROMPT,
    Embedder,
    EmbeddingModelMissing,
    FakeEmbedder,
    FastEmbedEmbedder,
)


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
