"""One provider's client: structured calls with one retry, tool turns and streams, behind a concurrency gate;
a cloud one masks PII.

Every call the product makes is structured (hard rule 2): `with_structured_output(method="json_schema")`, one
retry that feeds the validation error back, then `LLMOutputError`. The caller's optional `check` (code
validation against its inputs) shares that retry, and so does a schema miss the provider's SDK raises from
its own parse (a pydantic `ValidationError`, before LangChain's `include_raw` could catch it). A transport
failure raises `LLMUnavailable` at once: no hidden client retries, the caller or the PO switches provider.
The one exception to structured output is `stream`: free text read by a person, parsed by no code.

The chat assistant (T8.1, ADR-045) adds two calls, both behind the same gate and redaction:
- `tool_turn`: the model picks one of the assistant's tools (native tool calling, `bind_tools`). Its text, if
  any, is never shown: only the tool call is used, and the caller validates its arguments with Pydantic.
  LM Studio ignores `tool_choice="required"` (chat probe, 2026-12-04), so none is sent. The model's quirks at
  the `answer` stage (ADR-121, `quirks/registry.py`) repair the whole answer; the tool calls they add (calls
  the model wrote as text) are counted on the turn (`ToolTurn.recovered`) and logged by tool name, never with
  their arguments. The client asks the registry for that stage and names no quirk.
- `stream_structured`: the assistant's answer, a json_schema call like `structured`, streamed: it yields the
  answer parsed so far (`Partial`) as the JSON arrives, `Retry` when an attempt is refused, then `Final`.

PII masking (hard rule 12, ADR-058). A cloud client holds a `Masker`; each call (its retry included) gets one
`Masking`, so a value keeps one placeholder across the whole payload. Out: every message's text, tool results
and tool-call arguments, and the retry's error text. Back, restored before any code reads them: a structured
answer (before the caller's `check`), the tool calls of a tool turn (before the tool runs), each streamed
snapshot (`Partial`, a placeholder cut in the middle held back) and the free text. A lexicon that cannot be
read fails the call before anything is sent (`LLMUnavailable`). The generator's canon guard (ADR-050) is the
other kind of redactor: a one-way gate (`redactor`), applied to the messages only.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncGenerator, AsyncIterator, Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.utils.json import parse_partial_json
from pydantic import ValidationError

from app.core.llm.adapters import chat_model
from app.core.llm.calls import (
    RETRY_PROMPT,
    Check,
    Final,
    Masker,
    Partial,
    Redactor,
    Retry,
    StreamEvent,
    Structured,
    T,
    Tokens,
    ToolSpec,
    ToolTurn,
    attempt_config,
    response_format,
    tokens_of,
    total_tokens,
)
from app.core.llm.config import DEFAULT_SAMPLING, ProviderConfig, Sampling
from app.core.llm.errors import (
    CloudRedactionRequired,
    LLMOutputError,
    LLMUnavailable,
    ProviderLimit,
    scrubbed,
)
from app.core.llm.limits import classify, provider_message
from app.core.llm.quirks import answer_stage
from app.core.redaction import NO_MASKING, Masking, StreamRestorer, restore_value

log = logging.getLogger(__name__)


def _redact_values(value: Any, redactor: Redactor) -> Any:
    """Every string inside tool-call arguments, redacted; the structure kept."""
    if isinstance(value, str):
        return redactor(value)
    if isinstance(value, dict):
        return {k: _redact_values(v, redactor) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_values(v, redactor) for v in value]
    return value


def needs_redactor(config: ProviderConfig, redactor: Redactor | None, masker: Masker | None = None) -> bool:
    """Hard rule 12, in one place: a cloud provider gets no client without a redactor: the PII masker (René,
    TT.1) or a one-way gate (the generator's canon guard, ADR-050)."""
    return config.cloud and redactor is None and masker is None


def _restored_turn(message: AIMessage, masking: Masking) -> AIMessage:
    """A tool turn's answer with its text and tool-call arguments restored, so the tool runs on real values.
    The provider's raw copy of the calls (`additional_kwargs`, with placeholders) is dropped."""
    if not masking.active:
        return message
    kept = {k: v for k, v in message.additional_kwargs.items() if k != "tool_calls"}
    update: dict[str, Any] = {"additional_kwargs": kept}
    if isinstance(message.content, str):
        update["content"] = masking.restore(message.content)
    if message.tool_calls:
        update["tool_calls"] = [
            {**call, "args": restore_value(masking, call["args"])} for call in message.tool_calls
        ]
    return message.model_copy(update=update)


class LLMClient:
    """One provider: structured calls with one retry, behind a concurrency gate. A cloud one masks PII."""

    def __init__(
        self,
        config: ProviderConfig,
        model: BaseChatModel | None = None,
        *,
        redactor: Redactor | None = None,
        masker: Masker | None = None,
        gate: asyncio.Semaphore | None = None,
        sampling: Sampling = DEFAULT_SAMPLING,
    ) -> None:
        """`masker`: René's PII pseudonymisation (two-way). `redactor`: a one-way gate on each message (the
        generator's canon guard). A cloud provider needs one of them (hard rule 12). `gate`: the provider's
        concurrency gate, shared by its clients of other models (the router's); default: this client's own.
        `sampling`: the model's temperature and output cap, when built here (a given model keeps its own)."""
        if needs_redactor(config, redactor, masker):
            raise CloudRedactionRequired(f"{config.name}: cloud calls need PII redaction (hard rule 12)")
        self.config = config
        self._model = model
        self._redactor = redactor
        self._masker = masker
        self._gate = asyncio.Semaphore(config.concurrency) if gate is None else gate
        self._sampling = sampling

    @property
    def model(self) -> BaseChatModel:
        if self._model is None:
            self._model = chat_model(
                self.config, temperature=self._sampling.temperature, max_tokens=self._sampling.max_tokens
            )
        return self._model

    @property
    def busy(self) -> bool:
        """Every slot of the gate is taken: a call now would wait (the chat says it is queued)."""
        return self._gate.locked()

    async def _masking(self) -> Masking:
        """This call's masking; the local provider's changes nothing. No lexicon, no call (fail closed)."""
        if self._masker is None:
            return NO_MASKING
        try:
            return await self._masker.begin()
        except Exception as e:  # the database or a file unreadable: never send unmasked text
            raise LLMUnavailable(
                f"{self.config.name}: the PII lexicon could not be read, nothing was sent: "
                f"{type(e).__name__}: {str(e)[:200]}"
            ) from e

    def _redact(self, message: BaseMessage, masking: Masking = NO_MASKING) -> BaseMessage:
        """String content and tool-call arguments go through the gate, then the masking (hard rule 12). The
        provider's raw copy of the tool calls (`additional_kwargs`) is dropped, so only the redacted one can
        be sent."""
        gate = self._redactor
        if gate is None and not masking.active:
            return message

        def out(text: str) -> str:
            return masking.redact(gate(text) if gate is not None else text)

        update: dict[str, Any] = {}
        if isinstance(message.content, str):
            update["content"] = out(message.content)
        if isinstance(message, AIMessage) and message.tool_calls:
            update["tool_calls"] = [
                {**call, "args": _redact_values(call["args"], out)} for call in message.tool_calls
            ]
            update["additional_kwargs"] = {
                k: v for k, v in message.additional_kwargs.items() if k != "tool_calls"
            }
        return message.model_copy(update=update) if update else message

    def outgoing(self, messages: Sequence[BaseMessage]) -> list[BaseMessage]:
        """The messages as `structured` sends them, through this client's one-way gate (`redactor`): what the
        generator's preview shows (ADR-109), built by the call's own redaction. A client with a PII masker has
        no fixed answer (its placeholders are drawn per call): it refuses."""
        if self._masker is not None:
            raise ValueError(f"{self.config.name}: a masked client's messages change per call")
        return [self._redact(m) for m in messages]

    def _unavailable(self, e: Exception) -> LLMUnavailable:
        """The provider's failure as `LLMUnavailable`, its text cut and scrubbed of the provider's key (a 401
        quotes part of it). The provider's own `error.message` is added when the SDK kept it in the body only
        (Google's list-wrapped errors: « Error code: 400 » alone otherwise). A 429 is a `ProviderLimit`
        (`limits.classify`), the same text, its kind and wait read before the text is cut. When the text
        held a piece of the key, the provider's own exception is not chained: a traceback logged later would
        print it."""
        raw = str(e)
        said = provider_message(e)
        if said is not None and said not in raw:
            raw = f"{raw} - {said}"
        text = scrubbed(raw, self.config.api_key)
        message = f"{self.config.name}: {type(e).__name__}: {text[:300]}"
        limit = classify(e)
        error = (
            LLMUnavailable(message)
            if limit is None
            else ProviderLimit(
                message,
                provider=self.config.name,
                model=self.config.model,
                kind=limit.kind,
                retry_after=limit.retry_after,
                label=self.config.label,
            )
        )
        error.__cause__ = e if text == raw else None
        error.__suppress_context__ = text != raw
        return error

    async def structured(
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> Structured[T]:
        """`check` is the caller's code-side validation against its own inputs (a quote must be in the text):
        it returns the value, possibly normalised, or raises `ValueError`. A failed check is an invalid
        output like a schema error: it spends the same single retry, with its message fed back. Under masking
        the answer is restored before `check` reads it, and the error fed back is redacted."""
        masking = await self._masking()
        history = [self._redact(m, masking) for m in messages]
        bound = self.model.with_structured_output(schema, method="json_schema", include_raw=True)
        error = ""
        t0 = time.monotonic()
        async with self._gate:
            for attempt in (1, 2):
                try:
                    out: Any = await bound.ainvoke(history, attempt_config(attempt))
                except ValidationError as e:  # the OpenAI SDK parses the schema itself: an invalid output
                    out = {"parsed": None, "parsing_error": e}
                except Exception as e:  # network, timeout, HTTP status: provider-specific types, one meaning
                    raise self._unavailable(e)  # noqa: B904 (chained or not by `_unavailable`)
                parsed = out.get("parsed") if isinstance(out, dict) else None
                if isinstance(parsed, schema):
                    restored = restore_value(masking, parsed)
                    try:
                        value = restored if check is None else check(restored)
                    except ValueError as e:  # pydantic's ValidationError is a ValueError too
                        error = str(e)[:500]
                    else:
                        tokens = tokens_of(out.get("raw"))
                        return Structured(
                            value=value,
                            provider=self.config.name,
                            model=self.config.model,
                            attempts=attempt,
                            seconds=time.monotonic() - t0,
                            input_tokens=None if tokens is None else tokens["input_tokens"],
                            output_tokens=None if tokens is None else tokens["output_tokens"],
                        )
                else:
                    error = (
                        str(out.get("parsing_error") if isinstance(out, dict) else out)[:500]
                        or "empty output"
                    )
                history = [*history, HumanMessage(RETRY_PROMPT.format(error=masking.redact(error)))]
        raise LLMOutputError(f"{self.config.name}: invalid structured output after one retry: {error}")

    async def stream(self, messages: Sequence[BaseMessage]) -> AsyncIterator[str]:
        """Free text, piece by piece, behind the same gate and redaction as structured calls (console). A
        placeholder split across pieces is held back until it closes."""
        masking = await self._masking()
        history = [self._redact(m, masking) for m in messages]
        restorer = StreamRestorer(masking)
        async with self._gate:
            try:
                async for chunk in self.model.astream(history):
                    if isinstance(chunk.content, str) and (text := restorer.feed(chunk.content)):
                        yield text
                if rest := restorer.close():
                    yield rest
            except Exception as e:  # network, timeout, HTTP status: provider-specific types, one meaning
                raise self._unavailable(e)  # noqa: B904 (chained or not by `_unavailable`)

    async def tool_turn(self, messages: Sequence[BaseMessage], tools: Sequence[ToolSpec]) -> ToolTurn:
        """One model turn with the tools bound: the answer may hold tool calls (validated by the caller),
        their arguments restored (after a recovery, so a recovered call's placeholders are restored too)."""
        masking = await self._masking()
        history = [self._redact(m, masking) for m in messages]
        bound = self.model.bind_tools([t.schema() for t in tools])
        t0 = time.monotonic()
        async with self._gate:
            try:
                out = await bound.ainvoke(history)
            except Exception as e:  # network, timeout, HTTP status: provider-specific types, one meaning
                raise self._unavailable(e)  # noqa: B904 (chained or not by `_unavailable`)
        if not isinstance(out, AIMessage):
            raise LLMOutputError(f"{self.config.name}: a tool turn answered {type(out).__name__}")
        message, recovered = self._repaired(out, tools)
        return ToolTurn(
            message=_restored_turn(message, masking),
            provider=self.config.name,
            model=self.config.model,
            seconds=time.monotonic() - t0,
            tokens=tokens_of(out),
            recovered=recovered,
        )

    def _repaired(self, message: AIMessage, tools: Sequence[ToolSpec]) -> tuple[AIMessage, int]:
        """The answer after the model's `answer` quirks (ADR-121), when it has any, and how many tool calls
        they added. One INFO line per added call, by tool name: its arguments may hold customer words."""
        stage = answer_stage(self.config.quirks)
        repaired = None if stage is None else stage.repair(message, {t.name for t in tools})
        if repaired is None:
            return message, 0
        had = {call["id"] for call in message.tool_calls}
        added = [call for call in repaired.tool_calls if call["id"] not in had]
        for call in added:
            log.info(
                "%s/%s: a tool call written as text recovered: %s",
                self.config.name,
                self.config.model,
                call["name"],
            )
        return repaired, len(added)

    async def stream_structured(
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> AsyncGenerator[StreamEvent[T]]:
        """`structured`, streamed: `Partial` as the JSON grows, `Retry` when the first attempt is refused
        (its error fed back, as `structured` does), then `Final`; `LLMOutputError` after a refused retry.
        An attempt's tokens are those of the chunks that report usage (the last one, in practice).
        Consumers close the iterator (`contextlib.aclosing`), so a stopped stream frees the gate at once.
        Under masking each snapshot is restored, a placeholder still being written held back."""
        masking = await self._masking()
        history = [self._redact(m, masking) for m in messages]
        bound = self.model.bind(response_format=response_format(schema))
        error = ""
        t0 = time.monotonic()
        async with self._gate:
            for attempt in (1, 2):
                text = ""
                last: dict[str, Any] | None = None
                reported: list[Tokens] = []
                try:
                    async for chunk in bound.astream(history, attempt_config(attempt)):
                        if (tokens := tokens_of(chunk)) is not None:
                            reported.append(tokens)
                        if not (isinstance(chunk.content, str) and chunk.content):
                            continue
                        text += chunk.content
                        try:
                            partial = parse_partial_json(text)
                        except ValueError:  # not an object yet (leading whitespace, a cut escape)
                            continue
                        if not isinstance(partial, dict):
                            continue
                        shown = restore_value(masking, partial, partial=True)
                        if shown != last:
                            last = shown
                            yield Partial(shown)
                except Exception as e:  # network, timeout, HTTP status: provider-specific types, one meaning
                    raise self._unavailable(e)  # noqa: B904 (chained or not by `_unavailable`)
                spent = total_tokens(reported)
                try:
                    parsed = restore_value(masking, schema.model_validate_json(text))
                    value = parsed if check is None else check(parsed)
                except ValueError as e:  # pydantic's ValidationError is a ValueError too
                    error = str(e)[:500] or "empty output"
                    if attempt == 1:
                        yield Retry(error, spent)
                    history = [*history, HumanMessage(RETRY_PROMPT.format(error=masking.redact(error)))]
                    continue
                yield Final(
                    Structured(
                        value=value,
                        provider=self.config.name,
                        model=self.config.model,
                        attempts=attempt,
                        seconds=time.monotonic() - t0,
                        input_tokens=None if spent is None else spent["input_tokens"],
                        output_tokens=None if spent is None else spent["output_tokens"],
                    )
                )
                return
        raise LLMOutputError(f"{self.config.name}: invalid structured output after one retry: {error}")
