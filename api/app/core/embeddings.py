"""In-process text embeddings (T1.2, ADR-020 amended): `fastembed` (ONNX on CPU) with one fixed model.

Why in-process: no customer text leaves the API container to compute a vector (hard rule 12), the vectors do
not depend on the chat provider (no 768/1024 clash, no re-embed when the PO switches model), and ingest keeps
working when the Mac mini is off.

Model: `google/embeddinggemma-300m`, 768 dimensions, multilingual, 2 048-token input (chosen in spike S3:
best nearest-neighbour theme purity on the French dataset). The dimension is part of the database schema
(`vector(768)`), so the model is a constant here, not a setting: changing it is a migration plus a re-embed.
Its ONNX export (`onnx-community/embeddinggemma-300m-ONNX`, not gated, Gemma licence) is ~1.2 GB.

The model is asymmetric: it expects a prompt before the text. Stored feedback is embedded as a *document*;
a search phrase typed by the PO or the chat is embedded as a *query* (prompts from the model card).

Download, once, on purpose: `make embeddings-pull` (part of `make setup`) fetches the files into the
`copilot-models` volume. At runtime the model loads from that volume only (`local_files_only`): the API
never reaches the network for a model, so the demo cannot stall on a download, and a missing cache fails at
once with `EmbeddingModelMissing` and the command that fixes it.

`embed` is synchronous and CPU-bound: async code calls it through `asyncio.to_thread`. Tests use
`FakeEmbedder` (hard rule 7: no model, no network in `make test`).
"""

from __future__ import annotations

import hashlib
import math
import os
import re
import sys
import time
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from fastembed import TextEmbedding

# The locked onnxruntime (1.32) starts a usage-telemetry client unless this is set before it loads:
# nothing about this process leaves it, in the stack or in `make test`.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

EMBEDDING_MODEL = "google/embeddinggemma-300m"
EMBEDDING_DIM = 768
DOCUMENT_PROMPT = "title: none | text: "
QUERY_PROMPT = "task: search result | query: "
# One text per model call: a batch is padded to its longest text, and on feedback of mixed length the padding
# costs more than batching saves (measured in the container on 40 dataset texts: batch 1 → 16.0 s,
# 4 → 22.5 s, 16 → 28.3 s). It also keeps memory flat whatever the text length (up to 2 048 tokens).
BATCH_SIZE = 1

Vector = list[float]


class EmbeddingError(Exception):
    """Base class of this module's errors."""


class EmbeddingModelMissing(EmbeddingError):
    """The model files are not in the cache directory: run `make embeddings-pull` (needs the network once)."""


class Embedder(Protocol):
    model: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        """One unit-length vector per text, in order: texts stored and compared (feedback, themes)."""
        ...

    def embed_query(self, text: str) -> Vector:
        """The vector of a search phrase, to compare with document vectors."""
        ...


class FastEmbedEmbedder:
    """The real model. Loading takes a few seconds and ~1.5 GB of RAM: build it once (`get_embedder`)."""

    model = EMBEDDING_MODEL
    dimension = EMBEDDING_DIM

    def __init__(self, cache_dir: Path, *, allow_download: bool = False) -> None:
        from fastembed import TextEmbedding  # heavy import (onnxruntime), kept off the test path

        try:
            self._model: TextEmbedding = TextEmbedding(
                EMBEDDING_MODEL, cache_dir=str(cache_dir), local_files_only=not allow_download
            )
        except ValueError as e:  # fastembed's error when the files are neither cached nor downloadable
            raise EmbeddingModelMissing(
                f"{EMBEDDING_MODEL} not found in {cache_dir}: run `make embeddings-pull`"
            ) from e
        if self._model.embedding_size != EMBEDDING_DIM:  # the schema's vector(768) depends on it
            raise EmbeddingError(f"{EMBEDDING_MODEL}: dimension {self._model.embedding_size}")

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        return self._run([DOCUMENT_PROMPT + t for t in texts])

    def embed_query(self, text: str) -> Vector:
        return self._run([QUERY_PROMPT + text])[0]

    def _run(self, texts: list[str]) -> list[Vector]:
        return [v.tolist() for v in self._model.embed(texts, batch_size=BATCH_SIZE)]


