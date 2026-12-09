"""The console's « Run » (TC.32, ADR-095): a step eval launched as a subprocess of the API, the row opened
first so the screen shows it running at once.

**The same command as make.** The runner is the script `make eval*` runs (`kinds.command`), started as
`python /repo/evals/…` with `PYTHONPATH` on the API's code: the API never imports `evals/` (mounted
read-only), it runs it. The runner finds the row through `EVAL_RUN_ID` and writes what it measured there
(`record.py`); its JSON on stdout is not kept (make keeps it as the export; here the row is the record).

**The API owns the row** while its runner works: it opened the row and holds its lock (`store.py`), so a
restart of the API, which ends the runner too, leaves the row `interrupted`. When the runner exits without
having written its end (a crash, a refused health check), the row is written `failed` with the end of its
error output. « Stop » writes `stopped` first, then ends the process: whatever the runner would still have
written is refused (a row is closed once).

**One local job at a time** (`refusal`): a kind that loads the self-hosted server is refused, with the
reason, while another job does (`occupancy.py`, the local evals running). Checked and opened under one lock
in this process, so two clicks cannot both pass. Mistral runs are not limited.
"""

import asyncio
import contextlib
import logging
import os
import sys
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from app.db.models import EvalSource, EvalStatus
from app.evalruns.kinds import BY_ID, Kind, Params, checked, command
from app.evalruns.model import STOPPED, NewRun, RunEnd
from app.evalruns.occupancy import Occupancy
from app.evalruns.store import EvalRunStore

log = logging.getLogger(__name__)

APP_ROOT = (
    Path(__file__).resolve().parents[2]
)  # the directory holding the `app` package (`/app` in the image)
TAIL_LINES = 30  # the end of a runner's error output kept for a failed row
STOP_GRACE_S = 5.0


@dataclass(frozen=True)
class Exit:
    code: int
    tail: str  # the last lines it wrote on stderr


class Child(Protocol):
    async def wait(self) -> Exit: ...
    def terminate(self) -> None: ...


class Spawner(Protocol):
    async def spawn(self, argv: Sequence[str], env: Mapping[str, str]) -> Child:
        """Starts the process; raises `OSError` when it cannot."""
        ...


class Busy(Exception):
    """The self-hosted server is taken: the reasons, as the console shows them."""

    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


async def local_jobs(store: EvalRunStore, occupancy: Occupancy, exclude: int | None = None) -> list[str]:
    """Every job on the self-hosted server now: the local evals running (the dead settled first), then the
    graph runs and bench answers (`occupancy`). `exclude`: a row of the caller's own."""
    await store.settle()
    evals = [
        f"eval {row.kind} #{row.id}"
        for row in await store.running()
        if row.id != exclude and (k := BY_ID.get(row.kind)) is not None and k.loads_local(row.provider)
    ]
    return evals + await occupancy.local_jobs()


def refusal_text(reasons: Sequence[str]) -> str:
    return f"the self-hosted model server is busy ({'; '.join(reasons)}): one local job at a time"


@dataclass(frozen=True)
class Ports:
    """What a launch writes to, asks and starts through, taken from the request (the tests give fakes)."""

    store: EvalRunStore
    occupancy: Occupancy
    spawner: Spawner


@dataclass
class _Job:
    child: Child
    task: asyncio.Task[None] | None = None
    stopped: bool = False


