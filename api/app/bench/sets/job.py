"""The set being written, one at a time in this API process: its steps' progress, as the console polls it."""

import asyncio
import time
from datetime import UTC, datetime
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel

from app.bench.sets.generate import STEPS, GenSettings, Step


class StepView(BaseModel):
    node: Step
    status: Literal["waiting", "running", "done", "skipped"]
    done: int = 0
    total: int = 0
    seconds: float = 0.0  # from the step's start to its last report


class JobView(BaseModel):
    running: bool
    set: str | None  # the set this run writes (or wrote)
    settings: dict[str, Any] | None  # as the target's settings dump
    started_at: datetime | None
    seconds: float | None
    steps: list[StepView]
    error: str | None


class SetJob:
    """The set being written (or the last one), as the console polls it. Also its `Progress`."""

    def __init__(self) -> None:
        self.task: asyncio.Task[Any] | None = None
        self.set: str | None = None
        self.settings: GenSettings | None = None
        self.started_at: datetime | None = None
        self.error: str | None = None
        self.steps: dict[Step, StepView] = {}
        self._t0 = 0.0
        self._t1: float | None = None
        self._started: dict[Step, float] = {}

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def begin(self, set_id: str, settings: GenSettings) -> None:
        self.set, self.settings, self.error = set_id, settings, None
        self.started_at = datetime.now(UTC)
        self._t0, self._t1 = time.perf_counter(), None
        self.steps = {s: StepView(node=s, status="waiting") for s in STEPS}
        self._started = {}

    def step(self, node: Step, done: int, total: int) -> None:
        view = self.steps[node]
        first = self._started.setdefault(node, time.perf_counter())
        view.seconds = round(time.perf_counter() - first, 1)
        view.status, view.done, view.total = ("done" if done >= total else "running"), done, total

    def end(self, error: str | None) -> None:
        self.error, self._t1 = error, time.perf_counter()

    def view(self) -> JobView:
        seconds = None
        if self.started_at is not None:
            seconds = round((self._t1 or time.perf_counter()) - self._t0, 1)
        return JobView(
            running=self.busy,
            set=self.set,
            settings=None if self.settings is None else self.settings.model_dump(mode="json"),
            started_at=self.started_at,
            seconds=seconds,
            steps=list(self.steps.values()) or [StepView(node=s, status="waiting") for s in STEPS],
            error=self.error,
        )


@lru_cache
def get_set_job() -> SetJob:
    return SetJob()
