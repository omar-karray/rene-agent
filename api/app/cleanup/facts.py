"""The backlog as the guided cleanup reads it (LT 5c): four statements, no model, no customer text.

What `changes/cleanup.py`'s finders take (requests with their needs and centroid, themes with their requests,
the open needs with their vector, the needs set aside and since when), plus what a card needs beside: each
theme's centroid (a single-request theme merges into the closest one) and the sentence of each need the
cleanup may propose (a new request's title, the PO edits it with « Modifier »).

A need is the cleanup's when it is in no request and its feedback is not flagged (rule 11: no request is
written from a flagged feedback's words, as in the guided analysis): open and requestable (grounded as
something to build or fix) with a vector, or set aside « plus tard » or « sans suite ».
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from sqlalchemy import Select, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.changes.cleanup import AsideNeedFacts, OpenNeedFacts, RequestFacts, ThemeFacts, Vector
from app.db.models import CustomerRequest, Embedding, Feedback, FeedbackNeed, RequestKind, Theme
from app.db.models import NeedKind as DbNeedKind
from app.domain.vocabulary import REQUESTABLE, NeedKind


@dataclass(frozen=True)
class NeedText:
    """A need as its card names it: its key's id, its feedback, its kind and its sentence as shown."""

    id: int
    feedback_id: int
    kind: NeedKind
    statement: str


@dataclass(frozen=True)
class Backlog:
    requests: Sequence[RequestFacts] = ()
    themes: Sequence[ThemeFacts] = ()
    theme_vectors: Mapping[int, Vector] = field(default_factory=dict)  # theme id → its centroid
    open_needs: Sequence[OpenNeedFacts] = ()
    aside_needs: Sequence[AsideNeedFacts] = ()
    needs: Mapping[int, NeedText] = field(default_factory=dict)  # the open and aside needs' sentences


class BacklogReader(Protocol):
    async def backlog(self) -> Backlog:
        """The backlog now, every row by id."""
        ...


def requests_query() -> Select[int, RequestKind, int, Embedding | None]:
    """Each request: its kind, how many needs it holds, its centroid."""
    needs = func.count(FeedbackNeed.id)
    return (
        select(CustomerRequest.id, CustomerRequest.kind, needs, CustomerRequest.centroid)
        .outerjoin(FeedbackNeed, FeedbackNeed.request_id == CustomerRequest.id)
        .group_by(CustomerRequest.id)
        .order_by(CustomerRequest.id)
    )


def themes_query() -> Select[int, int, Embedding]:
    """Each theme: how many requests it holds, its centroid."""
    requests = func.count(CustomerRequest.id)
    return (
        select(Theme.id, requests, Theme.centroid)
        .outerjoin(CustomerRequest, CustomerRequest.theme_id == Theme.id)
        .group_by(Theme.id)
        .order_by(Theme.id)
    )


def needs_query() -> Select[
    int, int, DbNeedKind, str, Embedding | None, datetime | None, datetime | None, bool | None
]:
    """The needs in no request whose feedback is not flagged: open and requestable with a vector, or set
    aside; with their sentence as shown and since when they wait aside."""
    aside = or_(FeedbackNeed.later_at.is_not(None), FeedbackNeed.excluded_at.is_not(None))
    open_ = (
        FeedbackNeed.later_at.is_(None)
        & FeedbackNeed.excluded_at.is_(None)
        & FeedbackNeed.embedding.is_not(None)
        & FeedbackNeed.resolution.in_(sorted(REQUESTABLE))
    )
    return (
        select(
            FeedbackNeed.id,
            FeedbackNeed.feedback_id,
            FeedbackNeed.kind,
            func.coalesce(FeedbackNeed.po_statement, FeedbackNeed.statement),
            FeedbackNeed.embedding,
            FeedbackNeed.later_at,
            FeedbackNeed.excluded_at,
            Feedback.suspicious_instruction,
        )
        .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
        .where(FeedbackNeed.request_id.is_(None), or_(aside, open_))
        .where(func.coalesce(Feedback.suspicious_instruction, False).is_not(true()))
        .order_by(FeedbackNeed.id)
    )


def _vector(value: object) -> Vector | None:
    return None if value is None else [float(x) for x in value]  # type: ignore[attr-defined]


async def backlog_in(session: AsyncSession) -> Backlog:
    requests = [
        RequestFacts(id=i, kind=_kind(kind), needs=n, centroid=_vector(centroid))
        for i, kind, n, centroid in (await session.execute(requests_query())).tuples()
    ]
    themes: list[ThemeFacts] = []
    vectors: dict[int, Vector] = {}
    for i, n, centroid in (await session.execute(themes_query())).tuples():
        themes.append(ThemeFacts(id=i, requests=n))
        if (vector := _vector(centroid)) is not None:
            vectors[i] = vector
    open_needs: list[OpenNeedFacts] = []
    aside_needs: list[AsideNeedFacts] = []
    texts: dict[int, NeedText] = {}
    for i, feedback_id, kind, statement, embedding, later, excluded, _flagged in (
        await session.execute(needs_query())
    ).tuples():
        texts[i] = NeedText(i, feedback_id, _kind(kind), statement)
        if later is not None:
            aside_needs.append(AsideNeedFacts(i, "later", later))
        elif excluded is not None:
            aside_needs.append(AsideNeedFacts(i, "excluded", excluded))
        else:
            open_needs.append(OpenNeedFacts(i, _vector(embedding)))
    return Backlog(requests, themes, vectors, open_needs, aside_needs, texts)


def _kind(value: object) -> NeedKind:
    return "bug" if str(getattr(value, "value", value)) == "bug" else "feature"


class SqlBacklogReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def backlog(self) -> Backlog:
        async with self._sessions() as session:
            return await backlog_in(session)
