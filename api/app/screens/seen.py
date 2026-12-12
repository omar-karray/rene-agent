"""The PO's « ouvert » mark on a feedback (Flux as the PO's inbox, design-2/flux/spec.md § 0.1 and § 6).

One feedback carries two independent states: René's (where it stands in the analysis, code's) and the
person's, kept here: whether they opened it. `PUT /feed/seen` writes it for the acting person
(`activity.scope.acting_user`, the id ADR-116's claims hold), `seen: true` when the side panel opens a
feedback, from the inbox's `u` and its selection bar, `seen: false` from « Marquer comme non lu ».
Idempotent: marking a feedback seen twice keeps its first time, unmarking an unseen one does nothing, an
unknown id is ignored.

Not a `/changes` operation: it is a person's reading state, not a change to the analysis, so it writes no
change-log line and no activity event. The time is the project's clock (rule 13, `DEMO_NOW`).

`/feed` reads it back: `FeedItem.seen` for the acting person, its `seen=` filter and the « À lire » view
(`seen_condition`, a subquery on `feedback`).
"""

from collections.abc import Collection
from datetime import datetime
from typing import Annotated, Protocol

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import ColumnElement, Executable, delete, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.scope import acting_user
from app.db.models import Feedback, FeedbackSeen
from app.db.session import get_sessionmaker
from app.screens.catalog import Now

router = APIRouter(tags=["feed"])

MAX_IDS = 100  # one page of the feed at most: the selection bar acts on the rows loaded


def seen_condition(person: str) -> ColumnElement[bool]:
    """The feedback `person` has opened, as a condition on `feedback`."""
    return Feedback.id.in_(select(FeedbackSeen.feedback_id).where(FeedbackSeen.person == person))


class SeenMarks(Protocol):
    async def among(self, person: str, ids: Collection[int]) -> set[int]:
        """The feedback among `ids` that `person` has opened."""
        ...

    async def mark(self, person: str, ids: Collection[int], seen: bool, at: datetime) -> None:
        """Marks them opened (`seen`) or not; an id of no feedback is ignored."""
        ...


class SqlSeenMarks:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def among(self, person: str, ids: Collection[int]) -> set[int]:
        if not ids:
            return set()
        query = select(FeedbackSeen.feedback_id).where(
            FeedbackSeen.person == person, FeedbackSeen.feedback_id.in_(sorted(ids))
        )
        async with self._sessions() as session:
            return set((await session.execute(query)).scalars())

    async def mark(self, person: str, ids: Collection[int], seen: bool, at: datetime) -> None:
        wanted = sorted(set(ids))
        statement: Executable
        if seen:
            # from the feedback table: an id of no feedback adds no row (and no foreign-key error)
            rows = select(literal(person), Feedback.id, literal(at)).where(Feedback.id.in_(wanted))
            statement = (
                insert(FeedbackSeen)
                .from_select(["person", "feedback_id", "seen_at"], rows)
                .on_conflict_do_nothing(index_elements=[FeedbackSeen.person, FeedbackSeen.feedback_id])
            )
        else:
            statement = delete(FeedbackSeen).where(
                FeedbackSeen.person == person, FeedbackSeen.feedback_id.in_(wanted)
            )
        async with self._sessions() as session, session.begin():
            await session.execute(statement)


def get_seen_marks() -> SeenMarks:
    return SqlSeenMarks(get_sessionmaker())


Marks = Annotated[SeenMarks, Depends(get_seen_marks)]


class SeenBody(BaseModel):
    ids: list[Annotated[int, Field(ge=1)]] = Field(min_length=1, max_length=MAX_IDS)
    seen: bool


@router.put("/feed/seen", status_code=204)
async def mark_seen(body: SeenBody, marks: Marks, at: Now) -> Response:
    """Marks feedback opened (`seen: true`) or not (« Marquer comme non lu ») for the acting person."""
    await marks.mark(acting_user(), body.ids, body.seen, at)
    return Response(status_code=204)
