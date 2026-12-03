"""LLM provider endpoints: health of every provider and the runtime switch used by the Réglages screen."""

from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.llm import CloudRedactionRequired, LLMRouter, ProviderName

router = APIRouter(tags=["llm"])


@lru_cache
def get_llm_router() -> LLMRouter:
    """One router per process: the active provider is process state, switched at runtime (no restart)."""
    return LLMRouter()


Router = Annotated[LLMRouter, Depends(get_llm_router)]


class ActiveProvider(BaseModel):
    provider: ProviderName


@router.get("/health/llm")
async def llm_health(llm: Router) -> dict[str, Any]:
    """Reachability of each provider (`GET /models`, no customer text), the active one, replay recordings."""
    return await llm.health()


@router.put("/llm/active")
async def set_active_provider(body: ActiveProvider, llm: Router) -> dict[str, str]:
    try:
        llm.set_active(body.provider)
    except CloudRedactionRequired as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return {"active": llm.active}
