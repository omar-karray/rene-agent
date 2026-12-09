"""Who else is using the self-hosted model server now (TC.32): the rule of one local job at a time.

The Mac mini holds one model and serves René's graphs, the PO's chat, the question bench and the evals. A
step eval that loads it is refused while another job does (ADR-095): a graph run still open on the `local`
provider (alive by its lock, ADR-056: a run whose process died is closed on the way, never counted), a bench
answer `running` on `local` whose run is alive, or another local eval (`EvalRunStore.running`, read by the
service). A Mistral eval is never held back by them: the cloud API is not the shared machine.
"""

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import AssignedProvider, BenchAnswer, BenchStatus, Run
from app.db.runs import LIVE, close_dead_runs


class Occupancy(Protocol):
    async def local_jobs(self) -> list[str]:
        """The jobs on the self-hosted server now, outside the evals, as the refusal names them."""
        ...


class SqlOccupancy:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def local_jobs(self) -> list[str]:
        await close_dead_runs(self._sessions)
        local = AssignedProvider.LOCAL.value
        open_local = (Run.finished_at.is_(None), Run.provider == local, LIVE)
        async with self._sessions() as session:
            bench = (
                await session.execute(
                    select(BenchAnswer.session_id, BenchAnswer.question_id, BenchAnswer.run_id)
                    .join(Run, Run.id == BenchAnswer.run_id)
                    .where(
                        BenchAnswer.status == BenchStatus.RUNNING, BenchAnswer.provider == local, *open_local
                    )
                    .order_by(BenchAnswer.id)
                )
            ).all()
            asked = {run_id for *_, run_id in bench}
            runs = (
                await session.execute(select(Run.graph, Run.id).where(*open_local).order_by(Run.id))
            ).all()
        return [f"the question bench (session {s}, {q})" for s, q, _ in bench] + [
            f"run {graph} #{run_id}" for graph, run_id in runs if run_id not in asked
        ]
