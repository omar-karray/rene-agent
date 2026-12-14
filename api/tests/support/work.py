"""The run work log in memory (ADR-126): a `WorkSink` that keeps every batch, numbered as the table would, for
the writer's tests and the graphs' (`app/runtime/work.py`)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from app.runtime.work import WorkRow


@dataclass
class MemoryWorkSink:
    """Every row written, in order, with its batch: `batches[i]` is the i-th insert."""

    batches: list[list[WorkRow]] = field(default_factory=list)
    down: bool = False

    async def write(self, rows: Sequence[WorkRow]) -> None:
        if self.down:
            raise ConnectionError("postgres is down")
        self.batches.append(list(rows))

    @property
    def rows(self) -> list[WorkRow]:
        return [row for batch in self.batches for row in batch]

    def told(self, *steps: str) -> list[tuple[Any, ...]]:
        """The rows as `(step, kind, id or (id, draft), phase, outcome)`, of these steps (none: all)."""
        return [
            (r.step, r.kind, r.object_id if r.draft is None else (r.object_id, r.draft), r.phase, r.outcome)
            for r in self.rows
            if not steps or r.step in steps
        ]
