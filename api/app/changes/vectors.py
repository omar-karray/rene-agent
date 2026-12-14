"""A need's vector made again at the change that left it without one (owner, 2026-12-14: « all the needs
re-embedded so the system is in sync »).

A change that rewords a need (`edit_need`: its sentence; its quotes), inserts one (`add_need`, `split_need`'s
new half, `merge_needs`, an undo that puts a deleted need back) leaves it without a vector in the store
(`ChangeTx.unembedded_needs`). The service embeds those needs here, in the change's own transaction, after
its writes and before `refresh`, on its apply and its undo paths alike: the request's centroid, its theme's
members and the analysis's next step (René's routes card, a run's grouping) read the PO's words at once, from
the panel, the chat or a guided step, since all of them change through `Changes`.

By the configured embedder (`core.embeddings.get_embedder`: the self-hosted model server by default, in
process with `local`; never a cloud API, rule 12), as the reading's own embedding pass. Its text is the one
the reading embeds (`reading.embed.need_document`: the sentence shown, the PO's when theirs, then its quotes).

The embedder failing (`EmbeddingError`: the model missing, a model server down) does not refuse the PO's
change: their words are kept, the vector stays NULL and the failure is logged; the safety nets compute it
later (`analysis/guided/decisions.embed_again` before step 2 reads its needs, the next reading run's
embedding pass). A change made with no embedder (`Changes(store)`, the tests' default) embeds nothing.
"""

import asyncio
import logging
from collections.abc import Callable
from typing import Protocol

from app.core.embeddings import Embedder, EmbeddingError, Vector

log = logging.getLogger(__name__)


class StaleNeeds(Protocol):
    """What a change's transaction tells of the needs it left without a vector, and saves for them."""

    async def unembedded_needs(self) -> dict[int, str]:
        """Need id → the text its vector is made from, for each need this transaction left without one."""
        ...

    async def set_need_vectors(self, vectors: dict[int, Vector], model: str) -> None: ...


# The embedder, built when a change first needs it (`core.embeddings.get_embedder`: a page that renames a
# request never loads the embedding model).
EmbedderOf = Callable[[], Embedder]


async def embed_stale(tx: StaleNeeds, embedder_of: EmbedderOf | None) -> int:
    """The needs this change left without a vector, embedded and saved in its transaction; how many. None
    with no embedder, or the embedder failing (logged: the change stands, the vector waits for a safety
    net)."""
    if embedder_of is None:
        return 0
    texts = await tx.unembedded_needs()
    if not texts:
        return 0
    try:
        embedder = embedder_of()
        vectors = await asyncio.to_thread(embedder.embed, list(texts.values()))
    except EmbeddingError as e:
        log.warning("need vectors not made at the change (%s): %s", sorted(texts), e)
        return 0
    await tx.set_need_vectors(dict(zip(texts, vectors, strict=True)), embedder.model)
    return len(texts)
