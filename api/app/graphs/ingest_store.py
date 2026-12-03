"""What the ingest graph reads and writes in Postgres (T3.2), behind a protocol so graph tests run on a fake.

Each method is one short transaction. Idempotency is the database's job: `(channel, source_ref)` is unique and
the insert says `ON CONFLICT DO NOTHING`, so two runs at once still store each feedback once.
"""

from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.sql.dml import ReturningInsert

from app.db.models import Account, Channel, Feedback, Run
from app.graphs.ingest_normalize import NewFeedback

FeedbackKey = tuple[str, str]  # (channel, source_ref): the natural key of a feedback


class IngestStore(Protocol):
    async def account_domains(self) -> dict[str, str]:
        """Account id → e-mail domain."""
        ...

    async def known_keys(self) -> set[FeedbackKey]: ...

    async def known_hashes(self, hashes: Collection[str]) -> set[str]:
        """Those of `hashes` already stored."""
        ...

    async def insert(self, rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        """Inserts what is not there yet; returns the keys actually inserted."""
        ...

    async def start_run(self, graph: str, at: datetime) -> int: ...

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None: ...


class SqlIngestStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def account_domains(self) -> dict[str, str]:
        async with self._sessions() as session:
            rows = await session.execute(select(Account.id, Account.domain))
            return {account_id: domain for account_id, domain in rows.tuples()}

    async def known_keys(self) -> set[FeedbackKey]:
        async with self._sessions() as session:
            rows = await session.execute(select(Feedback.channel, Feedback.source_ref))
            return {(str(channel), ref) for channel, ref in rows.tuples()}

    async def known_hashes(self, hashes: Collection[str]) -> set[str]:
        if not hashes:
            return set()
        async with self._sessions() as session:
            rows = await session.scalars(
                select(Feedback.content_hash).where(Feedback.content_hash.in_(list(hashes)))
            )
            return set(rows)

    async def insert(self, rows: Sequence[NewFeedback]) -> set[FeedbackKey]:
        if not rows:
            return set()
        statement = insert_feedback([row.model_dump() for row in rows])
        async with self._sessions() as session, session.begin():
            inserted = await session.execute(statement)
            return {(str(channel), ref) for channel, ref in inserted.tuples()}

    async def start_run(self, graph: str, at: datetime) -> int:
        async with self._sessions() as session, session.begin():
            run = Run(graph=graph, started_at=at)
            session.add(run)
            await session.flush()
            return run.id

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(update(Run).where(Run.id == run_id).values(finished_at=at, stats=stats))


def insert_feedback(values: list[dict[str, Any]]) -> ReturningInsert[Channel, str]:
    """`INSERT … ON CONFLICT (channel, source_ref) DO NOTHING RETURNING channel, source_ref`."""
    return (
        insert(Feedback)
        .values(values)
        .on_conflict_do_nothing(index_elements=[Feedback.channel, Feedback.source_ref])
        .returning(Feedback.channel, Feedback.source_ref)
    )
