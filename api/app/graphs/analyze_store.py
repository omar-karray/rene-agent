"""What the `analyze` graph reads and writes in Postgres (T4.2), behind a protocol: graph tests use a fake.

Idempotency comes from the data itself: only rows with `processed_at IS NULL` are extracted, only read rows
without a vector are embedded (`analyze_embed`, ADR-055), only rows with a vector in no theme are joined to a
theme or clustered (the residual, ADR-022), and a theme and its links, or the links an existing theme gains
with its new centroid, are written in one transaction.
A re-run with nothing new therefore extracts nothing, embeds nothing, joins nothing and creates no theme.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import distinct, exists, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.embeddings import Vector
from app.db import runs
from app.db.models import Feedback, Theme, feedback_theme
from app.domain.insight import FeedbackInsight
from app.domain.vocabulary import FeedbackKind
from app.graphs.analyze_embed import Reading, VectorStore, need_text_of
from app.graphs.analyze_extract import FeedbackItem


@dataclass(frozen=True)
class Processed:
    """One read feedback, ready to be written back to its row (its vector comes next: `analyze_embed`)."""

    id: str
    insight: FeedbackInsight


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


class AnalyzeStore(VectorStore, Protocol):
    async def unprocessed(self) -> list[FeedbackItem]:
        """Rows never analysed, oldest first."""
        ...

    async def save_insights(self, rows: Sequence[Processed], at: datetime) -> None: ...

    async def residual(self, kinds: Collection[FeedbackKind]) -> list[Point]:
        """Processed rows of these kinds, with a vector, linked to no theme; sorted by id."""
        ...

    async def theme_labels(self) -> list[str]: ...

    async def theme_members(self) -> dict[int, list[Vector]]:
        """Each theme's members' vectors (theme id → vectors, by feedback id): what joining compares with."""
        ...

    async def join_themes(
        self, joins: Mapping[int, Sequence[str]], centroids: Mapping[int, Sequence[float]], run_id: int
    ) -> None:
        """Link the joining feedback to their themes; store each new centroid and the run it grew in."""
        ...

    async def save_themes(self, themes: Sequence[NewTheme], run_id: int) -> list[int]:
        """Each theme with its member links; returns the new theme ids, in order."""
        ...

    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...


def vector_rows(vectors: Mapping[str, Vector], model: str) -> list[dict[str, Any]]:
    """Rows of an ORM bulk UPDATE by primary key: each feedback's vector and the runtime that made it."""
    return [{"id": int(i), "embedding": list(v), "embedding_model": model} for i, v in vectors.items()]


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
                        processed_at=at,
                    )
                )

    async def unembedded(self) -> list[Reading]:
        query = (
            select(Feedback.id, Feedback.raw_text, Feedback.feature_requests, Feedback.key_quote)
            .where(Feedback.processed_at.is_not(None), Feedback.embedding.is_(None))
            .order_by(Feedback.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [
                Reading(str(i), text, need_text_of(needs or [], quote or ""))
                for i, text, needs, quote in rows
            ]

    async def embedding_models(self) -> set[str]:
        query = select(distinct(Feedback.embedding_model)).where(Feedback.embedding.is_not(None))
        async with self._sessions() as session:
            return {m or "unknown" for m in await session.scalars(query)}

    async def save_vectors(self, vectors: Mapping[str, Vector], model: str) -> None:
        if not vectors:
            return
        async with self._sessions() as session, session.begin():
            await session.execute(update(Feedback), vector_rows(vectors, model))  # bulk, by primary key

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

    async def theme_members(self) -> dict[int, list[Vector]]:
        query = (
            select(feedback_theme.c.theme_id, Feedback.embedding)
            .join(Feedback, Feedback.id == feedback_theme.c.feedback_id)
            .where(Feedback.embedding.is_not(None))
            .order_by(feedback_theme.c.theme_id, Feedback.id)
        )
        members: dict[int, list[Vector]] = {}
        async with self._sessions() as session:
            for theme_id, vector in (await session.execute(query)).tuples():
                assert vector is not None  # the query keeps rows with a vector only
                members.setdefault(theme_id, []).append([float(x) for x in vector])
        return members

    async def join_themes(
        self, joins: Mapping[int, Sequence[str]], centroids: Mapping[int, Sequence[float]], run_id: int
    ) -> None:
        if not joins:
            return
        links = [{"feedback_id": int(f), "theme_id": t} for t, ids in joins.items() for f in ids]
        async with self._sessions() as session, session.begin():
            await session.execute(insert(feedback_theme), links)
            for theme_id in joins:
                await session.execute(
                    update(Theme)
                    .where(Theme.id == theme_id)
                    .values(centroid=list(centroids[theme_id]), last_run_id=run_id)
                )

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

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, "analyze", provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)
