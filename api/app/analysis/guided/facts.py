"""The facts a feedback's state is derived from (`states.py`), read from the database: two statements, no
model. The guided queue, the Flux feed and René's counts read them here, so a state is computed from the same
rows everywhere.

`analysis_condition` is the SQL twin of `states.analysis_state`, for Flux's filter and counts by state: a
state computed per row in Python could not filter a keyset page nor be counted by SQL, so the same table is
written once more as conditions, and one test runs both on the same rows (`test_states_sql.py`).
"""

from collections import defaultdict
from collections.abc import Collection
from typing import Protocol

from sqlalchemy import ColumnElement, Select, and_, false, func, not_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.guided.states import FeedbackFacts, NeedFacts
from app.analysis.need_reader import open_need
from app.changes.keep import frozen_feedback
from app.db.models import Feedback, FeedbackNeed
from app.db.models import Resolution as Grounding
from app.domain.vocabulary import AnalysisState, Resolution


class FactsReader(Protocol):
    async def facts(self, ids: Collection[int] = ()) -> list[FeedbackFacts]:
        """Every feedback's facts (only `ids` when given), by id: the order ingest saved them."""
        ...


def feedback_facts_query(ids: Collection[int]) -> Select[int, bool, bool, bool, bool]:
    query = select(
        Feedback.id,
        Feedback.processed_at.is_not(None),
        Feedback.excluded_at.is_not(None),
        frozen_feedback(),
        func.coalesce(Feedback.kind == "praise", false()),
    ).order_by(Feedback.id)
    return query.where(Feedback.id.in_(sorted(ids))) if ids else query


def need_facts_query(
    ids: Collection[int],
) -> Select[int, int | None, bool, bool, Grounding | None, bool | None]:
    """Each need's facts, with its feedback's flag (`suspicious_instruction`, NULL while unread)."""
    query = (
        select(
            FeedbackNeed.feedback_id,
            FeedbackNeed.request_id,
            FeedbackNeed.later_at.is_not(None),
            FeedbackNeed.excluded_at.is_not(None),
            FeedbackNeed.resolution,
            Feedback.suspicious_instruction,
        )
        .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
        .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
    )
    return query.where(FeedbackNeed.feedback_id.in_(sorted(ids))) if ids else query


async def facts_in(session: AsyncSession, ids: Collection[int] = ()) -> list[FeedbackFacts]:
    """The facts, read in a session the caller holds (the Flux feed reads them beside its page)."""
    needs: dict[int, list[NeedFacts]] = defaultdict(list)
    for feedback_id, request_id, later, excluded, resolution, flagged in (
        await session.execute(need_facts_query(ids))
    ).tuples():
        grounded: Resolution | None = None if resolution is None else resolution.value
        needs[feedback_id].append(NeedFacts(request_id, later, excluded, grounded, bool(flagged)))
    rows = (await session.execute(feedback_facts_query(ids))).tuples().all()
    return [
        FeedbackFacts(
            id=i, read=read, excluded=excluded, frozen=frozen, needs=tuple(needs[i]), praise=bool(praise)
        )
        for i, read, excluded, frozen, praise in rows
    ]


class SqlFactsReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def facts(self, ids: Collection[int] = ()) -> list[FeedbackFacts]:
        async with self._sessions() as session:
            return await facts_in(session, ids)


# ── The state in SQL (`states.analysis_state`'s twin) ───────────────────────────────────────────────


def _holds_waiting_need(*, later: bool) -> ColumnElement[bool]:
    """The feedback holds a need that waits on the PO (`states.asks_for_decision`): not placed, not « sans
    suite », not answered by the documentation, its feedback not flagged; `later`: a « plus tard » one, else
    an undecided one."""
    waiting = select(FeedbackNeed.feedback_id).where(
        FeedbackNeed.request_id.is_(None),
        FeedbackNeed.excluded_at.is_(None),
        open_need(),
        FeedbackNeed.later_at.is_not(None) if later else FeedbackNeed.later_at.is_(None),
    )
    # a flagged feedback's needs ask for no decision (rule 11); NULL while unread reads as not flagged
    return and_(Feedback.suspicious_instruction.is_not(True), Feedback.id.in_(waiting))


def analysis_condition(state: AnalysisState) -> ColumnElement[bool]:
    """The feedback in `state`, as a condition on `feedback` (every other table is a subquery)."""
    if state == "excluded":
        return Feedback.excluded_at.is_not(None)
    kept = Feedback.excluded_at.is_(None)
    if state == "unread":
        return and_(kept, Feedback.processed_at.is_(None))
    read = and_(kept, Feedback.processed_at.is_not(None))
    undecided, later = _holds_waiting_need(later=False), _holds_waiting_need(later=True)
    if state == "pending":
        return and_(read, undecided)
    if state == "partial":
        return and_(read, not_(undecided), later)
    return and_(read, not_(undecided), not_(later))  # analysed
