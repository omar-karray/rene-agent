"""Developer console, "Load seed" (TC.6): `make seed` from the console's runner, as a background run.

- `POST /console/seed/run` loads the frozen Cadenza dataset into our `account` table, storage, Mailpit and
  Plane: the same targets, in the same order and by the same code as `make seed` (`app/seed/load.py`,
  `seed_target`), so it is idempotent like it (what is already there is kept). It answers 202 with the run id
  at once and seeds in the background through a `GraphRunner`, like the graph runs: a first seed creates
  about two hundred Plane items under Plane's rate limit, minutes that no request should wait.
  One seed at a time (409). Refused too (409) while an ingest runs, and ingest refuses to start while a seed
  runs: it would read half-filled channels.
- `GET /console/seed/run`: the last seed this API process started and whether it still runs (`RunStatus`),
  so a console reloaded mid-seed follows it again.

The run is recorded like the graphs' runs, as graph `seed` without a model: a `run` row whose stats hold the
report and one step per target (the console's runs table reads them), and a live trace at
`GET /runs/{id}/trace` with one node per target: `node_start`, `node_end` with `counts` {created, kept} (and
the error's type when the target failed), then `done` with the report. A target that cannot be reached is
reported in its entry and the others still run, as `make seed` does; the run still ends `done`. Anything else
(a bug) ends the trace with `error` and is recorded in the run row.

Storage is the API's active backend (`platform.storage.get_storage`), the one ingest reads; `make seed` builds
its own from the settings. The route writes to the PO's tools: the console asks before calling it.
"""

import asyncio
import time
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.settings import Settings, get_settings
from app.core.storage import Storage
from app.db import runs
from app.db.session import get_sessionmaker
from app.platform.storage import StorageDep
from app.runtime.graph_runs import (
    GraphRunner,
    OnStarted,
    RunStatus,
    Started,
    get_ingest_runner,
    get_seed_runner,
    get_trace_hub,
)
from app.runtime.trace import TraceHub
from app.seed.load import SEED_ERRORS, TARGETS, Dataset, Outcome, Target, seed_target

router = APIRouter(prefix="/console", tags=["console"])

RUN_NAME = "seed"  # the `run` row's graph, and the trace's


# ── Report ──────────────────────────────────────────────────────────────────────────────────────────


class SeedCount(BaseModel):
    """One line of `make seed`: what a target created and what was already there."""

    what: str  # "accounts", "storage", "mailpit", "plane backlog", "plane intake", "plane comments"
    created: int
    kept: int


class TargetReport(BaseModel):
    target: Target
    counts: list[SeedCount]  # empty when the target failed
    created: int
    kept: int
    seconds: float
    error: str | None = None  # "PlaneError: …": the target could not be reached

    @classmethod
    def of(cls, target: Target, outcomes: list[Outcome], seconds: float) -> "TargetReport":
        counts = [SeedCount(what=o.target, created=o.created, kept=o.kept) for o in outcomes]
        return cls(
            target=target,
            counts=counts,
            created=sum(c.created for c in counts),
            kept=sum(c.kept for c in counts),
            seconds=seconds,
        )

    @classmethod
    def failed(cls, target: Target, error: Exception, seconds: float) -> "TargetReport":
        detail = f"{type(error).__name__}: {error}"[:500]
        return cls(target=target, counts=[], created=0, kept=0, seconds=seconds, error=detail)


class SeedReport(BaseModel):
    """The `done` event's report; the run row keeps the same numbers (without `run_id`)."""

    run_id: int
    targets: list[TargetReport]  # in seeding order
    created: int
    kept: int
    failed: list[Target]
    seconds: float


def _steps(targets: list[TargetReport]) -> list[dict[str, object]]:
    """One step per target, in the step recorder's shape (`runtime/recorder.py`): the runs table reads it."""
    return [
        {
            "node": t.target,
            "runs": 1,
            "seconds": t.seconds,
            "llm_calls": 0,
            "errors": int(t.error is not None),
        }
        for t in targets
    ]


# ── Dependencies (the tests override them with fakes) ──────────────────────────────────────────────


class Seeder(Protocol):
    async def seed(self, target: Target) -> list[Outcome]:
        """Seeds one target; raises one of `SEED_ERRORS` when it cannot be reached."""
        ...