@dataclass
class EvalLauncher:
    """The runs this API process launched and still watches."""

    repo: Path
    app_root: Path = APP_ROOT
    _jobs: dict[int, _Job] = field(default_factory=dict)
    _gate: asyncio.Lock = field(default_factory=asyncio.Lock)

    def watching(self, run_id: int) -> bool:
        return run_id in self._jobs

    def argv(self, kind: Kind, params: Params) -> list[str]:
        script, *args = command(kind, params)
        return [sys.executable, str(self.repo / script), *args]

    def env(self, run_id: int) -> dict[str, str]:
        return {**os.environ, "PYTHONPATH": str(self.app_root), "EVAL_RUN_ID": str(run_id)}

    async def launch(self, kind: Kind, params: Params, ports: Ports) -> int:
        """Checks the parameters (`kinds.Refused`) and the server (`Busy`), opens the row, starts the
        runner; returns the row's id. The row is closed `failed` when the process cannot start."""
        params = checked(kind, params)
        async with self._gate:
            if kind.loads_local(params.provider) and (
                reasons := await local_jobs(ports.store, ports.occupancy)
            ):
                raise Busy(reasons)
            new = NewRun(
                kind=kind.id, provider=params.provider, params=params.recorded(), source=EvalSource.CONSOLE
            )
            run_id = await ports.store.open(new)
        try:
            child = await ports.spawner.spawn(self.argv(kind, params), self.env(run_id))
        except OSError as e:
            await ports.store.close(run_id, RunEnd.failed(f"the runner could not start: {e}"))
            raise
        job = _Job(child)
        self._jobs[run_id] = job
        job.task = asyncio.create_task(
            self._watch(run_id, job, ports.store), name=f"eval {kind.id} #{run_id}"
        )
        return run_id

    async def stop(self, run_id: int, store: EvalRunStore) -> bool:
        """Writes the row `stopped`, then ends its runner; False when this process is not running it."""
        job = self._jobs.get(run_id)
        if job is None or job.stopped:
            return False
        job.stopped = True
        await store.close(run_id, RunEnd.failed(STOPPED, EvalStatus.STOPPED))
        job.child.terminate()
        return True

    async def _watch(self, run_id: int, job: _Job, store: EvalRunStore) -> None:
        """Waits for the runner, then closes the row if the runner did not (`close` writes a running row
        only), and drops the lock."""
        try:
            done = await job.child.wait()
            if not job.stopped:
                said = f": {done.tail}" if done.tail else ""
                why = (
                    f"the runner exited with code {done.code}{said}"
                    if done.code
                    else f"the runner ended without recording its result{said}"
                )
                await store.close(run_id, RunEnd.failed(why))
        except Exception:  # the database: logged; the row reads `interrupted` once the lock is dropped
            log.exception("eval run #%s: closing its row failed", run_id)
        finally:
            await store.release(run_id)
            self._jobs.pop(run_id, None)

    async def idle(self) -> None:
        """Waits until every runner launched here has ended (the tests)."""
        while tasks := [j.task for j in self._jobs.values() if j.task is not None]:
            await asyncio.gather(*tasks, return_exceptions=True)


# ── The real processes ──────────────────────────────────────────────────────────────────────────────


class _Process:
    def __init__(self, process: asyncio.subprocess.Process) -> None:
        self._process = process
        self._tail: deque[str] = deque(maxlen=TAIL_LINES)
        self._reader = asyncio.create_task(self._read())

    async def _read(self) -> None:
        stream = self._process.stderr
        if stream is None:
            return
        async for line in stream:
            self._tail.append(line.decode("utf-8", "replace").rstrip())

    async def wait(self) -> Exit:
        code = await self._process.wait()
        with contextlib.suppress(Exception):
            await self._reader
        return Exit(code, "\n".join(t for t in self._tail if t))

    def terminate(self) -> None:
        with contextlib.suppress(ProcessLookupError):
            self._process.terminate()
        asyncio.get_running_loop().call_later(STOP_GRACE_S, self._kill)

    def _kill(self) -> None:
        if self._process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                self._process.kill()


class SubprocessSpawner:
    """The runner as a child of the API: its JSON (stdout) is dropped, its progress (stderr) read for the
    end a failed row keeps."""

    async def spawn(self, argv: Sequence[str], env: Mapping[str, str]) -> Child:
        process = await asyncio.create_subprocess_exec(
            *argv, env=dict(env), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
        )
        return _Process(process)
