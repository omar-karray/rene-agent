"""What the `stories` graph reads and writes in Postgres (T6.4), behind a Protocol the tests fake.

- `request`: a request (T4.4) as the draft step reads it: its title, its description, its theme's user
  problem, and its evidence, the members closest to the theme's centroid first (no theme: in id order), each
  with its channel, its account's segment and its `suspicious_instruction` flag (the draft never shows those).
  It also says whether the request is mostly bugs: a bug goes to severity triage, never into a story.
- `story` rows: created by the draft with the graph's `thread_id`; each later node saves its own result on the
  row (the INVEST verdict, the revised text, the estimate and its points, the PO's decision, the push), so the
  row always matches the thread. `invest` and `estimate` hold the result or a `StepFailure` (why there is
  none): a failed critique or estimate never orphans the story, it reaches the PO without that aid.
- `run` rows: each invocation of the graph (the draft, each resume) is a run, with its steps and calls.
  `drafting_run` finds the one that wrote a story's current text (`app/provenance.py`).
- Activity (ADR-064): the update that marks a story `approved` or `pushed` stages `story.approved` or
  `story.pushed` in its transaction, actor `po` (her decision at the `interrupt()`; the push follows it).
"""

from collections import Counter
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.db import runs
from app.db.models import Account, CustomerRequest, Evidence, Feedback, Run, Story, Theme
from app.domain.activity import NewEvent
from app.domain.changes import shown
from app.domain.estimation import Estimate
from app.domain.invest import InvestVerdict
from app.domain.keys import format_key
from app.domain.story import UserStory
from app.domain.vocabulary import ActivityType
from app.graphs.stories_draft import StoryEvidence, StoryRequest
from app.provenance import RunRow, drafting_run, select_runs

GRAPH_NAME = "stories"
Status = Literal["draft", "approved", "pushed", "rejected"]


class RequestNotFound(LookupError):
    pass


class RequestForStory(BaseModel):
    """A request ready to draft from, and whether it is a bug cluster (no story)."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    request: StoryRequest
    bugs: bool


class StepFailure(BaseModel):
    """Why a story has no INVEST verdict or no estimate: the step's model answer failed after the retry, or
    the provider was lost. Stored in place of the result, shown to the PO."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    failure: str


class StoryRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int
    thread_id: str
    status: Status
    story: UserStory
    plane_issue_id: str | None = None
    points: int | None = None
    invest: InvestVerdict | StepFailure | None = None  # None: drafted before T6.2, or being drafted again
    estimate: Estimate | StepFailure | None = None  # None: drafted before T6.3, or being drafted again


class StoryRow(BaseModel):
    """A story in the list (`GET /stories`): enough to pick one, not the story itself."""

    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int
    thread_id: str
    title: str
    status: Status
    points: int | None
    invest_passed: bool | None  # None: no verdict (failed, or drafted before T6.2)
    plane_issue_id: str | None = None  # the work item it was pushed as (TU.3: the request page links it)


def invest_passed(invest: dict[str, Any] | None) -> bool | None:
    """The verdict's `passed` from the stored column; None when there is no verdict (failed, or none yet)."""
    if invest is None or "passed" not in invest:
        return None
    return bool(invest["passed"])


def mostly_bugs(kinds: list[str | None]) -> bool:
    """Bugs a strict majority of the evidence: the same rule as prioritize's stand-ins (T5.2)."""
    return Counter(kinds)["bug"] * 2 > len(kinds)


class StoriesStore(Protocol):
    async def request(self, request_id: int) -> RequestForStory: ...

    async def create_story(self, request_id: int, thread_id: str, story: UserStory) -> int: ...

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
    ) -> None:
        """None leaves a field as it is. `clear_assessment` sets `invest`, `estimate` and `points` to NULL
        (a new draft is not the story they were about); values given in the same call are then saved."""
        ...

    async def get_story(self, story_id: int) -> StoryRecord | None: ...

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        """Stories with a thread, newest first, optionally of one status and/or of one request."""
        ...

    async def start_run(self, provider: str, model: str) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...

    async def drafting_run(self, story_id: int) -> RunRow | None:
        """The last run that drafted this story's current text (`provenance.drafting_run`); None: none."""
        ...


class SqlStoriesStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def request(self, request_id: int) -> RequestForStory:
        async with self._sessions() as session:
            row = await session.get(CustomerRequest, request_id)
            if row is None:
                raise RequestNotFound(f"request {request_id} does not exist")
            theme = await session.get(Theme, row.theme_id) if row.theme_id is not None else None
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
                .where(Evidence.request_id == request_id)
            )
            if theme is not None:
                query = query.order_by(Feedback.embedding.cosine_distance(theme.centroid), Feedback.id)
            else:
                query = query.order_by(Feedback.id)
            rows = (await session.execute(query)).all()
        if not rows:
            raise RequestNotFound(f"request {request_id} has no evidence")
        evidence = tuple(
            StoryEvidence.model_validate(  # channel and segment validated against the vocabulary
                {"id": str(i), "channel": c, "segment": s, "text": t, "suspicious": bool(flag)}
            )
            for i, c, s, t, flag, _ in rows
        )
        request = StoryRequest(
            title=shown(row.po_title, row.title),  # the PO's own title when she set one (ADR-063)
            description=row.description,
            user_problem=theme.user_problem if theme is not None else "",
            evidence=evidence,
        )
        return RequestForStory(
            request_id=request_id,
            request=request,
            bugs=mostly_bugs([kind for *_, kind in rows]),
        )

    async def create_story(self, request_id: int, thread_id: str, story: UserStory) -> int:
        async with self._sessions() as session, session.begin():
            row = Story(
                request_id=request_id,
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
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
    ) -> None:
        values: dict[str, Any] = {}
        if clear_assessment:
            values |= {"invest": None, "estimate": None, "points": None}
        if invest is not None:
            values["invest"] = invest.model_dump(mode="json")
        if estimate is not None:
            values["estimate"] = estimate.model_dump(mode="json")
        if points is not None:
            values["points"] = points
        if story is not None:
            values["payload"] = story.model_dump(mode="json")
        if status is not None:
            values["status"] = status
        if plane_issue_id is not None:
            values["plane_issue_id"] = plane_issue_id
        if values:
            async with self._sessions() as session, session.begin():
                saved = update(Story).where(Story.id == story_id).values(**values).returning(Story.request_id)
                request_id = (await session.execute(saved)).scalar_one_or_none()
                if request_id is not None and status in TOLD_STATUSES:
                    await stage(session, story_event(status, story_id, request_id, plane_issue_id))

    async def get_story(self, story_id: int) -> StoryRecord | None:
        async with self._sessions() as session:
            row = await session.get(Story, story_id)
            if row is None or row.thread_id is None:
                return None
            return StoryRecord.model_validate(  # the JSONB columns validated back into their models
                {
                    "id": row.id,
                    "request_id": row.request_id,
                    "thread_id": row.thread_id,
                    "status": row.status.value,
                    "story": row.payload,
                    "plane_issue_id": row.plane_issue_id,
                    "points": row.points,
                    "invest": row.invest,
                    "estimate": row.estimate,
                }
            )

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        query = select(Story).where(Story.thread_id.is_not(None)).order_by(Story.id.desc())
        if status is not None:
            query = query.where(Story.status == status)
        if request_id is not None:
            query = query.where(Story.request_id == request_id)
        async with self._sessions() as session:
            rows = (await session.execute(query)).scalars().all()
        return [
            StoryRow(
                id=row.id,
                request_id=row.request_id,
                thread_id=row.thread_id or "",
                title=str(row.payload.get("title", "")),
                status=row.status.value,
                points=row.points,
                invest_passed=invest_passed(row.invest),
                plane_issue_id=row.plane_issue_id,
            )
            for row in rows
        ]

    async def start_run(self, provider: str, model: str) -> int:
        return await runs.start_run(self._sessions, GRAPH_NAME, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)

    async def drafting_run(self, story_id: int) -> RunRow | None:
        mine = await select_runs(
            self._sessions, Run.graph == GRAPH_NAME, Run.stats["story_id"].as_integer() == story_id
        )
        return drafting_run(mine, story_id)


TOLD_STATUSES = frozenset({"approved", "pushed"})  # the statuses an event tells


def story_event(status: Status, story_id: int, request_id: int, plane_issue_id: str | None) -> NewEvent:
    """`story.approved` / `story.pushed`: the story and its request by key; a push keeps Plane's item id."""
    refs = (format_key("story", story_id), format_key("request", request_id))
    data = {"plane_issue_id": plane_issue_id} if plane_issue_id else {}
    kind: ActivityType = "story.pushed" if status == "pushed" else "story.approved"
    return NewEvent(kind, "po", refs=refs, data=data)
