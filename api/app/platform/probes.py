"""Read-only probes of the services the agent depends on, shared by `/health` and `/system/overview`.

A probe asks one service for its version and a few counts, and raises on any failure. It never sends customer
text, never writes and never returns a secret. Each caller decides what a failure means and how long to wait:
the console turns it into a red card, `/health` into a `down` check.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx
import psycopg

from app.core.settings import Settings

PgProbe = Callable[[str], Awaitable[dict[str, str]]]


async def timed[T](coro: Awaitable[T], limit_s: float) -> tuple[T, int]:
    """The result and its latency in ms; `TimeoutError` past `limit_s` seconds."""
    t0 = time.monotonic()
    result = await asyncio.wait_for(coro, limit_s)
    return result, round((time.monotonic() - t0) * 1000)


async def probe_postgres(dsn: str) -> dict[str, str]:
    """Server version, pgvector version ("missing" without the extension) and database size."""
    url = dsn.replace("postgresql+psycopg://", "postgresql://", 1)
    async with await psycopg.AsyncConnection.connect(url, connect_timeout=3) as conn:
        cur = await conn.execute(
            "SELECT current_setting('server_version'),"
            " (SELECT extversion FROM pg_extension WHERE extname = 'vector'),"
            " pg_size_pretty(pg_database_size(current_database())), current_database()"
        )
        row = await cur.fetchone()
    if row is None:
        raise RuntimeError("no row")
    return {
        "version": str(row[0]).split(" ")[0],  # "16.16 (Debian 16.16-1.pgdg120+1)" → "16.16"
        "pgvector": str(row[1] or "missing"),
        "size": str(row[2]),
        "db": str(row[3]),
    }


@dataclass(frozen=True)
class MailpitInfo:
    version: str | None
    messages: int
    unread: int
    tagged_plane: int


async def probe_mailpit(client: httpx.AsyncClient, base_url: str) -> MailpitInfo:
    response = await client.get(f"{base_url}/api/v1/info")
    response.raise_for_status()
    info = response.json()
    return MailpitInfo(
        version=info.get("Version"),
        messages=int(info.get("Messages", 0)),
        unread=int(info.get("Unread", 0)),
        tagged_plane=int((info.get("Tags") or {}).get("plane", 0)),
    )


@dataclass(frozen=True)
class PlaneInfo:
    version: str | None
    setup_done: bool
    key_status: int  # HTTP status of an authenticated call: 200 = our API key works
    projects: int | None  # in our workspace; None when the key is refused

    @property
    def key_ok(self) -> bool:
        return self.key_status == 200


async def probe_plane(client: httpx.AsyncClient, settings: Settings) -> PlaneInfo:
    """Instance version and setup state, and whether our API key reads the workspace (three calls at once)."""
    base, key = settings.plane_base_url, {"X-API-Key": settings.plane_api_key.get_secret_value()}
    instance, me, projects = await asyncio.gather(
        client.get(f"{base}/api/instances/"),
        client.get(f"{base}/api/v1/users/me/", headers=key),
        client.get(f"{base}/api/v1/workspaces/{settings.plane_workspace_slug}/projects/", headers=key),
    )
    info = instance.json().get("instance") or {}
    body = projects.json() if projects.status_code == 200 else None
    rows = body.get("results", body) if isinstance(body, dict) else body
    return PlaneInfo(
        version=info.get("current_version"),
        setup_done=bool(info.get("is_setup_done", True)),
        key_status=me.status_code,
        projects=len(rows) if isinstance(rows, list) else None,
    )
