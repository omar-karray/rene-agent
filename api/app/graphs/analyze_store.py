"""What the `analyze` graph reads and writes in Postgres (T4.2), behind a protocol: graph tests use a fake.

Idempotency comes from the data itself: only rows with `processed_at IS NULL` are extracted, only processed
rows in no theme are clustered (the residual, ADR-022), and a theme and its links are written in one
transaction.
A re-run with nothing new therefore extracts nothing and creates no theme.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import exists, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.embeddings import Vector
from app.db.models import Feedback, Run, Theme, feedback_theme
from app.domain.insight import FeedbackInsight
from app.domain.vocabulary import FeedbackKind
from app.graphs.analyze_extract import FeedbackItem


@dataclass(frozen=True)
class Processed:
    """One extracted and embedded feedback, ready to be written back to its row."""

    id: str
    insight: FeedbackInsight
    embedding: Vector
    embedding_model: str


@dataclass(frozen=True)
class Point:
    """A processed feedback that is in no theme yet: what clustering and naming read."""

    item: FeedbackItem  # id, channel and the text naming may show
    vector: Vector
    suspicious: bool


@dataclass(frozen=True)
class NewTheme:
    label: str
    summary: str
    user_problem: str
    centroid: Sequence[float]
    member_ids: Sequence[str]


class AnalyzeStore(Protocol):
    async def unprocessed(self) -> list[FeedbackItem]:
        """Rows never analysed, oldest first."""
        ...

    async def save_insights(self, rows: Sequence[Processed], at: datetime) -> None: ...

    async def residual(self, kinds: Collection[FeedbackKind]) -> list[Point]:
        """Processed rows of these kinds, with a vector, linked to no theme; sorted by id."""
        ...

    async def theme_labels(self) -> list[str]: ...

    async def save_themes(self, themes: Sequence[NewTheme], run_id: int) -> list[int]:
        """Each theme with its member links; returns the new theme ids, in order."""
        ...

    async def start_run(self, at: datetime, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None: ...


def _item(feedback_id: int, channel: str, text: str) -> FeedbackItem:
    """A row as extraction and naming read it (the channel validated against the vocabulary, not cast)."""
    return FeedbackItem.model_validate({"id": str(feedback_id), "channel": channel, "text": text})


class SqlAnalyzeStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def unprocessed(self) -> list[FeedbackItem]:
        query = (
            select(Feedback.id, Feedback.channel, Feedback.raw_text)
            .where(Feedback.processed_at.is_(None))
            .order_by(Feedback.received_at, Feedback.id)
        )
        async with self._sessions() as session:
            rows = await session.execute(query)
            return [_item(i, c, t) for i, c, t in rows.tuples()]

    async def save_insights(self, rows: Sequence[Processed], at: datetime) -> None:
        if not rows:
            return
        async with self._sessions() as session, session.begin():
            for row in rows:
                insight = row.insight
                await session.execute(
                    update(Feedback)
                    .where(Feedback.id == int(row.id))
                    .values(
                        kind=insight.kind,
                        sentiment=insight.sentiment,
                        urgency=insight.urgency,
                        key_quote=insight.key_quote,
                        language=insight.language,
                        suspicious_instruction=insight.suspicious_instruction,
                        feature_requests=list(insight.feature_requests),
                        embedding=list(row.embedding),
                        embedding_model=row.embedding_model,
                        processed_at=at,
                    )
                )

    async def residual(self, kinds: Collection[FeedbackKind]) -> list[Point]:
        linked = exists().where(feedback_theme.c.feedback_id == Feedback.id)
        query = (
            select(
                Feedback.id,
                Feedback.channel,
                Feedback.raw_text,
                Feedback.embedding,
                Feedback.suspicious_instruction,
            )
            .where(
                Feedback.processed_at.is_not(None),
                Feedback.embedding.is_not(None),
                Feedback.kind.in_(list(kinds)),
                ~linked,
            )
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            rows = await session.execute(query)
            points: list[Point] = []
            for i, channel, text, vector, suspicious in rows.tuples():
                assert vector is not None  # the query keeps rows with a vector only
                points.append(
                    Point(
                        item=_item(i, channel, text),
                        vector=[float(x) for x in vector],
                        suspicious=bool(suspicious),
                    )
                )
            return points

    async def theme_labels(self) -> list[str]:
        async with self._sessions() as session:
            return list(await session.scalars(select(Theme.label).order_by(Theme.id)))

    async def save_themes(self, themes: Sequence[NewTheme], run_id: int) -> list[int]:
        ids: list[int] = []
        async with self._sessions() as session, session.begin():
            for new in themes:
                theme = Theme(
                    label=new.label,
                    summary=new.summary,
                    user_problem=new.user_problem,
                    centroid=list(new.centroid),
                    first_run_id=run_id,
                    last_run_id=run_id,
                )
                session.add(theme)
                await session.flush()
                links = [{"feedback_id": int(m), "theme_id": theme.id} for m in new.member_ids]
                await session.execute(insert(feedback_theme), links)
                ids.append(theme.id)
        return ids

    async def start_run(self, at: datetime, provider: str, model: str) -> int:
        async with self._sessions() as session, session.begin():
            run = Run(graph="analyze", provider=provider, model=model, started_at=at)
            session.add(run)
            await session.flush()
            return run.id

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(update(Run).where(Run.id == run_id).values(finished_at=at, stats=stats))
