"""`python -m app.db.check` (make db-check): the data layer, live, from inside copilot-api.

1. schema     the database is at the code's Alembic head and matches the models (`alembic check`);
2. embedding  the configured embedder (ADR-055: the self-hosted model server, or the model in process from
              the `copilot-models` volume) embeds real text and is timed;
3. vectors    real vectors are inserted, the nearest neighbours of a query come back in the right order,
              and Postgres can serve that query from the HNSW index;
4. checkpoint a tiny graph pauses at `interrupt()`, its state is read back through a new connection pool,
              then it resumes to the end.
Nothing is left behind: probe rows are rolled back and the probe thread is deleted.

These checks need the running stack, so they are not in `make test` (offline, hard rule 7). The developer
console runs the same `db_check` inside the API (TC.9, `POST /console/checks/database`). The probe graph
also runs offline on an in-memory saver (tests/db/test_checkpointer.py): same graph, two savers.
"""

from __future__ import annotations

import asyncio
import logging
import resource
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, NotRequired, TypedDict
from uuid import uuid4

from alembic import command
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, create_engine, pool, select, text

from app.core.checks import CheckLine, render, timed
from app.core.embeddings import EMBEDDING_DIM, Embedder, benchmark, build_embedder
from app.core.settings import get_settings
from app.db.checkpointer import open_checkpointer
from app.db.migrate import alembic_config
from app.db.models import Channel, Feedback
from app.db.session import database_url, get_sessionmaker


class CheckFailed(Exception):
    pass


# ── The probe graph: one node that asks the PO, as the stories graph will ───────────────────────────


class ProbeState(TypedDict):
    draft: str
    decision: NotRequired[str]


def _review(state: ProbeState) -> dict[str, str]:
    # interrupt() alone in its node: LangGraph re-runs the node from its start on resume
    return {"decision": interrupt({"draft": state["draft"]})}


def build_probe_graph(checkpointer: BaseCheckpointSaver[Any]) -> CompiledStateGraph[Any]:
    graph = StateGraph(ProbeState)
    graph.add_node("review", _review)
    graph.add_edge(START, "review")
    graph.add_edge("review", END)
    return graph.compile(checkpointer=checkpointer)


# ── Checks: each returns a one-line detail or raises ────────────────────────────────────────────────


def _schema() -> str:
    config = alembic_config()
    head = ScriptDirectory.from_config(config).get_current_head()
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    engine.dispose()
    if current != head:
        raise CheckFailed(f"database at {current}, code at {head}: run `make migrate`")
    command.check(config)  # raises when autogenerate finds a difference between models and database
    return f"at head {head}, models and database in sync"


GANTT_TEXTS = [
    "L'export Gantt en PDF plante dès que le projet dépasse 200 tâches.",
    "Impossible d'exporter le diagramme de Gantt : le fichier généré est vide.",
]
OTHER_TEXT = "Nous voulons nous connecter avec notre annuaire d'entreprise (SSO SAML)."


async def _vectors(embedder: Embedder) -> str:
    texts = [*GANTT_TEXTS, OTHER_TEXT]
    vectors = await asyncio.to_thread(embedder.embed, texts)
    query = await asyncio.to_thread(embedder.embed_query, "problème d'export du Gantt")
    distance = Feedback.embedding.cosine_distance(query)
    async with get_sessionmaker()() as session:
        session.add_all(
            Feedback(
                channel=Channel.INAPP,
                source_ref=f"db-check-{i}",
                received_at=datetime.now(UTC),
                content_hash=f"db-check-{i}",
                raw_text=t,
                embedding=v,
                embedding_model=embedder.model,
            )
            for i, (t, v) in enumerate(zip(texts, vectors, strict=True))
        )
        await session.flush()
        ranked = (
            await session.execute(
                select(Feedback.source_ref, distance)
                .where(Feedback.source_ref.like("db-check-%"))
                .order_by(distance)
            )
        ).all()
        # Planner's choice at this size is a sequential scan (exact, and faster); forbid it to prove
        # the index serves the cosine operator.
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        plan = (
            await session.execute(
                text("EXPLAIN SELECT id FROM feedback ORDER BY embedding <=> :q LIMIT 5").bindparams(
                    bindparam("q", type_=Vector(EMBEDDING_DIM))
                ),
                {"q": query},
            )
        ).scalars()
        uses_index = any("ix_feedback_embedding_hnsw" in line for line in plan)
        await session.rollback()
    order = [ref for ref, _ in ranked]
    if order[-1] != "db-check-2":
        raise CheckFailed(f"nearest neighbours in the wrong order: {order}")
    if not uses_index:
        raise CheckFailed("the HNSW index cannot serve ORDER BY embedding <=> query")
    distances = ", ".join(f"{d:.3f}" for _, d in ranked)
    return f"3 rows inserted, Gantt query → {order} (cosine distance {distances}), HNSW index usable"


async def _checkpoint() -> str:
    url = database_url()
    thread_id = f"db-check-{uuid4().hex[:12]}"
    config: Any = {"configurable": {"thread_id": thread_id}}
    async with open_checkpointer(url) as saver:
        await build_probe_graph(saver).ainvoke({"draft": "US-probe"}, config)
    async with open_checkpointer(url) as saver:  # a new pool: the pause can only come from Postgres
        graph = build_probe_graph(saver)
        paused = await graph.aget_state(config)
        if paused.next != ("review",):
            raise CheckFailed(f"expected a pause at 'review', got next={paused.next}")
        result = await graph.ainvoke(Command(resume="approved"), config)
        await saver.adelete_thread(thread_id)
    if result.get("decision") != "approved":
        raise CheckFailed(f"resumed state: {result}")
    return "paused at interrupt(), read back through a new pool, resumed with 'approved', thread deleted"


async def db_check(load_embedder: Callable[[], Embedder]) -> list[CheckLine]:
    """The four checks, each reported and the next still run. `load_embedder`: the configured embedder built
    fresh (`make db-check`) or the API's own process-wide one (the console, `get_embedder`)."""
    lines = [await timed("schema", lambda: asyncio.to_thread(_schema))]
    embedder: Embedder | None = None

    async def load() -> str:
        nonlocal embedder
        embedder = await asyncio.to_thread(load_embedder)
        timings = await asyncio.to_thread(benchmark, embedder)
        rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024  # KiB on Linux
        return f"{embedder.model} ready; {timings}; peak RSS {rss_mb} MiB"

    lines.append(await timed("embedding", load))
    if embedder is not None:
        loaded = embedder
        lines.append(await timed("vectors", lambda: _vectors(loaded)))
    else:
        lines.append(CheckLine("vectors", False, "skipped: needs the embedder"))
    lines.append(await timed("checkpoint", _checkpoint))
    return lines


async def main() -> int:
    logging.basicConfig(level=logging.WARNING)  # keeps Alembic's INFO lines out of the report
    return render(await db_check(lambda: build_embedder(get_settings())))


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
