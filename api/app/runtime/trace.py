"""Live trace of a graph run (TT.8, served by `/runs/{id}/trace`, T4.5): what the run does, as it does it.

Two parts, both in-process:
- `TraceHub`: per run, the ordered list of events so far and a condition to wait on. A subscriber first
  gets everything already published (a late console tab catches up), then each new event, until `done`.
  Only the last `KEEP_RUNS` runs are kept: this is a live view, the `run` table is the record.
- `TraceHandler`: a LangChain callback handler, passed in the run's config next to the step recorder and the
  call log. It publishes `node_start`, `node_end` (with the node's duration and `counts`) and `llm_call`.

An `llm_call` event (TC.10, the console's live run view) carries `node`, `seconds`, `ok`, and:
- `seq`: the call's number in the call log, so the console opens its prompt and answer from a log line. The
  handler does not ask the call log: both read one `CallNumbers` the run creates (`call_numbers.py`), so each
  works alone and they cannot disagree;
- `model`: the model's name as LangChain reports it (`ls_model_name`), None when the chat model gives none;
- `input_tokens`, `output_tokens`: the provider's usage report for that call, None when it sent none or the
  call failed;
- `retry`: the call is the retry of a refused structured answer, read from the attempt number the LLM layer
  puts in the call's metadata (`core/llm.py`, `ATTEMPT`); a call made outside `structured` is not a retry.

`counts` summarises what a node returned as numbers only: an int as is, a list or dict by its length
(`load_unread_feedback` → `{"pending": 273}`, each `embed_feedback` → `{"extracted": 25}`), so the console
can show "read 25/273" without the graph knowing about the console. No text, ever: no customer words, no
prompt, no model answer go through the trace (those are in the call log, TC.4, read on demand).

A run started from `make analysis` runs in another process: it has no live trace here, only its `run` row.
"""

import asyncio
import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.outputs import LLMResult

from app.core.llm import ATTEMPT, Tokens, tokens_of
from app.runtime.call_numbers import CallNumbers

KEEP_RUNS = 20
Event = dict[str, Any]


def counts(output: Any) -> dict[str, int]:
    """A node's output reduced to numbers: ints kept, collections by length, everything else dropped."""
    if not isinstance(output, Mapping):
        return {}
    result: dict[str, int] = {}
    for key, value in output.items():
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            result[str(key)] = value
        elif isinstance(value, list | tuple | dict | set):
            result[str(key)] = len(value)
    return result


def reported_tokens(response: LLMResult) -> Tokens | None:
    """The usage the provider reported for a call: its first answer's `usage_metadata` (one per call)."""
    generations = response.generations
    generation = generations[0][0] if generations and generations[0] else None
    return tokens_of(getattr(generation, "message", None))


def is_retry(metadata: Mapping[str, Any]) -> bool:
    """The call is the second attempt of a structured call (`core/llm.py` numbers them in the metadata)."""
    attempt = metadata.get(ATTEMPT)
    return isinstance(attempt, int) and attempt > 1


@dataclass(frozen=True)
class _OpenCall:
    """What is known of a model call when it starts: numbers and identifiers only."""

    seq: int
    node: str
    model: str | None
    retry: bool
    started: float


class _RunTrace:
    def __init__(self, started: float) -> None:
        self.started = started
        self.events: list[Event] = []
        self.done = False
        self.changed = asyncio.Condition()


class TraceHub:
    """In-memory event lists per run id, for one API process."""

    def __init__(self, keep: int = KEEP_RUNS, clock: Callable[[], float] = time.perf_counter) -> None:
        self._runs: OrderedDict[int, _RunTrace] = OrderedDict()
        self._keep = keep
        self._clock = clock

    def open(self, run_id: int) -> None:
        self._runs[run_id] = _RunTrace(started=self._clock())
        while len(self._runs) > self._keep:
            self._runs.popitem(last=False)

    def is_live(self, run_id: int) -> bool:
        return run_id in self._runs

    async def publish(self, run_id: int, event: Event, *, last: bool = False) -> None:
        """Appends the event stamped with `at`, seconds since the run opened (one clock for every event)."""
        if (trace := self._runs.get(run_id)) is None or trace.done:
            return
        async with trace.changed:
            trace.events.append({"at": round(self._clock() - trace.started, 3), **event})
            trace.done = last
            trace.changed.notify_all()

    async def subscribe(self, run_id: int) -> AsyncIterator[Event]:
        """Every event of the run from the first, then live, until the last one. Unknown run: nothing."""
        if (trace := self._runs.get(run_id)) is None:
            return
        sent = 0

        def ready(seen: int) -> Callable[[], bool]:
            return lambda: len(trace.events) > seen or trace.done

        while True:
            async with trace.changed:
                await trace.changed.wait_for(ready(sent))
                pending, finished = trace.events[sent:], trace.done
            for event in pending:
                yield event
            sent += len(pending)
            if finished and sent == len(trace.events):
                return


class TraceHandler(AsyncCallbackHandler):
    """Publishes one run's node and model-call events to the hub."""

    run_inline = True  # awaited in the run's task: events keep the order things happened in

    def __init__(
        self,
        run_id: int,
        hub: TraceHub,
        clock: Callable[[], float] = time.perf_counter,
        numbers: CallNumbers | None = None,
    ) -> None:
        """`numbers`: the run's call numbering, shared with its call log: `seq` names one call in both."""
        super().__init__()
        self._run_id = run_id
        self._hub = hub
        self._clock = clock
        self._numbers = numbers if numbers is not None else CallNumbers()
        self._nodes: dict[UUID, tuple[str, float]] = {}
        self._calls: dict[UUID, _OpenCall] = {}

    async def _publish(self, event: Event) -> None:
        await self._hub.publish(self._run_id, event)

    async def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: Any,
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        node = (metadata or {}).get("langgraph_node")
        if node is not None and kwargs.get("name") == node:  # the node itself, not a chain inside it
            self._nodes[run_id] = (node, self._clock())
            await self._publish({"type": "node_start", "node": node})

    async def _node_end(self, run_id: UUID, output: Any, error: BaseException | None) -> None:
        if (opened := self._nodes.pop(run_id, None)) is None:
            return
        node, started = opened
        event: Event = {"type": "node_end", "node": node, "seconds": round(self._clock() - started, 3)}
        if error is None:
            event["counts"] = counts(output)
        else:
            event["error"] = type(error).__name__
        await self._publish(event)

    async def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
        await self._node_end(run_id, outputs, None)

    async def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._node_end(run_id, None, error)

    async def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: Any,
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        meta = metadata or {}
        model = meta.get("ls_model_name")
        self._calls[run_id] = _OpenCall(
            seq=self._numbers.of(run_id),
            node=str(meta.get("langgraph_node") or "?"),
            model=model if isinstance(model, str) else None,
            retry=is_retry(meta),
            started=self._clock(),
        )

    async def _call_end(self, run_id: UUID, tokens: Tokens | None, *, ok: bool) -> None:
        if (call := self._calls.pop(run_id, None)) is None:
            return
        await self._publish(
            {
                "type": "llm_call",
                "seq": call.seq,
                "node": call.node,
                "model": call.model,
                "seconds": round(self._clock() - call.started, 3),
                "ok": ok,
                "retry": call.retry,
                "input_tokens": None if tokens is None else tokens["input_tokens"],
                "output_tokens": None if tokens is None else tokens["output_tokens"],
            }
        )

    async def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        await self._call_end(run_id, reported_tokens(response), ok=True)

    async def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._call_end(run_id, None, ok=False)
