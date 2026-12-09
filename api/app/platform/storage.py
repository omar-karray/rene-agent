"""Object storage endpoints: health of both backends and the runtime switch (same shape as the LLM ones)."""

from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.activity.roles import AdminOnly
from app.core.settings import get_settings
from app.core.storage import BackendName, Storage

router = APIRouter(tags=["storage"])


@lru_cache
def get_storage() -> Storage:
    """One per process: the active backend is process state, switched at runtime (no restart)."""
    return Storage.from_settings(get_settings())


StorageDep = Annotated[Storage, Depends(get_storage)]


class ActiveBackend(BaseModel):
    backend: BackendName


@router.get("/health/storage")
async def storage_health(storage: StorageDep) -> dict[str, Any]:
    """Reachability of each backend (S3 `HeadBucket`, local directory writable) and the active one."""
    return await storage.health()


@router.put("/storage/active", dependencies=[AdminOnly])  # the console's switch (ADR-107)
async def set_active_backend(body: ActiveBackend, storage: StorageDep) -> dict[str, str]:
    storage.set_active(body.backend)
    return {"active": storage.active}
