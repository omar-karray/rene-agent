"""Text embeddings (T1.2, ADR-020 amended, ADR-055): one model, two runtimes, one chosen by a setting.

Model: `google/embeddinggemma-300m`, 768 dimensions, multilingual, 2 048-token input (chosen in spike S3:
best nearest-neighbour theme purity on the French dataset). The dimension is part of the database schema
(`vector(768)`), so it is a constant here, not a setting: another dimension is a migration plus a re-embed,
and a runtime that answers another one is refused (`EmbeddingMismatch`), never stored.

Where it runs (`EMBEDDINGS_BACKEND`, ADR-055):
- `server` (default): a self-hosted OpenAI-compatible server, `POST {base}/embeddings`: by default the one
  René already uses as its `local` LLM provider (LM Studio today), same address and key (`LOCAL_LLM_URL`,
  `app/core/llm.ProviderConfig`, one place). `EMBEDDINGS_URL` / `EMBEDDINGS_API_KEY` point it at another
  server (TC.21, ADR-078): llama.cpp's `llama-server` serves one model per process, so its chat model and its
  embedding model (`--embeddings`) may be two instances. The model id is the one the server lists
  (`EMBEDDINGS_MODEL`). Texts go in batches of `SERVER_BATCH_SIZE`; a server that is off, slow or refusing
  raises `EmbeddingUnavailable` at once (3 s to connect, no hidden retry), and each caller decides what that
  means (ADR-055: a reading kept without its vector, a search that says it cannot search, an index run that
  fails and leaves the table as it was).
- `local`: the same model in process with `fastembed` (ONNX on CPU), the fallback, chosen on purpose. Its
  files come once from `make embeddings-pull` into the `copilot-models` volume and load from there only
  (`local_files_only`), so the API never reaches the network for a model.

Never a cloud embedding API (hard rule 12), whatever the chat provider is: the server is ours. There is no
silent fallback from one runtime to the other: vectors from two runtimes are close but not interchangeable,
so each row records the runtime's model id (`embedding_model`) and switching is one deliberate re-embed of
everything (`make embeddings-reembed`, `app/retrieval/reembed.py`).

The model is asymmetric: it expects a prompt before the text. Stored texts are embedded as *documents*; a
search phrase typed by the PO or the chat is embedded as a *query* (prompts from the model card). Both
runtimes add the prompts here, on the client side, so they embed exactly the same strings. Every vector is
returned at unit length (cosine everywhere).

`embed` is synchronous (CPU-bound in process, blocking I/O on the server): async code calls it through
`asyncio.to_thread`. Tests use `FakeEmbedder` and a fake HTTP server (hard rule 7: no model, no network in
`make test`).
"""

from __future__ import annotations

import hashlib
import math
import os
import re
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal, Protocol

import httpx
import numpy as np
from pydantic import BaseModel, ValidationError

from app.core.llm import CONNECT_TIMEOUT_S, ProviderConfig

if TYPE_CHECKING:
    from fastembed import TextEmbedding

    from app.core.settings import Settings

# The locked onnxruntime (1.32) starts a usage-telemetry client unless this is set before it loads:
# nothing about this process leaves it, in the stack or in `make test`.
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")

Backend = Literal["server", "local"]

EMBEDDING_MODEL = "google/embeddinggemma-300m"  # the model, and the in-process runtime's id
EMBEDDING_DIM = 768
DOCUMENT_PROMPT = "title: none | text: "
QUERY_PROMPT = "task: search result | query: "
# In process, one text per model call: a batch is padded to its longest text, and on feedback of mixed length
# the padding costs more than batching saves (measured in the container on 40 dataset texts: batch 1 → 16.0 s,
# 4 → 22.5 s, 16 → 28.3 s). It also keeps memory flat whatever the text length (up to 2 048 tokens).
BATCH_SIZE = 1
# On the model server, many texts per request: one round trip per batch instead of per text. 32 texts of at
# most ~600 tokens (a knowledge section) keep one request well under the read timeout.
SERVER_BATCH_SIZE = 32
SERVER_READ_TIMEOUT_S = 60.0

