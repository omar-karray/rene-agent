"""A feedback's vector (T4.2, ADR-032, ADR-055): what it is made of, and the work that gives one to every read
feedback still without it.

A vector is made from the text **and** the need the reading found (`feedback_vectors`), so it comes after the
reading. The two are saved apart: `analyze.embed_feedback` first saves the chunk's readings (the model's
work is never lost), then `embed_missing` embeds every read feedback that has no vector yet: that chunk's,
and any a run left behind when the model server stopped answering. So the « later step » that fills a missing
vector is the next pass of the same node, on this run or the next one, and a read feedback without a vector
is only ever a state between two runs: it is in no theme and no search until it has one (the queries skip
it).

Vectors from two runtimes never mix (ADR-055): before adding any, `embed_missing` checks that every stored
vector was made by the configured runtime (`feedback.embedding_model`); otherwise it refuses with the command
that re-embeds them all (`make embeddings-reembed`), and the analysis stops before grouping.
"""

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np

from app.core.embeddings import Embedder, EmbeddingMismatch, Vector
from app.domain.clustering import centroid
from app.domain.insight import FeedbackInsight


@dataclass(frozen=True)
class Reading:
    """A read feedback as its vector is made: its id, its full text, and the need its reading found."""

    id: str
    text: str
    need: str


def need_text_of(feature_requests: Sequence[str], key_quote: str) -> str:
    """What the reading found as the need: the requested capabilities, else the verbatim key quote."""
    return "; ".join(feature_requests) or key_quote


def need_text(insight: FeedbackInsight) -> str:
    return need_text_of(insight.feature_requests, insight.key_quote)


def feedback_vectors(embedder: Embedder, readings: Sequence[Reading]) -> list[Vector]:
    """A feedback's vector is the mean direction of two embeddings: its full text, and its need.

    Measured in T4.2 (journal, ADR-032) on the 273 dataset items: the full text alone splits themes (the
    context around the request, a robot fleet or a building site, weighs as much as the request), the need
    alone merges different themes phrased alike; their mean recovers all 11 themes. Both are embedded as
    documents, by the configured runtime (never a cloud API, hard rule 12).
    """
    if not readings:
        return []
    texts = embedder.embed([r.text for r in readings])
    needs = embedder.embed([r.need for r in readings])
    return [centroid(np.array([t, n])).tolist() for t, n in zip(texts, needs, strict=True)]


class VectorStore(Protocol):
    async def unembedded(self) -> list[Reading]:
        """Read feedback without a vector, by id."""
        ...

    async def embedding_models(self) -> set[str]:
        """The runtimes that made the stored feedback vectors (`embedding_model`)."""
        ...

    async def save_vectors(self, vectors: Mapping[str, Vector], model: str) -> None:
        """Each feedback's vector and the runtime that made it, in one transaction."""
        ...


async def embed_missing(store: VectorStore, embedder: Embedder) -> int:
    """Embeds every read feedback without a vector; returns how many. Nothing to embed: the embedder is not
    called (the model server is not even reached). Raises `EmbeddingError`: the server is off
    (`EmbeddingUnavailable`, nothing written), or the stored vectors are another runtime's
    (`EmbeddingMismatch`)."""
    readings = await store.unembedded()
    if not readings:
        return 0
    if foreign := await store.embedding_models() - {embedder.model}:
        raise EmbeddingMismatch(
            f"the stored feedback vectors come from {', '.join(sorted(foreign))}, not from {embedder.model} "
            "(EMBEDDINGS_BACKEND): run `make embeddings-reembed` before analysing"
        )
    vectors = await asyncio.to_thread(feedback_vectors, embedder, readings)  # off the event loop
    await store.save_vectors({r.id: v for r, v in zip(readings, vectors, strict=True)}, embedder.model)
    return len(readings)
