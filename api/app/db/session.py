"""Async engine and sessions (T1.3): SQLAlchemy 2 on psycopg 3, one engine per process, built on first use.

`DATABASE_URL` is `postgresql+psycopg://...`: with `create_async_engine` SQLAlchemy picks psycopg's async
driver from the same URL that Alembic uses synchronously, so there is one setting for both.
"""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import get_settings


class DatabaseNotConfigured(RuntimeError):
    """`DATABASE_URL` is empty (outside docker compose, without `.env`)."""


def database_url() -> str:
    url = get_settings().database_url.get_secret_value()
    if not url:
        raise DatabaseNotConfigured("DATABASE_URL is not set")
    return url


def libpq_dsn(url: str) -> str:
    """The same URL for plain psycopg (LangGraph's checkpointer, probes): without SQLAlchemy's driver tag."""
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    # pre-ping: a connection dropped by a Postgres restart (make demo-reset) is replaced, not reused
    return create_async_engine(database_url(), pool_size=5, pool_pre_ping=True)


@lru_cache(maxsize=1)
def get_sessionmaker() -> async_sessionmaker[AsyncSession]:
    # objects stay readable after commit: async code cannot lazy-load an expired attribute
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request. Endpoints commit explicitly; anything else rolls back."""
    async with get_sessionmaker()() as session:
        yield session


async def dispose_engine() -> None:
    """Close the pool at shutdown, if the engine was ever built."""
    if get_engine.cache_info().currsize:
        await get_engine().dispose()