Vector = list[float]


class EmbeddingError(Exception):
    """Base class of this module's errors."""


class EmbeddingModelMissing(EmbeddingError):
    """The model files are not in the cache directory: run `make embeddings-pull` (needs the network once)."""


class EmbeddingUnavailable(EmbeddingError):
    """The model server could not answer: not configured, unreachable, too slow, or an HTTP error."""


class EmbeddingMismatch(EmbeddingError):
    """The runtime answered something the database cannot hold: another dimension, a count that does not match
    the texts sent, a zero vector, or vectors stored by another runtime."""


class Embedder(Protocol):
    model: str  # the runtime's model id, recorded beside each stored vector
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        """One unit-length vector per text, in order: texts stored and compared (feedback, themes)."""
        ...

    def embed_query(self, text: str) -> Vector:
        """The vector of a search phrase, to compare with document vectors."""
        ...


def unit(vector: Sequence[float], model: str) -> Vector:
    """The vector at unit length, after checking it fits the schema's `vector(768)`."""
    if len(vector) != EMBEDDING_DIM:
        raise EmbeddingMismatch(
            f"{model} answered {len(vector)} dimensions, the database holds {EMBEDDING_DIM}: "
            "is EMBEDDINGS_MODEL EmbeddingGemma?"
        )
    array = np.asarray(vector, dtype=np.float64)
    norm = float(np.linalg.norm(array))
    if not math.isfinite(norm) or norm == 0.0:
        raise EmbeddingMismatch(f"{model} answered a vector of norm {norm}")
    return [float(x) for x in array / norm]


# ── The self-hosted model server (default) ──────────────────────────────────────────────────────────


class _Embedding(BaseModel):
    index: int
    embedding: list[float]


class _EmbeddingsAnswer(BaseModel):
    """The part of the OpenAI-compatible `/embeddings` answer we read."""

    data: list[_Embedding]


