"""The LLM call log (TC.4): every model call of a graph run, as sent and as answered, kept in Postgres.

A LangChain callback handler, passed in the run's config next to the step recorder (`recorder.py`). The
graphs and the LLM router stay untouched: the chat model itself reports each call (checked with a probe and
in `tests/runtime/test_calls.py`):
- `on_chat_model_start`: the exact messages the provider receives, i.e. after `LLMClient` redaction when the
  provider is a cloud one (hard rule 12): the log shows what left the machine, not what the code meant to
  send; the node comes from LangGraph's metadata, even though the router passes no config;
- `on_llm_end` / `on_llm_error`: the raw answer (or the error) and the token usage.

Calls are numbered (`seq`) by a `CallNumbers` the run shares with its live trace (`call_numbers.py`), so the
console opens a trace line's call by the same number (TC.10). Each call is written as soon as it ends, so a
long run's calls appear while it runs (live progress, TT.8) and a crash keeps what was done. The instructions
(system message) are stored once per distinct text, by SHA-256: a 273-call run keeps one copy of its ~6 KB
prompt.

Writing is best-effort: LangChain logs and swallows a handler's exception (`raise_error` stays False), so a
failed write never fails the product's run. Local only: nothing here is sent anywhere.
"""

import hashlib
import json
import time
from collections.abc import Callable, Sequence
from typing import Any, Protocol
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.messages import BaseMessage
from langchain_core.outputs import LLMResult
from pydantic import BaseModel
from sqlalchemy import insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.llm import tokens_of
from app.db.models import LlmCall, LlmSystemPrompt
from app.runtime.call_numbers import CallNumbers

MAX_ERROR_CHARS = 2000


class CallRecord(BaseModel):
    """One call, ready to store. `system` travels with the record; the store keeps it once by `system_sha`."""

    seq: int
    node: str
    model: str | None
    system: str | None
    system_sha: str | None
    messages: list[dict[str, str]]  # [{role, content}], the system message excluded
    response: str | None
    error: str | None
    input_tokens: int | None
    output_tokens: int | None
    seconds: float


class CallSink(Protocol):
    async def save(self, run_id: int, call: CallRecord) -> None: ...


def _text(content: Any) -> str:
    """A message's content as text: a string as is, anything else (multimodal parts) as JSON."""
    return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def message_text(message: BaseMessage) -> str:
    """A message as the log shows it: its content, then the tool calls it makes (the chat assistant's turns
    are tool calls with no text), as JSON. A tool's answer (`tool` role) is its content."""
    text = _text(message.content)
    calls = getattr(message, "tool_calls", None)
    if not calls:
        return text
    made = json.dumps(
        [{"name": c["name"], "args": c["args"], "id": c.get("id")} for c in calls], ensure_ascii=False
    )
    return f"{text}\n[tool_calls] {made}" if text else f"[tool_calls] {made}"


def split_messages(messages: Sequence[BaseMessage]) -> tuple[str | None, list[dict[str, str]]]:
    """The system text (joined if several) and the other messages as `{role, content}`."""
    system = [_text(m.content) for m in messages if m.type == "system"]
    rest = [{"role": m.type, "content": message_text(m)} for m in messages if m.type != "system"]
    return ("\n\n".join(system) if system else None), rest


class CallLog(AsyncCallbackHandler):
    """Writes every chat-model call of one run to `sink`, in call order. One instance per run."""

    run_inline = True  # awaited in the run's own task: calls are numbered in the order they start

    def __init__(
        self,
        run_id: int,
        sink: CallSink,
        clock: Callable[[], float] = time.perf_counter,
        numbers: CallNumbers | None = None,
    ) -> None:
        """`numbers`: the run's call numbering, shared with its live trace (a call log alone has its own)."""
        super().__init__()
        self._run_id = run_id
        self._sink = sink
        self._clock = clock
        self._numbers = numbers if numbers is not None else CallNumbers()
        self._open: dict[UUID, dict[str, Any]] = {}  # LangChain run id → the call's start

    async def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: list[list[BaseMessage]],
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        meta = metadata or {}
        system, rest = split_messages(messages[0] if messages else [])
        self._open[run_id] = {
            "seq": self._numbers.of(run_id),
            "node": str(meta.get("langgraph_node") or "?"),
            "model": meta.get("ls_model_name"),
            "system": system,
            "system_sha": sha(system) if system is not None else None,
            "messages": rest,
            "started": self._clock(),
        }

    async def _close(self, run_id: UUID, **outcome: Any) -> None:
        if (call := self._open.pop(run_id, None)) is None:
            return
        started = call.pop("started")
        record = CallRecord(**call, **outcome, seconds=round(self._clock() - started, 3))
        await self._sink.save(self._run_id, record)

    async def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        generation = response.generations[0][0] if response.generations and response.generations[0] else None
        message = getattr(generation, "message", None)
        tokens = tokens_of(message)
        await self._close(
            run_id,
            response=message_text(message)
            if message is not None
            else (generation.text if generation else ""),
            error=None,
            input_tokens=None if tokens is None else tokens["input_tokens"],
            output_tokens=None if tokens is None else tokens["output_tokens"],
        )

    async def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._close(
            run_id,
            response=None,
            error=f"{type(error).__name__}: {error}"[:MAX_ERROR_CHARS],
            input_tokens=None,
            output_tokens=None,
        )


class SqlCallSink:
    """One short transaction per call: the system text if new (`ON CONFLICT DO NOTHING`), then the call."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def save(self, run_id: int, call: CallRecord) -> None:
        async with self._sessions() as session, session.begin():
            if call.system is not None and call.system_sha is not None:
                await session.execute(
                    pg_insert(LlmSystemPrompt)
                    .values(sha=call.system_sha, text=call.system)
                    .on_conflict_do_nothing(index_elements=["sha"])
                )
            await session.execute(
                insert(LlmCall).values(run_id=run_id, **call.model_dump(exclude={"system"}))
            )
