"""The `run` row every graph run opens and closes, stamped by the database clock.

A run's `started_at` / `finished_at` are a log of what happened: when the run really started and how
long it really took. The console reads them (run durations), so does `make demo-reset` (is a run still
in progress, did one start since the bake), and so does the Priorisation screen (when the ranking was
scored). So they come from Postgres's `now()`, the real clock, never from `DEMO_NOW`. The demo clock
(`app/core/clock.py`, ADR-022) is for what the product computes from time: the feedback windows, the
spikes, the archive's day. Stamped with it, every run read 0 s and the same instant, and demo-reset
could take a run in progress for a crashed one.

The graphs' stores (ingest, analyze, prioritize, stories) delegate here: the rule lives in one place.
"""

from typing import Any

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Run


async def start_run(
    sessions: async_sessionmaker[AsyncSession],
    graph: str,
    provider: str | None = None,
    model: str | None = None,
    stats: dict[str, Any] | None = None,
) -> int:
    """Open a run row (`started_at` is the column's `now()` default) and return its id. `stats`: what is
    known from the start (an assistant turn's thread), replaced by the run's stats when it finishes."""
    async with sessions() as session, session.begin():
        run = Run(graph=graph, provider=provider, model=model, stats=stats or {})
        session.add(run)
        await session.flush()
        return run.id


async def finish_run(sessions: async_sessionmaker[AsyncSession], run_id: int, stats: dict[str, Any]) -> None:
    """Close a run row with its stats, at the database's `now()`."""
    async with sessions() as session, session.begin():
        await session.execute(finish_statement(run_id, stats))


def finish_statement(run_id: int, stats: dict[str, Any]) -> Any:
    return update(Run).where(Run.id == run_id).values(finished_at=func.now(), stats=stats)
