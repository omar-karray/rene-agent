"""Developer console, the step evals (TC.32, ADR-095): `/console/evals/*`, on the Utilities page.

- `GET /console/evals/kinds`: the catalogue: each kind's measure, cost, parameters, case count and make
  command, with its latest run.
- `GET /console/evals/kinds/{kind}/cases`: its cases, each with its why (read-only).
- `GET /console/evals/local`: the jobs on the self-hosted server now (empty: a local eval may start).
- `POST /console/evals/runs {kind, provider?, repeat?, limit?}` → 202: the row opened `running`, the runner
  started (`launcher.py`). 409 with the reason while the self-hosted server is busy (a local kind only);
  422 for a kind or a parameter it does not take.
- `POST /console/evals/runs/{id}/stop`: writes it `stopped` and ends its runner. 409 for a run this API
  process does not run (a make run: stopped in its terminal; or one already over).
- `GET /console/evals/runs?kind=`: the history, the latest first, with the headline numbers and the cost.
- `GET /console/evals/runs/{id}`: one run, its summary and every case.
- `GET /console/evals/compare?before=&after=`: two runs of one kind side by side, deltas and per-case
  changes. 422 for runs of two kinds.

Every read first writes `interrupted` the rows whose owner is gone (`store.settle`), so a run lost with a
restart never shows as running.
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.core.llm import ModelProvider
from app.core.settings import Settings, get_settings
from app.db.session import get_sessionmaker
from app.evalruns.cases import CaseList, case_list, counts
from app.evalruns.kinds import KINDS, Kind, Limit, Params, Refused, kind_of, make_command
from app.evalruns.launcher import (
    Busy,
    EvalLauncher,
    Ports,
    Spawner,
    SubprocessSpawner,
    local_jobs,
    refusal_text,
)
from app.evalruns.model import Comparison, RunDetail, RunRow, RunSummary, compare, run_detail, run_summary
from app.evalruns.occupancy import Occupancy, SqlOccupancy
from app.evalruns.store import EvalRunStore, SqlEvalRunStore

router = APIRouter(prefix="/console/evals", tags=["console"])


# ── Dependencies (the tests override them) ──────────────────────────────────────────────────────────


def get_eval_store() -> EvalRunStore:
    return SqlEvalRunStore(get_sessionmaker())


def get_occupancy() -> Occupancy:
    return SqlOccupancy(get_sessionmaker())


def get_spawner() -> Spawner:
    return SubprocessSpawner()


def get_repo_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    return settings.repo_dir


@lru_cache
def get_eval_launcher() -> EvalLauncher:
    return EvalLauncher(repo=get_settings().repo_dir)


Store = Annotated[EvalRunStore, Depends(get_eval_store)]
Repo = Annotated[Path, Depends(get_repo_dir)]


# ── The catalogue ───────────────────────────────────────────────────────────────────────────────────


class KindView(BaseModel):
    id: str
    group: str
    title: str
    measures: str
    cost: str
    calls_per_case: float
    providers: list[ModelProvider]  # empty: no chat model
    repeat: bool
    limit: bool
    default_limit: int | None
    cases_file: str | None
    cases: int | None  # None: measured on the live data
    loads_local: bool  # with its local provider (or always, for an embeddings-only kind): the one-job rule
    make: str  # the make line of its default run
    exports: str
    headlines: list[str]
    latest: RunSummary | None


def kind_view(kind: Kind, cases: int | None, latest: RunSummary | None) -> KindView:
    default = Params(provider=kind.providers[0] if kind.providers else None)
    return KindView(
        id=kind.id,
        group=kind.group,
        title=kind.title,
        measures=kind.measures,
        cost=kind.cost,
        calls_per_case=kind.calls_per_case,
        providers=list(kind.providers),
        repeat=kind.repeat,
        limit=kind.limit,
        default_limit=kind.default_limit,
        cases_file=kind.cases_file,
        cases=cases,
        loads_local=kind.loads_local("local" if kind.providers else None),
        make=make_command(kind, default),
        exports=kind.exports,
        headlines=[h.label for h in kind.headlines],
        latest=latest,
    )


@router.get("/kinds")
async def kinds(store: Store, repo: Repo) -> list[KindView]:
    await store.settle()
    latest: dict[str, RunSummary] = {}
    for row in await store.runs(limit=500):
        if row.kind not in latest and (kind := _known(row.kind)) is not None:
            latest[row.kind] = run_summary(kind, row)
    found = counts(KINDS, repo)
    return [kind_view(k, found.get(k.id), latest.get(k.id)) for k in KINDS]


@router.get("/kinds/{kind_id}/cases")
async def cases(kind_id: str, repo: Repo) -> CaseList:
    return case_list(_kind(kind_id), repo)


class LocalJobs(BaseModel):
    jobs: list[str]  # empty: the self-hosted server is free for a local eval
    refusal: str | None


@router.get("/local")
async def local(store: Store, occupancy: Annotated[Occupancy, Depends(get_occupancy)]) -> LocalJobs:
    jobs = await local_jobs(store, occupancy)
    return LocalJobs(jobs=jobs, refusal=refusal_text(jobs) if jobs else None)


# ── Runs ────────────────────────────────────────────────────────────────────────────────────────────


class Launch(BaseModel):
    kind: str
    provider: ModelProvider | None = None
    repeat: int | None = None
    limit: Limit | None = None


@router.post("/runs", status_code=202)
async def launch(
    body: Launch,
    store: Store,
    occupancy: Annotated[Occupancy, Depends(get_occupancy)],
    spawner: Annotated[Spawner, Depends(get_spawner)],
    launcher: Annotated[EvalLauncher, Depends(get_eval_launcher)],
) -> RunSummary:
    kind = _kind(body.kind)
    try:
        params = Params(provider=body.provider, repeat=body.repeat, limit=body.limit)
        run_id = await launcher.launch(kind, params, Ports(store, occupancy, spawner))
    except Refused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Busy as e:
        raise HTTPException(status_code=409, detail=refusal_text(e.reasons)) from e
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"the runner could not start: {e}") from e
    return run_summary(kind, await _row(store, run_id))


@router.post("/runs/{run_id}/stop")
async def stop(
    run_id: int, store: Store, launcher: Annotated[EvalLauncher, Depends(get_eval_launcher)]
) -> RunSummary:
    row = await _row(store, run_id)
    if not await launcher.stop(run_id, store):
        why = (
            "this run is over"
            if row.status != "running"
            else "this run was started by make: stop it in its terminal (Ctrl-C)"
        )
        raise HTTPException(status_code=409, detail=why)
    return run_summary(kind_of(row.kind), await _row(store, run_id))


@router.get("/runs")
async def history(
    store: Store,
    kind: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[RunSummary]:
    if kind is not None:
        _kind(kind)
    await store.settle()
    return [
        run_summary(k, row) for row in await store.runs(kind, limit) if (k := _known(row.kind)) is not None
    ]


@router.get("/runs/{run_id}")
async def run(run_id: int, store: Store) -> RunDetail:
    await store.settle()
    row = await _row(store, run_id)
    return run_detail(_kind(row.kind), row)


@router.get("/compare")
async def comparison(store: Store, before: int, after: int) -> Comparison:
    await store.settle()
    old, new = await _row(store, before), await _row(store, after)
    if old.kind != new.kind:
        raise HTTPException(
            status_code=422, detail=f"two kinds ({old.kind}, {new.kind}): compare runs of one kind"
        )
    return compare(_kind(new.kind), old, new)


def _known(kind_id: str) -> Kind | None:
    try:
        return kind_of(kind_id)
    except Refused:
        return None


def _kind(kind_id: str) -> Kind:
    try:
        return kind_of(kind_id)
    except Refused as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


async def _row(store: EvalRunStore, run_id: int) -> RunRow:
    row = await store.run(run_id)
    if row is None:
        raise HTTPException(status_code=404, detail=f"no eval run #{run_id}")
    return row