class ServerEmbedder:
    """EmbeddingGemma on the self-hosted model server, `POST {base_url}/embeddings`, batched."""

    dimension = EMBEDDING_DIM

    def __init__(
        self,
        config: ProviderConfig,
        *,
        batch_size: int = SERVER_BATCH_SIZE,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.model = config.model
        self._config = config
        self._batch_size = batch_size
        self._transport = transport  # tests only: a fake server

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        return self._run([DOCUMENT_PROMPT + t for t in texts])

    def embed_query(self, text: str) -> Vector:
        return self._run([QUERY_PROMPT + text])[0]

    def _run(self, inputs: list[str]) -> list[Vector]:
        if not inputs:
            return []
        if not self._config.configured:
            raise EmbeddingUnavailable(
                "the model server is not configured (EMBEDDINGS_URL or LOCAL_LLM_URL in .env)"
            )
        url = f"{self._config.base_url.rstrip('/')}/embeddings"
        vectors: list[Vector] = []
        with httpx.Client(
            timeout=httpx.Timeout(SERVER_READ_TIMEOUT_S, connect=CONNECT_TIMEOUT_S),
            headers={"Authorization": f"Bearer {self._config.api_key}"},
            transport=self._transport,
        ) as client:
            for start in range(0, len(inputs), self._batch_size):
                vectors.extend(self._batch(client, url, inputs[start : start + self._batch_size]))
        return vectors

    def _batch(self, client: httpx.Client, url: str, batch: list[str]) -> list[Vector]:
        # The error names the failure, never the server's address (rule 14: it may end up in a run's stats).
        try:
            response = client.post(url, json={"model": self.model, "input": batch})
        except httpx.TimeoutException as e:
            raise EmbeddingUnavailable(f"the model server did not answer in time ({type(e).__name__})") from e
        except httpx.HTTPError as e:
            raise EmbeddingUnavailable(f"the model server is unreachable ({type(e).__name__})") from e
        if response.status_code != 200:
            detail = " ".join(response.text.split())[:200]
            raise EmbeddingUnavailable(f"the model server answered HTTP {response.status_code}: {detail}")
        try:
            answer = _EmbeddingsAnswer.model_validate_json(response.content)
        except ValidationError as e:
            raise EmbeddingMismatch(f"{self.model}: not an embeddings answer") from e
        if sorted(d.index for d in answer.data) != list(range(len(batch))):
            raise EmbeddingMismatch(f"{self.model}: {len(batch)} texts sent, {len(answer.data)} vectors back")
        return [unit(d.embedding, self.model) for d in sorted(answer.data, key=lambda d: d.index)]


EMBEDDINGS_URL_KEY = "EMBEDDINGS_URL"
EMBEDDINGS_API_KEY_KEY = "EMBEDDINGS_API_KEY"


def own_server(env: Mapping[str, str] | None = None) -> bool:
    """True when the embeddings have a server of their own (`EMBEDDINGS_URL` set), False when they share the
    `local` chat provider's."""
    return bool((os.environ if env is None else env).get(EMBEDDINGS_URL_KEY))


def server_config(settings: Settings, env: Mapping[str, str] | None = None) -> ProviderConfig:
    """The embedding server: `EMBEDDINGS_URL` / `EMBEDDINGS_API_KEY` when set, each else the `local` chat
    provider's (read as `app/core/llm.py` reads it, one place); the model is the embedding model's id there.
    Per key: a second server on the same machine usually shares the first one's key, or needs none."""
    e = os.environ if env is None else env
    local = ProviderConfig.from_env("local", e)
    return replace(
        local,
        base_url=e.get(EMBEDDINGS_URL_KEY) or local.base_url,
        api_key=e.get(EMBEDDINGS_API_KEY_KEY) or local.api_key,
        model=settings.embeddings_model,
    )


# ── In process (fallback) ───────────────────────────────────────────────────────────────────────────


class FastEmbedEmbedder:
    """The model in process. Loading takes a few seconds and ~1.5 GB of RAM: build it once
    (`get_embedder`)."""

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
            raise EmbeddingMismatch(f"{EMBEDDING_MODEL}: dimension {self._model.embedding_size}")

    def embed(self, texts: Sequence[str]) -> list[Vector]:
        return self._run([DOCUMENT_PROMPT + t for t in texts])

    def embed_query(self, text: str) -> Vector:
        return self._run([QUERY_PROMPT + text])[0]

    def _run(self, texts: list[str]) -> list[Vector]:
        return [unit(v.tolist(), self.model) for v in self._model.embed(texts, batch_size=BATCH_SIZE)]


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


# ── The configured embedder ─────────────────────────────────────────────────────────────────────────


def build_embedder(settings: Settings, backend: Backend | None = None) -> Embedder:
    """The embedder of `backend` (default: the configured one). The server's needs no connection to build;
    the in-process one loads its model now (`EmbeddingModelMissing` without its files)."""
    if (backend or settings.embeddings_backend) == "local":
        return FastEmbedEmbedder(settings.embeddings_cache_dir)
    return ServerEmbedder(server_config(settings))


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """The process-wide embedder, built on first use (not at API start: startup stays fast)."""
    from app.core.settings import get_settings

    return build_embedder(get_settings())


# ── `python -m app.core.embeddings [pull]` ──────────────────────────────────────────────────────────
#   pull  download the in-process fallback's model files once (make embeddings-pull, run by make setup)
#   none  the configured embedder: time one embedding and a batch of ten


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

    settings = get_settings()
    pull = argv[:1] == ["pull"]
    started = time.perf_counter()
    try:
        if pull:
            embedder: Embedder = FastEmbedEmbedder(settings.embeddings_cache_dir, allow_download=True)
            where = f"in process, files in {settings.embeddings_cache_dir.resolve()}"
        else:
            embedder = build_embedder(settings)
            where = settings.embeddings_backend
        print(f"{embedder.model} ready ({where}) in {time.perf_counter() - started:.1f} s")
        print(f"embed: {benchmark(embedder)}")
    except EmbeddingError as e:
        print(f"embeddings: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
