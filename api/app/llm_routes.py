"""LLM provider endpoints: provider health, the runtime switch (Réglages), and the console playground."""

import json
import time
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field, model_validator

from app.core.llm import CloudRedactionRequired, LLMError, LLMRouter, ModelProvider, ProviderName

router = APIRouter(tags=["llm"])

# Bounds that keep one playground request proportionate for the shared Mac mini.
MAX_TURNS = 40
MAX_TURN_CHARS = 8000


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
