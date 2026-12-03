"""Live trace of a graph run (TT.8, served by `/runs/{id}/trace`, T4.5): what the run does, as it does it.

Two parts, both in-process:
- `TraceHub`: per run, the ordered list of events so far and a condition to wait on. A subscriber first
  gets everything already published (a late console tab catches up), then each new event, until `done`.
  Only the last `KEEP_RUNS` runs are kept: this is a live view, the `run` table is the record.
- `TraceHandler`: a LangChain callback handler, passed in the run's config next to the step recorder and the
  call log. It publishes `node_start`, `node_end` (with the node's duration and `counts`) and `llm_call`.

`counts` summarises what a node returned as numbers only: an int as is, a list or dict by its length
(`load_unprocessed` → `{"pending": 273}`, each `embed` → `{"extracted": 25}`), so the console can show
"read 25/273" without the graph knowing about the console. No text, ever: no customer words, no prompt,
no model answer go through the trace (those are in the call log, TC.4, read on demand).

A run started from `make analyze` runs in another process: it has no live trace here, only its `run` row.
"""

import asyncio
import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable, Mapping
from typing import Any
from uuid import UUID

from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.outputs import LLMResult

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

    def __init__(self, run_id: int, hub: TraceHub, clock: Callable[[], float] = time.perf_counter) -> None:
        super().__init__()
        self._run_id = run_id
        self._hub = hub
        self._clock = clock
        self._nodes: dict[UUID, tuple[str, float]] = {}
        self._calls: dict[UUID, tuple[str, float]] = {}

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
        self._calls[run_id] = (str((metadata or {}).get("langgraph_node") or "?"), self._clock())

    async def _call_end(self, run_id: UUID, ok: bool) -> None:
        if (opened := self._calls.pop(run_id, None)) is None:
            return
        node, started = opened
        await self._publish(
            {"type": "llm_call", "node": node, "seconds": round(self._clock() - started, 3), "ok": ok}
        )

    async def on_llm_end(self, response: LLMResult, *, run_id: UUID, **kwargs: Any) -> None:
        await self._call_end(run_id, True)

    async def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        await self._call_end(run_id, False)
