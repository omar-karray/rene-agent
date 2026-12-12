"""Code's facts on one bug request, read in SQL (plan LB.1 to LB.3), behind a Protocol the tests fake.

The severity is `/triage`'s own rule (`prioritization/rules/triage.triage`) on the request's reports, read as
`screens/triage.SqlTriageReader` reads them (a report's kind is its needs' kind in that request), at the demo
clock (rule 13), with the PO's thresholds; the PO's override and status are their columns (LB.1). Nothing is
stored: computed on read.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Protocol, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import own_kind, request_needs
from app.bugs.facts import BugFacts
from app.db.models import Account, CustomerRequest, Evidence, Feedback, RequestKind
from app.domain.needs import evidence_kind
from app.domain.vocabulary import BugStatus, Segment, Severity
from app.prioritization.rules.triage import Report, TriageRules, triage


class FactsReader(Protocol):
    async def facts(self, request_id: int) -> BugFacts | None:
        """The bug request's facts now; None when it is no bug request (a feature, or no such request)."""
        ...


class SqlBugFacts:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        rules: TriageRules,
        clock: Callable[[], datetime],
    ) -> None:
        self._sessions = sessions
        self._rules = rules
        self._clock = clock

    async def facts(self, request_id: int) -> BugFacts | None:
        request = select(CustomerRequest.kind, CustomerRequest.po_severity, CustomerRequest.bug_status).where(
            CustomerRequest.id == request_id
        )
        reports = (
            select(
                Feedback.id,
                Feedback.kind,
                Feedback.account_id,
                Account.segment,
                Feedback.urgency,
                Feedback.received_at,
                Feedback.suspicious_instruction,
            )
            .join(Feedback, Feedback.id == Evidence.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)
            .where(Evidence.request_id == request_id)
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            found = (await session.execute(request)).one_or_none()
            if found is None or found.kind != RequestKind.BUG:
                return None
            placed = await request_needs(session, [request_id])
            rows = (await session.execute(reports)).tuples().all()
        read = [
            Report(
                feedback_id=i,
                kind=evidence_kind(own_kind(kind), placed.get((request_id, i), ())),
                account_id=account,
                segment=None if segment is None else cast(Segment, str(segment)),
                urgency=urgency,
                received_at=at,
                suspicious=bool(flag),
            )
            for i, kind, account, segment, urgency, at, flag in rows
        ]
        t = triage(read, self._rules, self._clock())
        counted = set(t.counted)
        po = None if found.po_severity is None else cast(Severity, found.po_severity.value)
        return BugFacts(
            request_id=request_id,
            severity=t.severity,
            override=po,
            status="to_triage" if found.bug_status is None else cast(BugStatus, found.bug_status.value),
            accounts=t.account_ids,
            reports=t.counted,
            reported_at=tuple(r.received_at for r in read if r.feedback_id in counted),
        )
