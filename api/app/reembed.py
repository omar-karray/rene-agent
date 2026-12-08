"""`python -m app.reembed` (`make embeddings-reembed`, ADR-055): every stored vector made again by the
configured embedder, in one recorded run.

Why: vectors from two runtimes (the model server, the model in process) are close but not interchangeable, so
a switch of `EMBEDDINGS_BACKEND` (or of `EMBEDDINGS_MODEL`) is followed by this command, once, before anything
is analysed or searched (the analysis refuses to add vectors beside another runtime's: `analyze_embed`).

What a vector is stored for, and what this does with it:
- `feedback.embedding`: every read feedback, made again from its text and the need its reading found
  (`analyze_embed.feedback_vectors`, the analysis's own function), with the runtime's id (`embedding_model`).
  A read feedback still without a vector (the server was off during an analysis) gets one too.
- `theme.centroid`: the unit mean of its members' vectors, recomputed from their new vectors
  (`clustering.centroid`, as the analysis computes it). Themes keep their members, names and ids: who belongs
  where was decided by the grouping, and a re-embed is not a regrouping (`make reanalyze` is).
- `knowledge_chunk.embedding`: every section of the knowledge index, made again from the same text the indexer
  embedded (`chunking.section_text`, checked against the row's `content_hash`).
Request centroids are computed when read, from the feedback vectors: nothing stored to redo.

Three steps, named like the graphs' nodes and recorded in the `run` table as graph `embeddings` (the console's
Runs list shows it): `embed_feedback`, `embed_sections`, `save_vectors`. Every vector is computed before
anything is written, and the write is one transaction: a server that stops midway leaves every table as it
was, and the run is closed with the error. Running it twice gives the same vectors: idempotent. Refused while
another run is in progress (as `make reanalyze`). No model call besides the embedder; no network but the model
server's.
"""

import argparse
import asyncio
import hashlib
import sys
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.console_knowledge import recorded_step
from app.console_seed import RunLog, SqlRunLog
from app.core.embeddings import Embedder, EmbeddingError, Vector, build_embedder
from app.core.settings import get_settings
from app.db import runs
from app.db.models import Feedback, KnowledgeChunk, Theme, feedback_theme
from app.db.session import dispose_engine, get_sessionmaker
from app.domain.clustering import centroid
from app.graphs.analyze_embed import Reading, feedback_vectors, need_text_of
from app.graphs.analyze_store import vector_rows
from app.retrieval.chunking import section_text

RUN_NAME = "embeddings"  # the `run` row's graph
NODES = ("embed_feedback", "embed_sections", "save_vectors")


@dataclass(frozen=True)
class Section:
    """A section of the knowledge index as its vector is made: its id and the text the indexer embedded."""

    id: int
    text: str


class ReembedStore(Protocol):
    async def readings(self) -> list[Reading]:
        """Every read feedback, by id, with or without a vector."""
        ...

    async def theme_members(self) -> dict[int, list[str]]:
        """Each theme's member feedback ids."""
        ...

    async def sections(self) -> list[Section]:
        """Every section of the knowledge index, by id. `ValueError` if one's text does not hash to its
        `content_hash` (it would not be the text the indexer embedded)."""
        ...

    async def save(
        self,
        feedback: Mapping[str, Vector],
        model: str,
        centroids: Mapping[int, Vector],
        sections: Mapping[int, Vector],
    ) -> None:
        """All the vectors, in one transaction."""
        ...


class ReembedReport(BaseModel):
    run_id: int
    model: str  # the runtime's model id, now on every vector
    feedback: int
    themes: int
    sections: int
    seconds: float


def theme_centroids(members: Mapping[int, Sequence[str]], vectors: Mapping[str, Vector]) -> dict[int, Vector]:
    """Each theme's centroid from its members' new vectors (a theme with no member embedded keeps its own)."""
    return {
        theme_id: centroid(np.array([vectors[m] for m in ids if m in vectors])).tolist()
        for theme_id, ids in members.items()
        if any(m in vectors for m in ids)
    }


