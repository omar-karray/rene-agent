"""René API entry point.

Routers per concern (health, LLM, storage, system, console + graphs & runs + seed, webhooks, ingest, analysis,
prioritize, stories, catalog, triage, feedback, insights, assistant),
plus an SSE probe that proves streaming passes through Traefik unbuffered (T0.2).
"""

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import StreamingResponse

from app import __version__
from app.analysis_routes import router as analysis_router
from app.assistant_routes import router as assistant_router
from app.backlog_routes import router as backlog_router
from app.catalog_routes import router as catalog_router
from app.console import router as console_router
from app.console_graphs import router as console_graphs_router
from app.console_prompts import router as console_prompts_router
from app.console_seed import router as console_seed_router
from app.core import brand
from app.db.session import dispose_engine
from app.feed_routes import router as feed_router
from app.feedback_routes import router as feedback_router
from app.health import router as health_router
from app.home_routes import router as home_router
from app.ingest_routes import router as ingest_router
from app.insights_routes import router as insights_router
from app.llm_routes import router as llm_router
from app.prioritize_routes import router as prioritize_router
from app.simulate_routes import router as simulate_router
from app.storage_routes import router as storage_router
from app.stories_routes import close_stories_runtime
from app.stories_routes import router as stories_router
from app.strategy_routes import router as strategy_router
from app.system import router as system_router
from app.triage_routes import router as triage_router
from app.webhooks import router as webhooks_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_stories_runtime()  # the stories checkpointer's pool, if a story request opened it
    await dispose_engine()  # the engine is built on first use (app/db/session.py); close its pool


app = FastAPI(title=f"{brand.NAME} API", version=__version__, lifespan=lifespan)
app.include_router(health_router)
app.include_router(webhooks_router)
app.include_router(llm_router)
app.include_router(storage_router)
app.include_router(system_router)
app.include_router(analysis_router)
app.include_router(console_router)
app.include_router(console_graphs_router)
app.include_router(console_prompts_router)
app.include_router(console_seed_router)
app.include_router(ingest_router)
app.include_router(simulate_router)
app.include_router(prioritize_router)
app.include_router(stories_router)
app.include_router(catalog_router)
app.include_router(triage_router)
app.include_router(feedback_router)
app.include_router(insights_router)
app.include_router(assistant_router)
app.include_router(home_router)
app.include_router(strategy_router)
app.include_router(feed_router)
app.include_router(backlog_router)

# Headers that keep proxies (Traefik, browsers) from buffering or caching an event stream.
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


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
