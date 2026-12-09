"""Simulator endpoints (TS.4, PLAN D7): the « Injecter un signal » button of Insights.

- `GET /simulate`: whether the simulator is on (`SIMULATE_ENABLED`) and the signals it can play, with what
  each writes (channels, accounts), so the dialog says it before the PO clicks.
- `POST /simulate/inject {signal, count}`: writes the signal's first `count` customer items
  (`app/simulator/simulate.py`): Plane Intake tickets and in-app drops, nothing else. Answers what it wrote
  and what was already there; a second click writes nothing. Then the screen starts `/ingest/run` and
  `/analysis/run` itself, behind its run panel: the agent's pipeline is the same as for any other feedback.

Refused:
- 403 when `SIMULATE_ENABLED=false`;
- 422 for an unknown signal, or a `count` above the signal's size;
- 409 while an ingest, an analysis or a prioritize run goes on (items landing mid-run would be half-read),
  or while another injection is writing;
- 503 when the Plane project is missing (`make seed`), 502 when Plane or storage fails mid-way: nothing
  written is lost, and the next click writes only what is missing.
"""

from collections.abc import Callable
from functools import lru_cache
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.activity.roles import AdminOnly
from app.connectors.plane import PlaneClient, PlaneError
from app.core.clock import now
from app.core.settings import Settings, get_settings
from app.core.storage import StorageError
from app.platform.storage import StorageDep
from app.runtime.graph_runs import GraphRunner, get_analysis_runner, get_ingest_runner, get_prioritize_runner
from app.seed.world import World, load_world
from app.simulator.simulate import (
    MAX_ITEMS,
    InjectReport,
    ProjectMissing,
    Signal,
    check_accounts,
    chosen,
    inject,
    load_signals,
)

router = APIRouter(tags=["simulate"])


class InjectGate:
    """One injection at a time in this API process: two concurrent clicks would both find an item missing."""

    def __init__(self) -> None:
        self.busy = False


@lru_cache
def get_inject_gate() -> InjectGate:
    return InjectGate()


def get_plane_factory(settings: Annotated[Settings, Depends(get_settings)]) -> Callable[[], PlaneClient]:
    """The live client (the tests override this with a recorded Plane)."""
    return lambda: PlaneClient.from_settings(settings)


def get_world(settings: Annotated[Settings, Depends(get_settings)]) -> World:
    return load_world(settings.repo_dir / "seed" / "world")


def get_signals(
    settings: Annotated[Settings, Depends(get_settings)], world: Annotated[World, Depends(get_world)]
) -> dict[str, Signal]:
    """Read on each request: the texts are a file the owner edits, no restart needed."""
    signals = load_signals(settings.repo_dir)
    for signal in signals.values():
        check_accounts(signal, world)
    return signals


SettingsDep = Annotated[Settings, Depends(get_settings)]
WorldDep = Annotated[World, Depends(get_world)]
SignalsDep = Annotated[dict[str, Signal], Depends(get_signals)]


class SignalInfo(BaseModel):
    id: str
    label: str  # French, as the theme the analysis should find
    intake: int  # Plane Intake tickets it writes
    inapp: int  # in-app comments it drops
    accounts: list[str]  # the customer accounts writing, by name


class SimulateStatus(BaseModel):
    enabled: bool
    signals: list[SignalInfo]


class InjectRequest(BaseModel):
    signal: str
    count: int = Field(default=MAX_ITEMS, ge=1, le=MAX_ITEMS)


def _info(signal: Signal, world: World) -> SignalInfo:
    names = {a.id: a.name for a in world.accounts}
    return SignalInfo(
        id=signal.signal,
        label=signal.label,
        intake=sum(i.channel == "intake" for i in signal.items),
        inapp=sum(i.channel == "inapp" for i in signal.items),
        accounts=sorted({names[i.account] for i in signal.items}),
    )


@router.get("/simulate")
async def simulate_status(settings: SettingsDep, world: WorldDep, signals: SignalsDep) -> SimulateStatus:
    return SimulateStatus(
        enabled=settings.simulate_enabled, signals=[_info(s, world) for s in signals.values()]
    )


@router.post("/simulate/inject", dependencies=[AdminOnly])  # writes the simulated world (ADR-107)
async def simulate_inject(
    body: InjectRequest,
    settings: SettingsDep,
    world: WorldDep,
    signals: SignalsDep,
    storage: StorageDep,
    plane: Annotated[Callable[[], PlaneClient], Depends(get_plane_factory)],
    gate: Annotated[InjectGate, Depends(get_inject_gate)],
    ingest: Annotated[GraphRunner, Depends(get_ingest_runner)],
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
) -> InjectReport:
    """Writes the signal's first `count` customer items that are not in place yet; see the module doc."""
    if not settings.simulate_enabled:
        raise HTTPException(status_code=403, detail="the simulator is off (SIMULATE_ENABLED=false)")
    signal = signals.get(body.signal)
    if signal is None:
        raise HTTPException(
            status_code=422, detail=f"unknown signal {body.signal!r}; known: {sorted(signals)}"
        )
    if body.count > len(signal.items):
        raise HTTPException(status_code=422, detail=f"{signal.signal} has {len(signal.items)} items")
    running = [r.graph for r in (ingest, analysis, prioritize) if r.busy]
    if running:
        raise HTTPException(
            status_code=409, detail=f"a run is going on ({', '.join(running)}): inject after it"
        )
    if gate.busy:
        raise HTTPException(status_code=409, detail="an injection is already writing")

    gate.busy = True
    try:
        async with plane() as client:
            return await inject(
                chosen(signal, body.count),
                signal=signal.signal,
                plane=client,
                project_identifier=settings.plane_project,
                storage=storage,
                world=world,
                clock=now(settings),
                tz=ZoneInfo(settings.demo_timezone),
            )
    except ProjectMissing as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except (PlaneError, StorageError) as e:
        raise HTTPException(status_code=502, detail=f"{type(e).__name__}: {e}") from e
    finally:
        gate.busy = False
