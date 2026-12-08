"""LLM provider endpoints: provider health and the replay switch (the demo fallback). The console's playground
was dropped (2026-12-08, ADR-077): the question workbench is where models are tried.

Which provider a graph uses is chosen per graph in the console (`console_models.py`, ADR-062); the PO's choice
for the chat travels with each message (`assistant_routes.py`). The one switch left here is replay: global, it
overrides every graph."""

import logging
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.activity.log import ActivityLog, get_activity_log, record_quietly
from app.core.llm import LLMRouter, ModelChoice
from app.domain.activity import NewEvent
from app.model_assignments import live_router

router = APIRouter(tags=["llm"])
log = logging.getLogger(__name__)

CHAT_GRAPH = "assistant"  # René's chat: its console default is what the app shows until the PO chooses


@lru_cache
def get_llm_router() -> LLMRouter:
    """One router per process: its clients (one gate per provider) and the replay switch are process state."""
    return live_router()


Router = Annotated[LLMRouter, Depends(get_llm_router)]


class ReplaySwitch(BaseModel):
    on: bool


@router.get("/health/llm")
async def llm_health(llm: Router) -> dict[str, Any]:
    """Reachability of each provider (`GET /models`, no customer text), its default and allowed models, and
    whether it can be chosen; the environment default, the replay switch, and `chat_default` /
    `chat_default_model`: the chat's provider and model until the PO chooses (the console's choice for
    `assistant`, else the default)."""
    try:
        chat = await llm.console_choice(CHAT_GRAPH)
    except Exception:  # the database is down: the providers' health still answers (the checks say why)
        log.warning("health/llm: the console's model choices could not be read", exc_info=True)
        chat = ModelChoice(llm.default, llm.configs[llm.default].model)
    return {**await llm.health(), "chat_default": chat.provider, "chat_default_model": chat.model}


@router.put("/llm/replay")
async def set_replay(
    body: ReplaySwitch, llm: Router, activity: Annotated[ActivityLog, Depends(get_activity_log)]
) -> dict[str, Any]:
    """The demo fallback (Réglages, the console): on, every graph answers from recordings; a run already
    started keeps its provider. Recorded as `settings.changed` when it really switches; quietly: the switch is
    the demo's way out when something is down, the database included (ADR-064)."""
    switched = body.on != llm.replaying
    llm.set_replay(body.on)
    if switched:
        event = NewEvent("settings.changed", "po", data={"setting": "replay", "on": body.on})
        await record_quietly(activity, event)
    return {"replay": llm.replaying, "active": llm.active}