async def run_reembed(store: ReembedStore, embedder: Embedder, log: RunLog) -> ReembedReport:
    """embed_feedback → embed_sections → save_vectors, recorded as one `embeddings` run."""
    run_id = await log.start(RUN_NAME)
    started = time.perf_counter()
    steps: list[dict[str, object]] = []

    async def step[T](node: str, work: Callable[[], Awaitable[T]]) -> T:
        began = time.perf_counter()
        try:
            result = await work()
        except Exception:
            steps.append(recorded_step(node, began, error=True))
            raise
        steps.append(recorded_step(node, began))
        return result

    async def embed_feedback() -> dict[str, Vector]:
        readings = await store.readings()
        vectors = await asyncio.to_thread(feedback_vectors, embedder, readings)  # blocking: off the loop
        return {r.id: v for r, v in zip(readings, vectors, strict=True)}

    async def embed_sections() -> dict[int, Vector]:
        sections = await store.sections()
        vectors = await asyncio.to_thread(embedder.embed, [s.text for s in sections])
        return {s.id: v for s, v in zip(sections, vectors, strict=True)}

    try:
        feedback = await step("embed_feedback", embed_feedback)
        sections = await step("embed_sections", embed_sections)
        centroids = theme_centroids(await store.theme_members(), feedback)
        await step("save_vectors", lambda: store.save(feedback, embedder.model, centroids, sections))
    except Exception as e:  # the model server off, a section that changed under us, the database down
        await log.finish(run_id, {"error": f"{type(e).__name__}: {e}"[:500], "steps": steps})
        raise
    report = ReembedReport(
        run_id=run_id,
        model=embedder.model,
        feedback=len(feedback),
        themes=len(centroids),
        sections=len(sections),
        seconds=round(time.perf_counter() - started, 2),
    )
    await log.finish(run_id, report.model_dump(mode="json", exclude={"run_id"}) | {"steps": steps})
    return report


class SqlReembedStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def readings(self) -> list[Reading]:
        query = (
            select(Feedback.id, Feedback.raw_text, Feedback.feature_requests, Feedback.key_quote)
            .where(Feedback.processed_at.is_not(None))
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [
                Reading(str(i), text, need_text_of(needs or [], quote or ""))
                for i, text, needs, quote in rows
            ]

    async def theme_members(self) -> dict[int, list[str]]:
        query = select(feedback_theme.c.theme_id, feedback_theme.c.feedback_id).order_by(
            feedback_theme.c.theme_id, feedback_theme.c.feedback_id
        )
        members: dict[int, list[str]] = {}
        async with self._sessions() as session:
            for theme_id, feedback_id in (await session.execute(query)).tuples():
                members.setdefault(theme_id, []).append(str(feedback_id))
        return members

    async def sections(self) -> list[Section]:
        query = select(
            KnowledgeChunk.id,
            KnowledgeChunk.page_title,
            KnowledgeChunk.heading,
            KnowledgeChunk.text,
            KnowledgeChunk.content_hash,
        ).order_by(KnowledgeChunk.id)
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        sections = [Section(i, section_text(title, heading, text)) for i, title, heading, text, _ in rows]
        hashes = {i: digest for i, _, _, _, digest in rows}
        changed = [s.id for s in sections if hashlib.sha256(s.text.encode()).hexdigest() != hashes[s.id]]
        if changed:
            raise ValueError(
                f"{len(changed)} sections differ from what was embedded: run `make knowledge-index`"
            )
        return sections

    async def save(
        self,
        feedback: Mapping[str, Vector],
        model: str,
        centroids: Mapping[int, Vector],
        sections: Mapping[int, Vector],
    ) -> None:
        bulk: list[tuple[Any, list[dict[str, Any]]]] = [
            (Feedback, vector_rows(feedback, model)),
            (Theme, [{"id": t, "centroid": list(v)} for t, v in centroids.items()]),
            (KnowledgeChunk, [{"id": s, "embedding": list(v)} for s, v in sections.items()]),
        ]
        async with self._sessions() as session, session.begin():
            for entity, rows in bulk:
                if rows:
                    await session.execute(update(entity), rows)  # ORM bulk UPDATE by primary key


# ── `python -m app.reembed` (make embeddings-reembed) ───────────────────────────────────────────────


async def _main() -> int:
    settings = get_settings()
    sessions = get_sessionmaker()
    try:
        if busy := await runs.open_runs(sessions):
            print(f"refused: a run is in progress ({', '.join(busy)}); wait for it to end")
            return 1
        embedder = build_embedder(settings)
        print(f"re-embedding with {embedder.model} ({settings.embeddings_backend}) …", flush=True)
        report = await run_reembed(SqlReembedStore(sessions), embedder, SqlRunLog(sessions))
    except EmbeddingError as e:
        print(f"embeddings: {e}. Nothing was changed.")
        return 1
    finally:
        await dispose_engine()
    print(
        f"embeddings #{report.run_id}: {report.feedback} feedback, {report.themes} theme centroids, "
        f"{report.sections} knowledge sections, by {report.model}, in {report.seconds:.1f} s"
    )
    return 0


if __name__ == "__main__":
    argparse.ArgumentParser(
        description="Re-embed every stored vector (feedback, theme centroids, knowledge sections) with the "
        "configured embedder, in one transaction (ADR-055)."
    ).parse_args()
    sys.exit(asyncio.run(_main()))
