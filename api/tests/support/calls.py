"""Helpers other test files import, first written for `tests/runtime/test_calls.py`."""

from typing import Any, TypedDict

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel, ValidationError

from app.runtime.calls import CallRecord

ENV = {
    "LMSTUDIO_URL": "http://mac-mini.test:1234/v1",
    "LMSTUDIO_MODEL": "gemma-test",
    "LLM_PROVIDER": "local",
}


RULES = "Tu analyses un retour client."


class State(TypedDict, total=False):
    done: bool


class Answer(BaseModel):
    ok: bool


class JsonChatModel(GenericFakeChatModel):
    """Structured output the way ChatOpenAI builds it: the chat model runs, then a parser."""

    def with_structured_output(self, schema: Any, **_: Any) -> Runnable[Any, Any]:  # type: ignore[override]
        def parse(message: BaseMessage) -> dict[str, Any]:
            try:
                parsed = schema.model_validate_json(str(message.content))
            except ValidationError as e:
                return {"raw": message, "parsed": None, "parsing_error": e}
            return {"raw": message, "parsed": parsed, "parsing_error": None}

        return self | RunnableLambda(parse)


class MemorySink:
    def __init__(self, fail: bool = False) -> None:
        self.saved: list[tuple[int, CallRecord]] = []
        self.fail = fail

    async def save(self, run_id: int, call: CallRecord) -> None:
        if self.fail:
            raise RuntimeError("database down")
        self.saved.append((run_id, call))
