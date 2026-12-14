"""« Verify this model » (ADR-121): three steps on a fixed, invented prompt, never customer text.

1. **tool_call**: the model is asked a question only a tool answers, with one tool bound; it must call it, by
   name, with arguments that validate.
2. **tool_loop**: the tool's result goes back to the model, tools still bound; it must answer in words, with
   the result, and call nothing more (the chat's two-round loop).
3. **json_schema**: a structured answer (`with_structured_output`, json_schema, the client's one retry), its
   fields read by code.

Each step runs through the provider's own client (`core.llm.LLMClient`): its gate, its masking when the
provider is third-party, its quirks. A step that fails says why in one line (a provider's error text is
scrubbed of the key by the client); the steps after a failed tool call still run when they can. The result
is stored on the model with its date (`store.record_verification`); the console shows each step's reply.

A step the provider refused for want of capacity (`ProviderLimit` of kind `busy`: Google's 503 « high
demand », rev 3) is tried once more after `BUSY_WAIT_S`, and its detail says so: a busy service says nothing
of the model. Any other failure (a 400, a 429 quota, an invalid answer) is the step's result at once.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel, ValidationError

from app.core.llm.calls import ToolSpec
from app.core.llm.client import LLMClient
from app.core.llm.errors import LLMError, ProviderLimit
from app.kit.llm.catalog import ProbeStep, StepResult, Verification

HARBOUR = "Port Vellane"  # invented: no real place, no customer, no person
HIGH_TIDE = "06:42"
REPLY_CHARS = 300
BUSY_WAIT_S = 5.0  # before the one retry of a step the provider was too busy to answer

Sleep = Callable[[float], Awaitable[None]]


class TideArgs(BaseModel):
    harbour: str


class TideAnswer(BaseModel):
    harbour: str
    high_tide: str  # HH:MM


TIDE_TOOL = ToolSpec("tide_time", "The time of the next high tide at a harbour, as HH:MM.", TideArgs)
SYSTEM = SystemMessage(
    "You are being checked on an invented example. Use the tools you are given when a question needs them, "
    "and answer briefly."
)
ASK = HumanMessage(f"When is the next high tide at {HARBOUR}? Use the tide_time tool.")
STRUCTURED = [
    SYSTEM,
    HumanMessage(
        f"The next high tide at {HARBOUR} is at {HIGH_TIDE}. Give the harbour and the time of the high tide."
    ),
]


def _short(text: object) -> str:
    return str(text)[:REPLY_CHARS]


def _busy(e: LLMError) -> bool:
    return isinstance(e, ProviderLimit) and e.kind == "busy"


async def _timed(
    name: ProbeStep,
    step: Callable[[], Awaitable[tuple[bool, str, str]]],
    sleep: Sleep = asyncio.sleep,
    wait: float = BUSY_WAIT_S,
) -> StepResult:
    """One step, timed; tried once more after `wait` when the provider was busy (and only then)."""
    t0 = time.monotonic()
    retried = f"the provider was busy, retried once after {wait:g} s"
    try:
        passed, detail, reply = await step()
    except LLMError as e:
        if not _busy(e):
            passed, detail, reply = False, _short(e), ""
        else:
            await sleep(wait)
            try:
                passed, detail, reply = await step()
                detail = f"{detail} ({retried})"
            except LLMError as again:
                half = REPLY_CHARS // 2
                detail = f"{retried}: first {str(e)[:half]}; again {str(again)[:half]}"
                passed, reply = False, ""
    return StepResult(name, passed, detail, reply, round(time.monotonic() - t0, 2))


async def probe(
    client: LLMClient,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    sleep: Sleep = asyncio.sleep,
    busy_wait: float = BUSY_WAIT_S,
) -> Verification:
    """The three steps on `client`'s provider and model. `sleep` and `busy_wait`: the pause before a busy
    step's one retry (a test passes a fake)."""
    history: list[BaseMessage] = [SYSTEM, ASK]

    async def tool_call() -> tuple[bool, str, str]:
        turn = await client.tool_turn(history, [TIDE_TOOL])
        calls = [c for c in turn.message.tool_calls if c["name"] == TIDE_TOOL.name]
        reply = _short(
            json.dumps(turn.message.tool_calls, ensure_ascii=False)
            if turn.message.tool_calls
            else turn.message.content
        )
        if not calls:
            return False, "no call to tide_time", reply
        try:
            args = TideArgs.model_validate(calls[0]["args"])
        except ValidationError as e:
            return False, f"its arguments do not validate: {_short(e)}", reply
        if "vellane" not in args.harbour.lower():
            return False, f"it asked for another harbour: {args.harbour!r}", reply
        history.extend(
            [
                turn.message,
                ToolMessage(json.dumps({"high_tide": HIGH_TIDE}), tool_call_id=calls[0]["id"] or "probe-1"),
            ]
        )
        return True, "called tide_time with valid arguments", reply

    async def tool_loop() -> tuple[bool, str, str]:
        if len(history) < 4:
            return False, "skipped: the tool call failed, there is no result to give back", ""
        turn = await client.tool_turn(history, [TIDE_TOOL])
        reply = _short(turn.message.content)
        if turn.message.tool_calls:
            return False, "it called a tool again instead of answering", reply
        if HIGH_TIDE not in str(turn.message.content):
            return False, f"its answer does not give the tool's result ({HIGH_TIDE})", reply
        return True, "answered with the tool's result", reply

    async def json_schema() -> tuple[bool, str, str]:
        result = await client.structured(TideAnswer, STRUCTURED)
        reply = _short(result.value.model_dump_json())
        if HIGH_TIDE not in result.value.high_tide:
            return False, f"high_tide is {result.value.high_tide!r}, not {HIGH_TIDE}", reply
        attempts = "first attempt" if result.attempts == 1 else "after its one retry"
        return True, f"valid JSON, {attempts}", reply

    steps = (
        await _timed("tool_call", tool_call, sleep, busy_wait),
        await _timed("tool_loop", tool_loop, sleep, busy_wait),
        await _timed("json_schema", json_schema, sleep, busy_wait),
    )
    return Verification(at=now(), steps=steps)
