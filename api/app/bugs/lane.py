"""What the plan's bug lane reads beside code's triage (plan LB.1, LB.4): the PO's severities, and the bugs
out of it: « ne sera pas corrigé » (their decision), or fixed in Plane and not reopened (`life.BugLives`).

Read by `prioritization.ranking.read_inputs` through `PrioritizationContext.bugs`; Plane is read only when a
sheet was sent (`life.BugLives.fixed`).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.backlog.snapshot import snapshot_cache
from app.bugs.facts_store import SqlBugFacts
from app.bugs.life import BugLives
from app.bugs.store import SqlSheetStore
from app.core.settings import Settings
from app.db.models import BugStatus, CustomerRequest, RequestKind
from app.domain.vocabulary import Severity
from app.prioritization.rules.triage import BugDecisions, TriageRules


@dataclass(frozen=True)
class SqlBugDecisions:
    sessions: async_sessionmaker[AsyncSession]
    lives: BugLives

    @classmethod
    def live(
        cls,
        settings: Settings,
        sessions: async_sessionmaker[AsyncSession],
        rules: TriageRules,
        clock: Callable[[], datetime],
    ) -> "SqlBugDecisions":
        facts = SqlBugFacts(sessions, rules, clock)
        lives = BugLives(SqlSheetStore(sessions), facts, snapshot_cache(settings).within)
        return cls(sessions, lives)

    async def decisions(self) -> BugDecisions:
        query = select(CustomerRequest.id, CustomerRequest.po_severity, CustomerRequest.bug_status).where(
            CustomerRequest.kind == RequestKind.BUG
        )
        async with self.sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        severities: dict[int, Severity] = {rid: po.value for rid, po, _ in rows if po is not None}
        wont_fix = {rid for rid, _, status in rows if status == BugStatus.WONT_FIX}
        return BugDecisions(overrides=severities, out=wont_fix | await self.lives.fixed())
