"""Helpers other test files import, moved out of `tests/test_llm.py` (TQ pass)."""

import asyncio
from typing import Any, Literal

from langchain_core.messages import BaseMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel


class Verdict(BaseModel):
    kind: Literal["bug", "feature_request"]


class ScriptedModel:
    """Stands in for a chat model: each call returns the next scripted structured output (or raises it)."""

    def __init__(self, outputs: list[Any], delay: float = 0.0) -> None:
        self.outputs = list(outputs)
        self.delay = delay
        self.calls: list[list[BaseMessage]] = []
        self.kwargs: dict[str, Any] = {}
        self.active = 0
        self.max_active = 0

    def with_structured_output(self, schema: type[BaseModel], **kwargs: Any) -> RunnableLambda[Any, Any]:
        self.kwargs = kwargs
        return RunnableLambda(self._call)

    async def _call(self, messages: list[BaseMessage]) -> Any:
        self.calls.append(list(messages))
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(self.delay)
        self.active -= 1
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def ok(kind: str = "bug") -> dict[str, Any]:
    return {"parsed": Verdict.model_validate({"kind": kind}), "parsing_error": None, "raw": None}
