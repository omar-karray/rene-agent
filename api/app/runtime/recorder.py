"""What each step of a graph run did (TC.3): time spent and model calls per node, kept in the run's `stats`.

A LangChain callback handler, passed in the run's config (`{"callbacks": [recorder]}`), so the graphs
themselves stay untouched and every graph gets the same record. It relies on two facts of LangGraph,
checked by `tests/runtime/test_recorder.py`:
- a node runs as a chain whose run name is the node's name, with `metadata["langgraph_node"]` set to it
  (other chains inside the node, e.g. a routing function or a structured-output sequence, carry the node in
  their metadata but under another name: they are not counted as node runs);
- a chat-model call made anywhere inside a node carries that node in its metadata, even when the code calls
  the model without passing a config (LangChain propagates the run's config through context variables).
  A retry is a second call: `llm_calls` counts what the model was really asked.

Times are wall-clock per node run, summed when a node runs several times (the `read_feedback` ⇄
`embed_feedback` loop); nodes that run in parallel (the four fetches of ingest) each get their own time.
Nothing about the content is recorded: names, counts and durations only, so the stats never hold customer
text.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.errors import GraphBubbleUp
from pydantic import BaseModel


class StepStats(BaseModel):
    """One node of a run: how many times it ran, how long in total, how many model calls it made."""

    node: str
    runs: int
    seconds: float
    llm_calls: int
    errors: int = 0


@dataclass
class _Step:
    runs: int = 0
    seconds: float = 0.0
    llm_calls: int = 0
    errors: int = 0


class StepRecorder(BaseCallbackHandler):
    """Collects per-node stats during one run. One recorder per run: it is not reset."""

    run_inline = True  # called in the run's own task: no thread hop, and no lock needed

    def __init__(self, clock: Callable[[], float] = time.perf_counter) -> None:
        super().__init__()
        self._clock = clock  # injectable for tests
        self._steps: dict[str, _Step] = {}  # insertion order = the order the run first entered each node
        self._open: dict[UUID, tuple[str, float]] = {}  # node run id → (node, start)

    def _step(self, node: str) -> _Step:
        return self._steps.setdefault(node, _Step())

    def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: Any,
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        node = (metadata or {}).get("langgraph_node")
        if node is not None and kwargs.get("name") == node:
            self._step(node)
            self._open[run_id] = (node, self._clock())

    def _close(self, run_id: UUID, *, error: bool) -> None:
        if (opened := self._open.pop(run_id, None)) is None:
            return
        node, started = opened
        step = self._step(node)
        step.runs += 1
        step.seconds += self._clock() - started
        step.errors += int(error)

    def on_chain_end(self, outputs: Any, *, run_id: UUID, **kwargs: Any) -> None:
        self._close(run_id, error=False)

    def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        # LangGraph pauses a run by raising (interrupt() raises GraphInterrupt, a GraphBubbleUp): the node
        # waits for the PO, it did not fail.
        self._close(run_id, error=not isinstance(error, GraphBubbleUp))

    def on_chat_model_start(
        self,
        serialized: dict[str, Any] | None,
        messages: Sequence[Any],
        *,
        run_id: UUID,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        if (node := (metadata or {}).get("langgraph_node")) is not None:
            self._step(node).llm_calls += 1

    def steps(self) -> list[StepStats]:
        """The nodes in the order the run first entered them, times rounded to the millisecond."""
        return [
            StepStats(
                node=node, runs=s.runs, seconds=round(s.seconds, 3), llm_calls=s.llm_calls, errors=s.errors
            )
            for node, s in self._steps.items()
        ]
