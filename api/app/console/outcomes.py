"""Developer console, « Compared with the previous run » (TC.9): `GET /console/runs/comparison`.

For Analysis and Prioritize, the latest finished run against the finished run before it, from the outcome each
keeps in its stats (`domain/run_outcome.py`, gathered by `runtime/outcome.py`). The diff is computed here, by
code (hard rule 1); the console only shows it. The ranking is matched by title text, because ids change across
resets (the console says so). A run without an outcome (older than TC.9, failed, or a Prioritize run stopped
before ranking) is listed as having none: nothing is compared then.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Run
from app.db.session import get_sessionmaker
from app.domain.run_outcome import AnalysisOutcome, Comparison, PrioritizeOutcome, compare, parse_outcome

router = APIRouter(prefix="/console", tags=["console"])

COMPARED = ("analyze", "prioritize")


class RunRef(BaseModel):
    id: int
    started_at: datetime
    finished_at: datetime


class FinishedRun(RunRef):
    stats: dict[str, Any]


class GraphComparison(BaseModel):
    graph: str
    latest: RunRef | None
    previous: RunRef | None
    # no_run: never finished; first: one run only; no_summary: one of the two has no outcome; compared
    state: Literal["no_run", "first", "no_summary", "compared"]
    without_summary: list[int]  # which of the two runs keep no outcome
    outcome: AnalysisOutcome | PrioritizeOutcome | None  # the latest run's
    comparison: Comparison | None


def comparison_of(graph: str, runs: Sequence[FinishedRun]) -> GraphComparison:
    """`runs`: the graph's finished runs, newest first (two are enough)."""
    latest, previous = (runs[0] if runs else None), (runs[1] if len(runs) > 1 else None)
    outcomes = {r.id: parse_outcome(r.stats) for r in (latest, previous) if r is not None}
    missing = [run_id for run_id, outcome in outcomes.items() if outcome is None]
    now = outcomes.get(latest.id) if latest else None
    before = outcomes.get(previous.id) if previous else None
    if latest is None:
        state: Literal["no_run", "first", "no_summary", "compared"] = "no_run"
    elif previous is None:
        state = "first" if now is not None else "no_summary"
    else:
        state = "compared" if now is not None and before is not None else "no_summary"
    return GraphComparison(
        graph=graph,
        latest=_ref(latest),
        previous=_ref(previous),
        state=state,
        without_summary=missing,
        outcome=now,
        comparison=compare(before, now) if state == "compared" and before and now else None,
    )


def _ref(run: FinishedRun | None) -> RunRef | None:
    return None if run is None else RunRef(id=run.id, started_at=run.started_at, finished_at=run.finished_at)


class FinishedRuns(Protocol):
    async def last(self, graph: str, count: int) -> list[FinishedRun]:
        """The graph's last `count` finished runs, newest first."""
        ...


class SqlFinishedRuns:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def last(self, graph: str, count: int) -> list[FinishedRun]:
        query = (
            select(Run.id, Run.started_at, Run.finished_at, Run.stats)
            .where(Run.graph == graph, Run.finished_at.is_not(None))
            .order_by(Run.id.desc())
            .limit(count)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [
            FinishedRun(id=i, started_at=started, finished_at=finished, stats=_mapping(stats))
            for i, started, finished, stats in rows
        ]


def _mapping(stats: Mapping[str, Any] | None) -> dict[str, Any]:
    return dict(stats or {})


def get_finished_runs() -> FinishedRuns:
    return SqlFinishedRuns(get_sessionmaker())


@router.get("/runs/comparison")
async def runs_comparison(
    runs: Annotated[FinishedRuns, Depends(get_finished_runs)],
) -> list[GraphComparison]:
    """Analysis and Prioritize: each one's latest run against the one before."""
    return [comparison_of(graph, await runs.last(graph, 2)) for graph in COMPARED]
