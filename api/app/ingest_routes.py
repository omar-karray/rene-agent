"""Ingest endpoint (T3.2): pull the four feedback channels into the database, on demand."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.settings import Settings, get_settings
from app.graphs.ingest import IngestReport, ingest_context, run_ingest
from app.storage_routes import StorageDep

router = APIRouter(tags=["ingest"])


@router.post("/ingest/run")
async def ingest_run(
    storage: StorageDep, settings: Annotated[Settings, Depends(get_settings)]
) -> IngestReport:
    """Runs the `ingest` graph and returns what it did per channel. Idempotent: a re-run adds 0.

    A source that is down is reported in its channel's `error` (200 all the same): the other channels are
    ingested, and the next run picks up what was missed.
    """
    async with ingest_context(settings, storage) as context:
        return await run_ingest(context)
