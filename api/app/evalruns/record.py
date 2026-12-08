"""How a step-eval runner records its run (TC.32, ADR-095): through this module, straight to the database, no
HTTP. The runner wraps its work in `recorded(...)`, hands its JSON body to `keep`, and goes on printing it.

    async with recorded("prioritization.assess", provider="local", model=model, prompts=[...]) as run:
        ...
        run.keep(body)  # read by `kept.py`: summary, per-case results, usage

**Two doors, one row.** Launched by the console, the runner finds its row in `EVAL_RUN_ID` (the API opened it
and holds its lock): it writes what it runs on, then its end. Launched by make, it opens its own row
(`source: make`), holding the lock itself; make passes `EVAL_EXPORT` (the file it keeps the JSON in, so
`make eval-import` never loads it twice) and `EVAL_REVISION` (the code's git revision: the container has no
git). Under make the rule of one local job at a time is checked here, as the console checks it: refused, the
runner says why and exits 1 before any call.

**The end.** The kept body read as done (or failed, when the runner stopped early: its partial numbers are
kept with the reason); `fail(reason)` for a runner that ends with nothing to measure (a provider down);
Ctrl-C reads as stopped; an exception as failed, re-raised. A database out of reach never stops an eval: the
runner says so on stderr and runs unrecorded (its JSON kept by make can be imported later).
"""

import asyncio
import contextlib
import os
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from sqlalchemy.exc import SQLAlchemyError

from app.core.llm import ModelProvider
from app.db.models import EvalSource, EvalStatus
from app.evalruns.kept import Unreadable, read_kept
from app.evalruns.kinds import kind_of
from app.evalruns.launcher import Busy, local_jobs, refusal_text
from app.evalruns.model import NewRun, RunEnd, Started
from app.evalruns.occupancy import Occupancy
from app.evalruns.store import EvalRunStore

RUN_ID, EXPORT, REVISION = "EVAL_RUN_ID", "EVAL_EXPORT", "EVAL_REVISION"
UNREACHABLE = (OSError, SQLAlchemyError)


def say(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


@dataclass
class Recording:
    """The run being recorded; `run_id` None: unrecorded (the database out of reach)."""

    kind: str
    run_id: int | None
    body: Mapping[str, Any] | None = None
    failure: str | None = None

    def keep(self, body: Mapping[str, Any]) -> None:
        self.body = body

    def fail(self, reason: str) -> None:
        self.failure = reason

    def end(self) -> RunEnd:
        """What the row says when the runner's work returned."""
        if self.body is None:
            return RunEnd.failed(self.failure or "the runner ended with nothing to measure")
        try:
            kept = read_kept(self.kind, self.body)
        except Unreadable as e:
            return RunEnd.failed(f"the runner's JSON could not be read: {e}")
        return RunEnd(
            status=EvalStatus.FAILED if kept.error else EvalStatus.DONE,
            summary=kept.summary,
            results=kept.results,
            usage=kept.usage,
            error=kept.error,
            model=kept.model,
            prompts=list(kept.prompts),
        )


def _stores() -> tuple[EvalRunStore, Occupancy]:  # pragma: no cover - the database: the live runners
    from app.db.session import get_sessionmaker
    from app.evalruns.occupancy import SqlOccupancy
    from app.evalruns.store import SqlEvalRunStore

    return SqlEvalRunStore(get_sessionmaker()), SqlOccupancy(get_sessionmaker())


async def begin(
    kind_id: str,
    *,
    provider: ModelProvider | None,
    model: str | None,
    prompts: Sequence[str],
    params: Mapping[str, Any],
    store: EvalRunStore,
    occupancy: Occupancy,
    env: Mapping[str, str],
) -> Recording:
    """The row this run writes to: the console's (attached), or a new one (make), after the local rule."""
    kind = kind_of(kind_id)
    started = Started(model=model, prompts=list(prompts), revision=env.get(REVISION) or None)
    if (given := env.get(RUN_ID)) is not None:
        run_id = int(given)
        if not await store.attach(run_id, started):
            say(f"eval run #{run_id} is no longer running (stopped): its result will not be recorded")
        return Recording(kind_id, run_id)
    if kind.loads_local(provider) and (reasons := await local_jobs(store, occupancy)):
        raise Busy(reasons)
    new = NewRun(
        kind=kind_id,
        provider=provider,
        model=model,
        prompts=list(prompts),
        params=dict(params),
        source=EvalSource.MAKE,
        revision=started.revision,
        export=env.get(EXPORT) or None,
    )
    return Recording(kind_id, await store.open(new))


@asynccontextmanager
async def recorded(
    kind_id: str,
    *,
    provider: ModelProvider | None = None,
    model: str | None = None,
    prompts: Sequence[str] = (),
    params: Mapping[str, Any] | None = None,
    store: EvalRunStore | None = None,
    occupancy: Occupancy | None = None,
    env: Mapping[str, str] | None = None,
) -> AsyncIterator[Recording]:
    """The run recorded from start to end (see the module); `Busy` when the local rule refuses it."""
    if store is None or occupancy is None:
        store, occupancy = _stores()
    env = os.environ if env is None else env
    try:
        recording = await begin(
            kind_id,
            provider=provider,
            model=model,
            prompts=prompts,
            params=params or {},
            store=store,
            occupancy=occupancy,
            env=env,
        )
    except UNREACHABLE as e:
        say(f"not recorded: the database is out of reach ({type(e).__name__}); the JSON is still printed")
        recording = Recording(kind_id, None)
    try:
        yield recording
    except (KeyboardInterrupt, asyncio.CancelledError):
        await _close(
            store, recording, RunEnd.failed("stopped (interrupted by its terminal)", EvalStatus.STOPPED)
        )
        raise
    except Exception as e:
        await _close(store, recording, RunEnd.failed(f"{type(e).__name__}: {e}"))
        raise
    await _close(store, recording, recording.end())


async def _close(store: EvalRunStore, recording: Recording, end: RunEnd) -> None:
    if recording.run_id is None:
        return
    try:
        if not await store.close(recording.run_id, end):
            say(f"eval run #{recording.run_id} was already closed (stopped): this end is not recorded")
    except UNREACHABLE as e:
        say(f"eval run #{recording.run_id}: its end could not be recorded ({type(e).__name__}: {e})")


def run_main(main: Callable[[], Awaitable[int]]) -> int:
    """A runner's entry point: its exit code, or 1 with the reason when the local rule refuses the run."""

    async def guarded() -> int:
        try:
            return await main()
        except Busy as e:
            say(f"eval refused: {refusal_text(e.reasons)}. No call was made.")
            return 1
        finally:
            await _dispose()

    return asyncio.run(guarded())


async def _dispose() -> None:
    """The shared engine closed before the loop ends (a runner that never touched it: nothing to do)."""
    from app.db.session import dispose_engine

    with contextlib.suppress(*UNREACHABLE):  # closing a broken pool
        await dispose_engine()
