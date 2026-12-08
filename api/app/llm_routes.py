"""LLM provider endpoints: provider health, the replay switch (the demo fallback), and the console playground.

Which provider a graph uses is chosen per graph in the console (`console_models.py`, ADR-062); the PO's choice
for the chat travels with each message (`assistant_routes.py`). The one switch left here is replay: global, it
overrides every graph."""

import json
import logging
import time
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field, model_validator

from app.activity.log import ActivityLog, get_activity_log, record_quietly
from app.core.llm import LLMError, LLMRouter, ModelChoice, ModelProvider
from app.domain.activity import NewEvent
from app.model_assignments import live_router

router = APIRouter(tags=["llm"])
log = logging.getLogger(__name__)

# Bounds that keep one playground request proportionate for the shared Mac mini.
MAX_TURNS = 40
MAX_TURN_CHARS = 8000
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


# ── Playground (TC.2): talk to the active model from the developer console ──────────────────────────


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_TURN_CHARS)


class PlaygroundRequest(BaseModel):
    system: str = Field("", max_length=MAX_TURN_CHARS)
    messages: list[ChatTurn] = Field(min_length=1, max_length=MAX_TURNS)

    @model_validator(mode="after")
    def _ends_with_the_user(self) -> "PlaygroundRequest":
        if self.messages[-1].role != "user":
            raise ValueError("the last message must be the user's")
        return self

    def history(self) -> list[BaseMessage]:
        turns: list[BaseMessage] = [
            HumanMessage(t.content) if t.role == "user" else AIMessage(t.content) for t in self.messages
        ]
        return [SystemMessage(self.system), *turns] if self.system.strip() else turns


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/llm/playground")
async def playground(body: PlaygroundRequest, llm: Router) -> StreamingResponse:
    """Server-sent events: `token` {text}…, then `done` {provider, model, first_token_ms, seconds, chars}
    or `error` {detail}. 409 before any token when the active provider cannot chat (replay, locked cloud)."""
    try:
        pieces = llm.stream(body.history())
    except LLMError as e:  # replay, or a cloud provider locked until PII redaction (TT.1)
        raise HTTPException(status_code=409, detail=str(e)) from e
    provider = cast(ModelProvider, llm.active)  # not replay: `stream` refused it
    model = llm.configs[provider].model

    async def events() -> AsyncIterator[str]:
        started = time.monotonic()
        first_token_ms: int | None = None
        chars = 0
        try:
            async for text in pieces:
                if first_token_ms is None:
                    first_token_ms = round((time.monotonic() - started) * 1000)
                chars += len(text)
                yield _event("token", {"text": text})
        except LLMError as e:
            yield _event("error", {"detail": str(e)})
            return
        yield _event(
            "done",
            {
                "provider": provider,
                "model": model,
                "first_token_ms": first_token_ms,
                "seconds": round(time.monotonic() - started, 2),
                "chars": chars,
            },
        )

    # no-cache + no buffering: each token reaches the browser as it is produced, through Traefik
    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)
