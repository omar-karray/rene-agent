"""A feedback claimed while one person's session analyses it (rev 2, LU.2, ADR-116).

Two readers on one feedback would break each other: a reading replaces the feedback's needs
(`analysis/reading/store.py`), and two cards would place the same need twice. So each person's session claims
a feedback before it takes it, and another person's session skips it while the claim holds.

- **Taken atomically:** one row per feedback (`feedback_claim`, its key is the feedback); a claim is an
  insert, or an update of a row that is the claimer's own or expired, in one statement. Two sessions racing
  for one feedback: one statement wins, the other reads the winner's name.
- **Renewed** by each decision of the claimer (`active_at`), so the 30 minutes count from the last move.
- **Released** when the session leaves the feedback (every need of it decided, or passed over), on
  « Arrêter », or by itself after `CLAIM_TTL` with no decision: a crash or a closed tab never blocks anyone.
- **The clock** is the project's (`AnalysisContext.clock`, `DEMO_NOW`, rule 13), never the database's: both
  times are written by code, and the expiry reads the same clock.

`held_by` is the rule, pure; `ClaimStore` the contract; `SqlClaimStore` the table.
"""

from collections.abc import Collection
from datetime import datetime, timedelta
from typing import Protocol

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import FeedbackClaim

CLAIM_TTL = timedelta(minutes=30)  # no decision for this long: the claim is free again
CLAIM_TRIES = 3


def expired(active_at: datetime, now: datetime) -> bool:
    """A claim with no move since `CLAIM_TTL` holds nothing."""
    return now - active_at >= CLAIM_TTL


def held_by(holder: str | None, active_at: datetime | None, now: datetime) -> str | None:
    """Who holds a feedback now: its claimer while the claim is live, else nobody."""
    if holder is None or active_at is None or expired(active_at, now):
        return None
    return holder


class ClaimStore(Protocol):
    async def claim(self, feedback_id: int, username: str, now: datetime) -> str | None:
        """Takes the feedback for `username`, or renews their claim; returns None when they hold it now, else
        the other person who does (nothing written)."""
        ...

    async def release(self, feedback_id: int, username: str) -> None:
        """Frees the feedback if `username` holds it; another person's claim is left alone."""
        ...

    async def holders(self, feedback_ids: Collection[int], now: datetime) -> dict[int, str]:
        """The live claims among `feedback_ids` (all of them when empty): feedback id → its claimer."""
        ...


class SqlClaimStore:
    """`feedback_claim` in Postgres: one statement per claim (`INSERT … ON CONFLICT DO UPDATE … WHERE`)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def claim(self, feedback_id: int, username: str, now: datetime) -> str | None:
        row = insert(FeedbackClaim).values(
            feedback_id=feedback_id, username=username, claimed_at=now, active_at=now
        )
        mine = FeedbackClaim.username == row.excluded.username
        taken = row.on_conflict_do_update(
            index_elements=[FeedbackClaim.feedback_id],
            set_={
                "username": row.excluded.username,
                # renewed: the claim keeps its start (never after its last move, whatever the clock did)
                "claimed_at": case(
                    (mine, func.least(FeedbackClaim.claimed_at, row.excluded.claimed_at)),
                    else_=row.excluded.claimed_at,
                ),
                "active_at": row.excluded.active_at,
            },
            where=or_(mine, FeedbackClaim.active_at <= now - CLAIM_TTL),
        ).returning(FeedbackClaim.username)
        holder: str | None = None
        for _ in range(CLAIM_TRIES):  # the holder may release between the two statements: try again
            async with self._sessions() as session, session.begin():
                if (await session.execute(taken)).first() is not None:
                    return None
                holder = await session.scalar(
                    select(FeedbackClaim.username).where(FeedbackClaim.feedback_id == feedback_id)
                )
            if holder is not None:
                return holder
        raise RuntimeError(f"the claim on feedback {feedback_id} kept changing hands")

    async def release(self, feedback_id: int, username: str) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(
                delete(FeedbackClaim).where(
                    FeedbackClaim.feedback_id == feedback_id, FeedbackClaim.username == username
                )
            )

    async def holders(self, feedback_ids: Collection[int], now: datetime) -> dict[int, str]:
        query = select(FeedbackClaim.feedback_id, FeedbackClaim.username).where(
            FeedbackClaim.active_at > now - CLAIM_TTL
        )
        if feedback_ids:
            query = query.where(FeedbackClaim.feedback_id.in_(sorted(feedback_ids)))
        async with self._sessions() as session:
            return dict((await session.execute(query)).tuples().all())