class FakeEmbedder:
    """Deterministic stand-in for tests: feature hashing of the words, then unit length.

    Texts sharing words get close vectors, so similarity, clustering and nearest-neighbour code can be tested
    for real. Stable across processes (blake2b, not Python's salted `hash`). Queries and documents share one
    space here: the fake has no prompts.
    """

    model = "fake-hashing"

    def __init__(self, dimension: int = EMBEDDING_DIM) -> None:
        self.dimension = dimension

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        return [self._vector(t) for t in texts]

    def embed_query(self, text: str) -> Vector:
        return self._vector(text)

    def _vector(self, text: str) -> Vector:
        vector = [0.0] * self.dimension
        for word in re.findall(r"\w+", text.lower()):
            digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dimension
            vector[bucket] += 1.0 if digest[4] % 2 else -1.0
        norm = math.sqrt(sum(x * x for x in vector))
        if norm == 0:  # no word at all: a fixed unit vector rather than a zero one (cosine needs a norm)
            vector[0] = norm = 1.0
        return [x / norm for x in vector]


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """The process-wide model, loaded on first use (not at API start: startup stays fast)."""
    from app.core.settings import get_settings

    return FastEmbedEmbedder(get_settings().embeddings_cache_dir)


# ── `python -m app.core.embeddings [pull]` ──────────────────────────────────────────────────────────
#   pull  download the model into the cache once (make embeddings-pull, run by make setup)
#   none  load from the cache only (what the API does), then time one embedding and a batch of ten


def cached_model_bytes(cache_dir: Path) -> int:
    """Bytes of model files in the cache, 0 when the model is not there. Reads the directory, never loads."""
    if not any(cache_dir.glob(f"models--*{EMBEDDING_MODEL.split('/')[-1]}*")):
        return 0
    # the Hugging Face cache links files (symlinks and hard links): count each inode once, as `du` does
    files = (f for f in cache_dir.rglob("*") if f.is_file() and not f.is_symlink())
    sizes = {(st.st_dev, st.st_ino): st.st_size for st in (f.stat() for f in files)}
    return sum(sizes.values())


def benchmark(embedder: Embedder) -> str:
    """Time one embedding, then ten: French texts of ~100 words, the dataset's average length."""
    body = (
        "Bonjour, depuis la dernière mise à jour, l'export du diagramme de Gantt en PDF échoue dès que le "
        "projet dépasse deux cents tâches. Le fichier se télécharge mais reste vide, ou il manque la moitié "
        "des jalons. Nos chefs de projet préparent les comités de pilotage avec cet export chaque lundi, et "
        "ils doivent maintenant faire des captures d'écran à la main, page par page. C'est long, peu lisible "
        "pour nos clients, et cela donne une mauvaise image de notre équipe. Pouvez-vous nous dire si un "
        "correctif est prévu, et dans quel délai ? Merci d'avance pour votre retour."
    )
    texts = [f"Retour n°{i}. {body}" for i in range(10)]
    started = time.perf_counter()
    one = embedder.embed(texts[:1])[0]
    single_s = time.perf_counter() - started
    started = time.perf_counter()
    embedder.embed(texts)
    batch_s = time.perf_counter() - started
    norm = math.sqrt(sum(x * x for x in one))
    return f"1 item {single_s:.2f} s, batch of 10 {batch_s:.2f} s (dim {len(one)}, norm {norm:.3f})"


def _main(argv: list[str]) -> int:
    from app.core.settings import get_settings

    cache_dir = get_settings().embeddings_cache_dir
    pull = argv[:1] == ["pull"]
    started = time.perf_counter()
    try:
        embedder = FastEmbedEmbedder(cache_dir, allow_download=pull)
    except EmbeddingError as e:
        print(f"embeddings: {e}")
        return 1
    action = "ready (downloaded if missing)" if pull else "loaded from cache"
    print(f"{EMBEDDING_MODEL} {action} in {cache_dir.resolve()}, {time.perf_counter() - started:.1f} s")
    print(f"embed: {benchmark(embedder)}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
