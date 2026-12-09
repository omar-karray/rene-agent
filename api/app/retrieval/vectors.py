"""A feedback's vector (T4.2, ADR-032, ADR-055): what it is made of, as `make embeddings-reembed`
(`retrieval/reembed.py`) makes it again for every read feedback.

A vector is made from the text **and** the need the reading found (`feedback_vectors`). Moved here from the v1
analysis (`graphs/analyze_embed.py`, `analyze_store.vector_rows`) when it was deleted (TC.39): the re-embed is
their last user.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.embeddings import Embedder, Vector
from app.domain.clustering import centroid


@dataclass(frozen=True)
class Reading:
    """A read feedback as its vector is made: its id, its full text, and the need its reading found."""

    id: str
    text: str
    need: str


def need_text_of(feature_requests: Sequence[str], key_quote: str) -> str:
    """What the reading found as the need: the requested capabilities, else the verbatim key quote."""
    return "; ".join(feature_requests) or key_quote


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


def vector_rows(vectors: Mapping[str, Vector], model: str) -> list[dict[str, Any]]:
    """Rows of an ORM bulk UPDATE by primary key: each feedback's vector and the runtime that made it."""
    return [{"id": int(i), "embedding": list(v), "embedding_model": model} for i, v in vectors.items()]
