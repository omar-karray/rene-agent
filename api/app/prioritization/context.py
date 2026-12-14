"""What a prioritization run and the plan's readers talk to, injected (`PrioritizationContext`): the real
clients in the API, fakes in the tests (hard rule 7, `tests/prioritization/support/fakes.py`).

`live_context` builds the live one: the active provider (the console's choice for the `prioritize` graph,
ADR-062), Postgres behind each store, the canon (`seed/world`: OKRs, rubric, lenses, `delivery`, scoring and
triage rules), the demo clock (rule 13), the call log and the run's summary.

**Movement** (« ↑3 depuis RUN-745 ») reads the run table, not the judgments: each run keeps its whole plan's
positions in its stats (`POSITIONS`), because a run that reuses a judgment writes no `score` row, so the rows
of a run see only the requests it judged. `RunStore.previous_positions` is the run before the latest one that
kept positions (a v2 run that reached its plan; v1 runs and « Expliquer » calls keep none).
"""

from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import now
from app.core.llm import LLMRouter
from app.core.settings import Settings
from app.db import runs
from app.db.models import Run
from app.db.session import get_sessionmaker
from app.domain.bugs import SentItem
from app.domain.vocabulary import BugStatus, StoryStatus
from app.prioritization.evidence.store import EvidenceStore, SqlEvidenceStore
from app.prioritization.judging.store import JudgmentStore, SqlJudgmentStore
from app.prioritization.overrides.store import OverrideStore, SqlOverrideStore
from app.prioritization.rules.triage import BugDecisions
from app.runtime.calls import CallSink, SqlCallSink
from app.runtime.outcome import OutcomeSource, SqlOutcomeSource
from app.runtime.work import NULL_WORK, SqlWorkSink, WorkLog, WorkSink
from app.seed.world import World, load_world

RUN_GRAPH = "prioritize"  # the `run` row's graph: the console, provenance and the call log read this name
POSITIONS = "positions"  # a run's stats key: its plan's features, request id (as text) → plan position


def positions_of(stats: dict[str, Any]) -> dict[int, int] | None:
    """The plan positions a run kept in its stats; None when it kept none. Pure."""
    kept = stats.get(POSITIONS)
    if not isinstance(kept, dict):
        return None
    return {int(request_id): int(position) for request_id, position in kept.items()}


class RunStore(Protocol):
    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...

    async def previous_positions(self) -> tuple[int, dict[int, int]] | None:
        """The run before the latest one that kept its plan's positions, and those positions (request id →
        position); None before a second such run."""
        ...


class SqlRunStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, RUN_GRAPH, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)

    async def previous_positions(self) -> tuple[int, dict[int, int]] | None:
        query = (
            select(Run.id, Run.stats)
            .where(Run.graph == RUN_GRAPH, Run.finished_at.is_not(None), Run.stats.has_key(POSITIONS))
            .order_by(Run.id.desc())
            .limit(2)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        if len(rows) < 2:
            return None
        run_id, stats = rows[1]
        kept = positions_of(dict(stats))
        return None if kept is None else (run_id, kept)


class BugDecisionReader(Protocol):
    """What the plan's bug lane reads beside triage (rev 2, LB): the PO's severities, the bugs out of it
    (`app/bugs/lane.py`)."""

    async def decisions(self) -> BugDecisions: ...


@dataclass(frozen=True)
class SheetRow:
    """A bug's latest live sheet as stored, with its work item in the Plane mirror once sent."""

    id: int
    status: StoryStatus
    plane_ref: str | None = None  # « CAD-214 »: the mirror's reference of the sent work item
    item: SentItem | None = None  # the mirror's work item; None: not sent, or not in the mirror (yet)


@dataclass(frozen=True)
class BugState:
    """What the plan's bugs view shows of a bug beside its severity: the PO's status, and its latest live
    sheet (none: no sheet yet). Its life is code's, read in `ranking` from the item and the reports."""

    status: BugStatus = "to_triage"  # `request.bug_status`; NULL reads « à trier »
    sheet: SheetRow | None = None


class BugStateReader(Protocol):
    """Each bug's status and sheet, for the plan's bugs view (`bug_states.SqlBugStates`); read by
    `GET /prioritize` only, never by a what-if."""

    async def states(self, request_ids: Collection[int]) -> dict[int, BugState]:
        """By request id; a bug with nothing decided and no live sheet may be left out."""
        ...


@dataclass(frozen=True)
class PrioritizationContext:
    router: LLMRouter
    world: World  # OKRs, rubric, lenses, `delivery` (horizon, reserve), scoring and triage rules
    runs: RunStore
    evidence: EvidenceStore  # V2
    judgments: JudgmentStore  # V2
    overrides: OverrideStore  # V3; read by the plan and by a run's rank step
    clock: Callable[[], datetime]  # the demo clock (`DEMO_NOW`, rule 13)
    calls: CallSink | None = None  # the LLM call log (TC.4); None: calls are not kept (tests)
    outcome: OutcomeSource | None = None  # the end-of-run summary (TC.9); None: none kept (tests)
    works: WorkSink | None = None  # where runs' work logs go (ADR-126); None: no log kept (tests)
    run_id: int = 0  # set by the run before the graph starts
    work: WorkLog = NULL_WORK  # set by the run with its id: what each step does to each request (ADR-126)
    log_call: Callable[[str], None] = field(default=lambda line: None)
    bugs: BugDecisionReader | None = None  # rev 2, LB: the PO's severities, fixed bugs; None: triage alone
    bug_states: BugStateReader | None = None  # the bugs view's status and sheet; None: none shown


def live_context(
    settings: Settings, router: LLMRouter, log_call: Callable[[str], None], *, world: World | None = None
) -> PrioritizationContext:
    """The live dependencies (the API's endpoints, the chained start after an analysis, the CLI); `world`:
    the canon already loaded (the API reads it once per process)."""
    world = world or load_world(settings.repo_dir / "seed" / "world")
    sessions = get_sessionmaker()

    def clock() -> datetime:
        return now(settings)

    return PrioritizationContext(
        router=router,
        world=world,
        runs=SqlRunStore(sessions),
        evidence=SqlEvidenceStore(sessions),
        judgments=SqlJudgmentStore(sessions),
        overrides=SqlOverrideStore(sessions),
        clock=clock,
        calls=SqlCallSink(sessions),
        outcome=SqlOutcomeSource(sessions, world.strategy.triage, clock),
        works=SqlWorkSink(sessions),
        log_call=log_call,
        bugs=live_bug_decisions(settings, sessions, world, clock),
        bug_states=live_bug_states(settings, sessions),
    )


def live_bug_decisions(
    settings: Settings,
    sessions: async_sessionmaker[AsyncSession],
    world: World,
    clock: Callable[[], datetime],
) -> BugDecisionReader:
    """The bug lane's reader on Postgres and the Plane mirror (imported here: `app.bugs` reads the stories'
    stores, which import this module's callers)."""
    from app.bugs.lane import SqlBugDecisions

    return SqlBugDecisions.live(settings, sessions, world.strategy.triage, clock)


def live_bug_states(settings: Settings, sessions: async_sessionmaker[AsyncSession]) -> BugStateReader:
    """The bugs view's reader on Postgres and the Plane mirror (imported here, as `live_bug_decisions`)."""
    from app.prioritization.bug_states import SqlBugStates

    return SqlBugStates.live(settings, sessions)
