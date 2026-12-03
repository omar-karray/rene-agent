"""LangGraph checkpointer on Postgres (T1.4): where a paused graph waits for the PO.

A graph that reaches `interrupt()` (story review, hard rule 4) stops; its state is written here under its
`thread_id`, and `Command(resume=...)` continues it later, from another request or after an API restart.

Async saver, because the graphs are async (FastAPI handlers, `astream_events`). It runs on a psycopg
connection pool rather than one connection, so concurrent graphs never queue behind each other.

Its tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) belong to
LangGraph, which versions them itself: `setup_checkpointer` applies its migrations and is called by
`make migrate`, next to Alembic (which ignores these tables). The runtime factory never runs DDL.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from app.db.session import libpq_dsn

# What the saver requires of every connection: autocommit (its setup creates indexes CONCURRENTLY),
# no server-side prepared statements (safe behind any pooler), dict rows (its queries read columns by name).
CONNECTION_KWARGS: dict[str, Any] = {"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row}
POOL_MAX_SIZE = 5


def connection_pool(database_url: str) -> AsyncConnectionPool[AsyncConnection[DictRow]]:
    """A closed pool: open it with `async with`."""
    return AsyncConnectionPool(
        libpq_dsn(database_url),
        connection_class=AsyncConnection[DictRow],
        kwargs=CONNECTION_KWARGS,
        min_size=1,
        max_size=POOL_MAX_SIZE,
        open=False,
    )


@asynccontextmanager
async def open_checkpointer(database_url: str) -> AsyncIterator[AsyncPostgresSaver]:
    """The saver for the graphs, for as long as the context is open (the API lifespan, a script)."""
    async with connection_pool(database_url) as pool:
        yield AsyncPostgresSaver(pool)


async def setup_checkpointer(database_url: str) -> None:
    """Create or upgrade LangGraph's checkpoint tables. Idempotent."""
    async with open_checkpointer(database_url) as saver:
        await saver.setup()
