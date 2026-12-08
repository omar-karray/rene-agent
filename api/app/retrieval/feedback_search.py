"""Feedback search (ARCHITECTURE §10, first job; used by the chat assistant's `search_feedback`, T8.1).

The PO's (or the model's) phrase is embedded as a *query* by the configured embedder (`Embedder.embed_query`:
the self-hosted model server or in process, never a cloud API, hard rule 12, ADR-055), then Postgres ranks
the analysed feedback by cosine distance on the HNSW index, with optional filters (theme, segment) and a
small limit. The search reads analysed feedback only: an item without a vector is not searchable yet. The
model server off, the search raises `EmbeddingError`; René's tool turns it into a note (`search_feedback`).

Deviation from §10, on purpose for now: cosine only, no French full-text fused by RRF. The chat asks about
themes in the PO's words, which the multilingual embedding handles; the hybrid search and its recall@10 eval
are TR.1's. No threshold either: the top hits are returned with their rank, and the model reads their quotes.

A hit never carries the author (name, e-mail): the columns are not selected. The account is the customer
company (name and segment), as the side sheet shows it.
"""

import asyncio
from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.embeddings import Embedder
from app.db.models import Account, Feedback, feedback_theme
from app.domain.vocabulary import Channel, FeedbackKind, Segment

MAX_LIMIT = 10


class SearchHit(BaseModel):
    """One feedback found, closest first: what the chat's tool needs, never its author or its whole text."""

    model_config = ConfigDict(frozen=True)

    feedback_id: int
    channel: Channel
    received_at: datetime
    kind: FeedbackKind | None
    urgency: int | None
    key_quote: str | None
    suspicious: bool
    internal_author: bool
    account_name: str | None  # the customer company; None: a sender of no known account (ADR-027)
    segment: Segment | None
    theme_ids: tuple[int, ...]


class FeedbackSearch(Protocol):
    async def search(
        self, query: str, *, theme_id: int | None = None, segment: Segment | None = None, limit: int = 8
    ) -> list[SearchHit]: ...


class SqlFeedbackSearch:
    """pgvector cosine search; the embedder is built on the first search (`get_embedder`)."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], embedder: Callable[[], Embedder]) -> None:
        self._sessions = sessions
        self._embedder = embedder

    async def search(
        self, query: str, *, theme_id: int | None = None, segment: Segment | None = None, limit: int = 8
    ) -> list[SearchHit]:
        vector = await asyncio.to_thread(self._embedder().embed_query, query)  # blocking: off the loop
        statement = (
            select(
                Feedback.id,
                Feedback.channel,
                Feedback.received_at,
                Feedback.kind,
                Feedback.urgency,
                Feedback.key_quote,
                Feedback.suspicious_instruction,
                Feedback.internal_author,
                Account.name,
                Account.segment,
            )
            .outerjoin(Account, Account.id == Feedback.account_id)
            .where(Feedback.embedding.is_not(None))
            .order_by(Feedback.embedding.cosine_distance(vector), Feedback.id)
            .limit(max(1, min(limit, MAX_LIMIT)))
        )
        if theme_id is not None:
            statement = statement.join(feedback_theme, feedback_theme.c.feedback_id == Feedback.id).where(
                feedback_theme.c.theme_id == theme_id
            )
        if segment is not None:
            statement = statement.where(Account.segment == segment)
        async with self._sessions() as session:
            rows: Sequence[Any] = (await session.execute(statement)).all()
            ids = [row[0] for row in rows]
            themes: dict[int, list[int]] = defaultdict(list)
            if ids:
                links = await session.execute(
                    select(feedback_theme.c.feedback_id, feedback_theme.c.theme_id)
                    .where(feedback_theme.c.feedback_id.in_(ids))
                    .order_by(feedback_theme.c.theme_id)
                )
                for feedback_id, linked in links.tuples():
                    themes[feedback_id].append(linked)
        return [  # channel, kind and segment validated against the vocabulary (the columns' StrEnums)
            SearchHit.model_validate(
                {
                    "feedback_id": i,
                    "channel": channel,
                    "received_at": at,
                    "kind": kind,
                    "urgency": urgency,
                    "key_quote": quote,
                    "suspicious": bool(flag),
                    "internal_author": bool(internal),
                    "account_name": name,
                    "segment": seg,
                    "theme_ids": tuple(themes[i]),
                }
            )
            for i, channel, at, kind, urgency, quote, flag, internal, name, seg in rows
        ]
