"""PO Copilot API entry point.

T0.2 stub: liveness and an SSE probe that proves streaming passes through Traefik unbuffered.
T0.4 grows `/health` into real dependency checks (db, storage, mailpit, plane, LM Studio, Mistral).
"""

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse

from app import __version__
from app.console import router as console_router
from app.llm_routes import router as llm_router
from app.storage_routes import router as storage_router
from app.system import router as system_router
from app.webhooks import router as webhooks_router

app = FastAPI(title="PO Copilot API", version=__version__)
app.include_router(webhooks_router)
app.include_router(llm_router)
app.include_router(storage_router)
app.include_router(system_router)
app.include_router(console_router)

# Headers that keep proxies (Traefik, browsers) from buffering or caching an event stream.
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@app.get("/health")
async def health() -> dict[str, str]:
    """Liveness of the API process itself."""
    return {"status": "ok", "service": "copilot-api", "version": app.version}


async def _ticks(count: int, interval: float) -> AsyncIterator[str]:
    for i in range(1, count + 1):
        payload = {"tick": i, "of": count, "at": datetime.now(UTC).isoformat(timespec="milliseconds")}
        yield f"event: tick\ndata: {json.dumps(payload)}\n\n"
        if i < count:
            await asyncio.sleep(interval)
    yield "event: done\ndata: {}\n\n"


@app.get("/debug/sse")
async def debug_sse(
    ticks: Annotated[int, Query(ge=1, le=20)] = 5,
    interval: Annotated[float, Query(ge=0.0, le=5.0)] = 1.0,
) -> StreamingResponse:
    """Emit `ticks` server-sent events, `interval` seconds apart, then a `done` event."""
    return StreamingResponse(_ticks(ticks, interval), media_type="text/event-stream", headers=SSE_HEADERS)
