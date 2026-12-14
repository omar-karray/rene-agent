"""What the reading reads and writes in Postgres, behind a protocol (graph tests use an in-memory fake).

Idempotency comes from the data: only feedback with `processed_at IS NULL` is read (unless given ids are read
again on purpose), only needs and feedback without a vector are embedded, and a feedback's needs, columns and
`processed_at` are written together: a re-run with nothing new reads nothing and embeds nothing.

A feedback read again has its needs replaced, not added to (`position` restarts at 0): its old needs and their
links to requests go, as a reset of the reading would do for every feedback. A feedback whose reading is the
PO's (`changes/keep.frozen_feedback`: frozen by her, or holding a need she kept or set aside, ADR-065) is
never read again: a run would otherwise take her request's needs away.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, distinct, func, insert, not_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.reading.check import Reading
from app.analysis.reading.embed import Texts, Vectors, need_document
from app.analysis.reading.select import UnreadFeedback
from app.changes.keep import frozen_feedback, in_analysis
from app.core.embeddings import Vector
from app.db.models import Feedback, FeedbackNeed
from app.domain.vocabulary import CHANNELS, Channel


def need_key(feedback_id: int, position: int) -> str:
    """A need's key before and after it is saved: its feedback and its place in the reading."""
    return f"{feedback_id}:{position}"


def parse_need_key(key: str) -> tuple[int, int]:
    feedback_id, position = key.split(":")
    return int(feedback_id), int(position)


@dataclass(frozen=True)
class SavedReading:
    """One feedback's reading as it is written: the needs, the derived columns, the vectors if made."""

    feedback_id: int
    reading: Reading


class ReadingStore(Protocol):
    async def unread(self, ids: Collection[int] = (), *, again: bool = False) -> list[UnreadFeedback]:
        """Feedback never read (or, `again`, the given ids whatever their state), oldest first; `ids` given:
        only those. A feedback whose reading the PO froze, or that they took out of the analysis, is never
        returned."""
        ...

    async def unembedded(self) -> Texts:
        """Needs, and read feedback, saved without a vector: what the model server could not embed."""
        ...

    async def embedding_models(self) -> set[str]:
        """The runtimes that made the stored need and feedback vectors."""
        ...

    async def save_readings(
        self, rows: Sequence[SavedReading], vectors: Vectors, run_id: int, at: datetime
    ) -> None:
        """Each feedback's needs (replacing any), derived columns and `processed_at`, then every vector of
        `vectors` (the rows' own and earlier leftovers, by need key and feedback id): one transaction."""
        ...


def need_rows(row: SavedReading, vectors: Vectors, run_id: int) -> list[dict[str, object]]:
    """The `feedback_need` rows of one reading, with their vectors when made."""
    rows: list[dict[str, object]] = []
    for position, need in enumerate(row.reading.needs):
        vector = vectors.needs.get(need_key(row.feedback_id, position))
        rows.append(
            {
                "feedback_id": row.feedback_id,
                "position": position,
                "kind": need.kind,
                "statement": need.statement,
                "quotes": list(need.quotes),
                "module": need.module,
                "embedding": None if vector is None else list(vector),
                "embedding_model": None if vector is None else vectors.model,
                "read_run_id": run_id,
            }
        )
    return rows


def feedback_columns(reading: Reading, at: datetime) -> dict[str, object]:
    """The feedback row's columns its readers use today, derived by code (`check.py`)."""
    return {
        "kind": reading.kind,
        "sentiment": reading.sentiment,
        "urgency": reading.urgency,
        "key_quote": reading.key_quote,
        "language": reading.language,
        "suspicious_instruction": reading.suspicious,
        "feature_requests": reading.feature_requests,
        "processed_at": at,
    }


def _vector(value: Sequence[float]) -> Vector:
    return [float(x) for x in value]


def _channel(value: str) -> Channel:
    """A stored channel, checked against the vocabulary (the column's check constraint holds the same)."""
    if value not in CHANNELS:
        raise ValueError(f"unknown channel {value!r}")
    return value  # narrowed by the membership test


class SqlReadingStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def unread(self, ids: Collection[int] = (), *, again: bool = False) -> list[UnreadFeedback]:
        query = select(Feedback.id, Feedback.channel, Feedback.raw_text, Feedback.source_ref).where(
            not_(frozen_feedback()), in_analysis()
        )
        if not again:
            query = query.where(Feedback.processed_at.is_(None))
        if ids:
            query = query.where(Feedback.id.in_(list(ids)))
        async with self._sessions() as session:
            rows = await session.execute(query.order_by(Feedback.received_at, Feedback.id))
            return [
                UnreadFeedback(id=i, channel=_channel(channel), text=text, source_ref=ref)
                for i, channel, text, ref in rows.tuples()
            ]

    async def unembedded(self) -> Texts:
        shown = func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement)  # the PO's words, if theirs
        needs = select(FeedbackNeed.feedback_id, FeedbackNeed.position, shown, FeedbackNeed.quotes)
        feedback = select(Feedback.id, Feedback.raw_text).where(
            Feedback.processed_at.is_not(None), Feedback.embedding.is_(None)
        )
        async with self._sessions() as session:
            open_needs = await session.execute(
                needs.where(FeedbackNeed.embedding.is_(None)).order_by(FeedbackNeed.id)
            )
            open_feedback = await session.execute(feedback.order_by(Feedback.id))
            return Texts(
                needs={need_key(f, p): need_document(s, q) for f, p, s, q in open_needs.tuples()},
                feedback=dict(open_feedback.tuples().all()),
            )

    async def embedding_models(self) -> set[str]:
        async with self._sessions() as session:
            found = set(
                await session.scalars(
                    select(distinct(Feedback.embedding_model)).where(Feedback.embedding.is_not(None))
                )
            )
            found |= set(
                await session.scalars(
                    select(distinct(FeedbackNeed.embedding_model)).where(FeedbackNeed.embedding.is_not(None))
                )
            )
        return {m or "unknown" for m in found}

    async def save_readings(
        self, rows: Sequence[SavedReading], vectors: Vectors, run_id: int, at: datetime
    ) -> None:
        saved = {r.feedback_id for r in rows}
        async with self._sessions() as session, session.begin():
            if saved:
                await session.execute(delete(FeedbackNeed).where(FeedbackNeed.feedback_id.in_(saved)))
            for row in rows:
                await session.execute(
                    update(Feedback)
                    .where(Feedback.id == row.feedback_id)
                    .values(feedback_columns(row.reading, at))
                )
                if needs := need_rows(row, vectors, run_id):
                    await session.execute(insert(FeedbackNeed), needs)
            for (
                key,
                vector,
            ) in vectors.needs.items():  # the leftovers of earlier runs (the rows' are inserted)
                feedback_id, position = parse_need_key(key)
                if feedback_id in saved:
                    continue
                await session.execute(
                    update(FeedbackNeed)
                    .where(FeedbackNeed.feedback_id == feedback_id, FeedbackNeed.position == position)
                    .values(embedding=_vector(vector), embedding_model=vectors.model)
                )
            for feedback_id, vector in vectors.feedback.items():
                await session.execute(
                    update(Feedback)
                    .where(Feedback.id == feedback_id)
                    .values(embedding=_vector(vector), embedding_model=vectors.model)
                )
