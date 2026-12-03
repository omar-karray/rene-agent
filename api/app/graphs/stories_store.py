"""What the `stories` graph reads and writes in Postgres (T6.4), behind a Protocol the tests fake.

- `request`: a feature request (T4.4) as the draft step reads it: its title, its description, its theme's user
  problem, and its evidence, the members closest to the theme's centroid first (no theme: in id order), each
  with its channel, its account's segment and its `suspicious_instruction` flag (the draft never shows those).
  It also says whether the request is mostly bugs: a bug goes to severity triage, never into a story.
- `story` rows: created by the draft with the graph's `thread_id`, updated by the PO's decision and the push.
- `run` rows: each invocation of the graph (the draft, each resume) is a run, with its steps and calls.
"""

from collections import Counter
from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Account, Evidence, FeatureRequest, Feedback, Run, Story, Theme
from app.domain.story import UserStory
from app.graphs.stories_draft import StoryEvidence, StoryRequest

GRAPH_NAME = "stories"
Status = Literal["draft", "approved", "pushed", "rejected"]


class FeatureNotFound(LookupError):
    pass


class FeatureForStory(BaseModel):
    """A feature request ready to draft from, and whether it is a bug cluster (no story)."""

    model_config = ConfigDict(frozen=True)

    feature_request_id: int
    request: StoryRequest
    bugs: bool


class StoryRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    feature_request_id: int
    thread_id: str
    status: Status
    story: UserStory
    plane_issue_id: str | None = None


def mostly_bugs(kinds: list[str | None]) -> bool:
    """Bugs a strict majority of the evidence: the same rule as prioritize's stand-ins (T5.2)."""
    return Counter(kinds)["bug"] * 2 > len(kinds)


class StoriesStore(Protocol):
    async def request(self, feature_request_id: int) -> FeatureForStory: ...

    async def create_story(self, feature_request_id: int, thread_id: str, story: UserStory) -> int: ...

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
    ) -> None: ...

    async def get_story(self, story_id: int) -> StoryRecord | None: ...

    async def start_run(self, at: datetime, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None: ...


class SqlStoriesStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def request(self, feature_request_id: int) -> FeatureForStory:
        async with self._sessions() as session:
            feature = await session.get(FeatureRequest, feature_request_id)
            if feature is None:
                raise FeatureNotFound(f"feature request {feature_request_id} does not exist")
            theme = await session.get(Theme, feature.theme_id) if feature.theme_id is not None else None
            query = (
                select(
                    Feedback.id,
                    Feedback.channel,
                    Account.segment,
                    Feedback.raw_text,
                    Feedback.suspicious_instruction,
                    Feedback.kind,
                )
                .join(Evidence, Evidence.feedback_id == Feedback.id)
                .outerjoin(Account, Account.id == Feedback.account_id)
                .where(Evidence.feature_request_id == feature_request_id)
            )
            if theme is not None:
                query = query.order_by(Feedback.embedding.cosine_distance(theme.centroid), Feedback.id)
            else:
                query = query.order_by(Feedback.id)
            rows = (await session.execute(query)).all()
        if not rows:
            raise FeatureNotFound(f"feature request {feature_request_id} has no evidence")
        evidence = tuple(
            StoryEvidence.model_validate(  # channel and segment validated against the vocabulary
                {"id": str(i), "channel": c, "segment": s, "text": t, "suspicious": bool(flag)}
            )
            for i, c, s, t, flag, _ in rows
        )
        request = StoryRequest(
            title=feature.title,
            description=feature.description,
            user_problem=theme.user_problem if theme is not None else "",
            evidence=evidence,
        )
        return FeatureForStory(
            feature_request_id=feature_request_id,
            request=request,
            bugs=mostly_bugs([kind for *_, kind in rows]),
        )

    async def create_story(self, feature_request_id: int, thread_id: str, story: UserStory) -> int:
        async with self._sessions() as session, session.begin():
            row = Story(
                feature_request_id=feature_request_id,
                payload=story.model_dump(mode="json"),
                thread_id=thread_id,
            )
            session.add(row)
            await session.flush()
            return row.id

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
    ) -> None:
        values: dict[str, Any] = {}
        if story is not None:
            values["payload"] = story.model_dump(mode="json")
        if status is not None:
            values["status"] = status
        if plane_issue_id is not None:
            values["plane_issue_id"] = plane_issue_id
        if values:
            async with self._sessions() as session, session.begin():
                await session.execute(update(Story).where(Story.id == story_id).values(**values))

    async def get_story(self, story_id: int) -> StoryRecord | None:
        async with self._sessions() as session:
            row = await session.get(Story, story_id)
            if row is None or row.thread_id is None:
                return None
            return StoryRecord(
                id=row.id,
                feature_request_id=row.feature_request_id,
                thread_id=row.thread_id,
                status=row.status.value,
                story=UserStory.model_validate(row.payload),
                plane_issue_id=row.plane_issue_id,
            )

    async def start_run(self, at: datetime, provider: str, model: str) -> int:
        async with self._sessions() as session, session.begin():
            run = Run(graph=GRAPH_NAME, provider=provider, model=model, started_at=at)
            session.add(run)
            await session.flush()
            return run.id

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        async with self._sessions() as session, session.begin():
            await session.execute(update(Run).where(Run.id == run_id).values(finished_at=at, stats=stats))