class LiveSeeder:
    """`make seed`'s code on the API's storage. The dataset is read and dated once, at the first target."""

    def __init__(self, settings: Settings, storage: Storage) -> None:
        self._settings = settings
        self._storage = storage
        self._dataset: Dataset | None = None

    async def seed(self, target: Target) -> list[Outcome]:
        if self._dataset is None:
            self._dataset = await asyncio.to_thread(Dataset.load, self._settings)  # a file read
        return await seed_target(target, self._settings, self._dataset, self._storage)


class RunLog(Protocol):
    async def start(self, graph: str) -> int: ...
    async def finish(self, run_id: int, stats: dict[str, Any]) -> None: ...


class SqlRunLog:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def start(self, graph: str) -> int:
        return await runs.start_run(self._sessions, graph)

    async def finish(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)


def get_seeder(storage: StorageDep, settings: Annotated[Settings, Depends(get_settings)]) -> Seeder:
    return LiveSeeder(settings, storage)


def get_run_log() -> RunLog:
    return SqlRunLog(get_sessionmaker())


# ── The run ─────────────────────────────────────────────────────────────────────────────────────────


async def run_seed(seeder: Seeder, log: RunLog, hub: TraceHub, on_started: OnStarted) -> SeedReport:
    """Every target in `make seed`'s order, recorded in the `run` table and published live."""
    run_id = await log.start(RUN_NAME)
    hub.open(run_id)
    await hub.publish(run_id, {"type": "run", "run_id": run_id, "graph": RUN_NAME})
    on_started(run_id)
    started = time.perf_counter()
    done: list[TargetReport] = []
    try:
        for target in TARGETS:
            done.append(await _seed_one(seeder, hub, run_id, target))
    except Exception as e:  # a bug, not an unreachable target: the follower is told first, then the row
        error = f"{type(e).__name__}: {e}"[:500]
        await hub.publish(run_id, {"type": "error", "detail": error}, last=True)
        await log.finish(run_id, {"error": error, "steps": _steps(done)})
        raise
    report = SeedReport(
        run_id=run_id,
        targets=done,
        created=sum(t.created for t in done),
        kept=sum(t.kept for t in done),
        failed=[t.target for t in done if t.error is not None],
        seconds=round(time.perf_counter() - started, 2),
    )
    await log.finish(run_id, report.model_dump(mode="json", exclude={"run_id"}) | {"steps": _steps(done)})
    await hub.publish(run_id, {"type": "done", "report": report.model_dump(mode="json")}, last=True)
    return report


async def _seed_one(seeder: Seeder, hub: TraceHub, run_id: int, target: Target) -> TargetReport:
    await hub.publish(run_id, {"type": "node_start", "node": target})
    started = time.perf_counter()
    try:
        outcomes = await seeder.seed(target)
    except SEED_ERRORS as e:
        report = TargetReport.failed(target, e, round(time.perf_counter() - started, 2))
    else:
        report = TargetReport.of(target, outcomes, round(time.perf_counter() - started, 2))
    # The trace holds names and numbers only (`runtime/trace.py`): the error's type, its text is
    # in the report.
    end: dict[str, object] = {
        "type": "node_end",
        "node": target,
        "seconds": report.seconds,
        "counts": {"created": report.created, "kept": report.kept},
    }
    if report.error is not None:
        end["error"] = report.error.split(":", 1)[0]
    await hub.publish(run_id, end)
    return report


# ── Routes ──────────────────────────────────────────────────────────────────────────────────────────


@router.post("/seed/run", status_code=202)
async def seed_run(
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: Annotated[GraphRunner, Depends(get_seed_runner)],
    ingest: Annotated[GraphRunner, Depends(get_ingest_runner)],
    seeder: Annotated[Seeder, Depends(get_seeder)],
    log: Annotated[RunLog, Depends(get_run_log)],
) -> Started:
    """Starts loading the seed; follow it at `GET /runs/{run_id}/trace`, whose `done` event holds the report
    per target. Idempotent: a re-run creates 0."""
    if runner.busy:
        raise HTTPException(status_code=409, detail="the seed is already loading")
    if ingest.busy:
        raise HTTPException(status_code=409, detail="an ingest is running: load the seed once it is done")
    return Started(run_id=await runner.launch(lambda on_started: run_seed(seeder, log, hub, on_started)))


@router.get("/seed/run")
async def seed_status(runner: Annotated[GraphRunner, Depends(get_seed_runner)]) -> RunStatus:
    """The last seed this API process started and whether it still runs (like `GET /ingest/run`)."""
    return runner.status()
