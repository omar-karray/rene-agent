"""The vectors the reading gives (ADR-055, ADR-057): one per need, one per feedback, never from a cloud API.

- A **need's** vector is made from its statement and its quotes, embedded as a *document* (`need_document`):
  René's words name the capability, the customer's words keep its context. It is what requests are grouped on
  (`app/analysis/requests`), so a feedback with two needs lands in two places.
- A **feedback's** vector is its own text alone (`feedback.raw_text`): what `search_feedback` compares a
  search phrase with. It no longer carries the need (v1's text + need mean, ADR-032): grouping reads the needs
  now.

`vectors_for` embeds the chunk just read and every need or feedback a previous run saved without a vector
(the model server was off), in one pass. Vectors of two runtimes never mix: if a stored vector comes from
another runtime it refuses (`EmbeddingMismatch`, the fix is `make embeddings-reembed`). The server off raises
`EmbeddingUnavailable`: the caller saves the readings without vectors and stops before grouping.
"""

import asyncio
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

from app.core.embeddings import Embedder, EmbeddingMismatch, Vector

QUOTE_SEPARATOR = "\n"


def need_document(statement: str, quotes: Sequence[str]) -> str:
    """The text a need's vector is made from: its statement, then its quotes, one per line."""
    return QUOTE_SEPARATOR.join([statement, *quotes])


@dataclass(frozen=True)
class Texts:
    """Texts to embed, by the key their vector is saved under."""

    needs: dict[str, str] = field(default_factory=dict)  # need key → `need_document`
    feedback: dict[int, str] = field(default_factory=dict)  # feedback id → its raw text


@dataclass(frozen=True)
class Vectors:
    needs: dict[str, Vector] = field(default_factory=dict)
    feedback: dict[int, Vector] = field(default_factory=dict)
    model: str = ""

    def __len__(self) -> int:
        return len(self.needs) + len(self.feedback)


def merged(*parts: Texts) -> Texts:
    return Texts(
        needs={k: v for p in parts for k, v in p.needs.items()},
        feedback={k: v for p in parts for k, v in p.feedback.items()},
    )


def refuse_foreign(stored: Collection[str], embedder: Embedder) -> None:
    """`EmbeddingMismatch` if a stored vector comes from another runtime than the configured one."""
    if foreign := set(stored) - {embedder.model}:
        raise EmbeddingMismatch(
            f"the stored vectors come from {', '.join(sorted(foreign))}, not from {embedder.model} "
            "(EMBEDDINGS_BACKEND): run `make embeddings-reembed` before analysing"
        )


def _embed(embedder: Embedder, texts: list[str]) -> list[Vector]:
    return embedder.embed(texts) if texts else []


async def vectors_for(texts: Texts, embedder: Embedder) -> Vectors:
    """Every text's vector, off the event loop. Nothing to embed: the embedder is not called."""
    if not texts.needs and not texts.feedback:
        return Vectors(model=embedder.model)
    needs = await asyncio.to_thread(_embed, embedder, list(texts.needs.values()))
    feedback = await asyncio.to_thread(_embed, embedder, list(texts.feedback.values()))
    return Vectors(
        needs=dict(zip(texts.needs, needs, strict=True)),
        feedback=dict(zip(texts.feedback, feedback, strict=True)),
        model=embedder.model,
    )
