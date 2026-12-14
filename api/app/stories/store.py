"""What the story graph reads and writes of stories and runs in Postgres (S2), behind a Protocol the tests
fake (`tests/stories/support/fakes.py`). What a draft reads of the request is `basis/store.py`'s (S1).

- `story` rows: created by the draft with the graph's `thread_id`, the run that drafted it (`drafted_run_id`),
  the batch that started it (`batch_run_id`) and what it read (`basis`); each later node saves its own result
  on the row (the INVEST verdict, the revised text, the estimate and its points, the PO's decision, the push
  or the push's error), so the row always matches the thread. `invest` and `estimate` hold the result or a
  `StepFailure`.
- A failed push keeps the story `approved` with `push_error`; a later successful push clears it (D6).
- The PO's edit at the review (`edit_story`, rev 2, ADR-114): the PO's words, and their points when they set
  them (ADR-127: René's estimate stays in `estimate`), saved while the story waits or stays set aside.
- « Laisser de côté » (ADR-127, 0038): status `set_aside`, kept and editable; « Reprendre » (`take_back`)
  puts it back to `draft`, waiting for the PO again.
- A soft delete (`delete_story`, rev 2, ADR-114): `deleted_at` on a draft or a set-aside story only (an SQL
  guard, beside the `deleted_unsent` CHECK); `restore_story` clears it while the story still has its request
  (`live_has_request`). A deleted story leaves every list here (`list_stories`, `set_aside_request_ids`);
  `get_story` still reads it by id, marked, so the runner can refuse it and a screen can say it is gone.
- Activity (ADR-064): `story.drafted` (actor `rene`, or `pipeline` in a batch), `story.approved`,
  `story.set_aside`, `story.taken_back`, `story.edited`, `story.deleted` and `story.restored` (actor `po`),
  `story.pushed` and `story.push_failed`, each staged in the write's transaction. `story.rejected` is no
  longer written (0038): the feed keeps its old rows.
- `list_stories` reads each row's request title (the PO's when they set one) and when its current text was
  drafted (the drafting run's start), for the Stories list's rows.
- `set_aside_request_ids`: the requests whose latest live story the PO set aside (the batch skips them,
  S3/S5).
- A bug's sheet shares the table (`kind = bug`, ADR-123) and is never a story here: every read and write keeps
  `STORIES` (`get_story` answers None for a sheet's id); the sheet's own store is `bugs/store.py`.
- Runs: a story's invocation is a run of graph `stories`; a batch is a run of graph `draft_stories` (S3),
  opened with `start_run(…, graph=)`. `open_runs` names the runs going on among some graphs (a batch waits
  for the runs that use the model), `last_run` the latest run of a graph (the latest batch's report).

The names René's draft-story tool imports (`Status`, `StoryRow`, `RequestNotFound`, `NotAStory`) keep v1's
shapes: `tests/stories/test_packages_contract.py` pins them.
"""

from collections.abc import Callable, Collection, Sequence
from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, func, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.activity.log import stage
from app.changes.shown import request_title
from app.core.clock import now
from app.db import runs
from app.db.models import CustomerRequest, Run, Story, StoryKind, StoryStatus
from app.db.story_kinds import STORIES
from app.domain.activity import NewEvent
from app.domain.keys import format_key
from app.domain.vocabulary import ActivityActor, ActivityType, WrittenBy
from app.screens.provenance import RunRow, load_runs
from app.stories.estimation.scale import Estimate
from app.stories.model import StoryBasis, UserStory
from app.stories.review.invest import InvestVerdict
from app.stories.written_by import StoryField, edited_fields, title_by, title_by_po

GRAPH_NAME = "stories"
Status = Literal["draft", "approved", "pushed", "set_aside"]


class RequestNotFound(LookupError):
    pass


class NotAStory(ValueError):
    """The request is a bug (`request.kind == bug`, D4): severity triage, not a story."""


class StepFailure(BaseModel):
    """Why a story has no INVEST verdict or no estimate: the step's model answer failed after the retry, or
    the provider was lost. Stored in place of the result, shown to the PO."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    failure: str


class StoryRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int | None  # None only on a deleted story whose request was deleted after it (0029)
    thread_id: str
    status: Status
    story: UserStory
    plane_issue_id: str | None = None
    points: int | None = None
    invest: InvestVerdict | StepFailure | None = None  # None: being drafted again
    estimate: Estimate | StepFailure | None = None  # None: being drafted again
    basis: StoryBasis | None = None  # None: drafted before TV.1
    push_error: str | None = None
    drafted_run_id: int | None = None
    batch_run_id: int | None = None
    parent_story_id: int | None = None
    deleted_at: datetime | None = None  # soft-deleted (rev 2, ADR-114): out of every list, no decision
    title_by: WrittenBy | None = None  # « po » while the PO's title edit stands (`written_by.py`)


class StoryRow(BaseModel):
    """A story in the list (`GET /stories`): enough to pick one, not the story itself."""

    model_config = ConfigDict(frozen=True)

    id: int
    request_id: int
    thread_id: str
    title: str
    status: Status
    points: int | None
    invest_passed: bool | None  # None: no verdict (failed)
    plane_issue_id: str | None = None  # the work item it was pushed as
    push_error: str | None = None  # approved, the push failed: « Validée, envoi à reprendre »
    batch_run_id: int | None = None
    drafted_at: datetime | None = None  # the start of the run that wrote the current text
    request_title: str | None = None  # the request's shown title (`changes.shown.request_title`)
    title_by: WrittenBy | None = None  # « po » while the PO's title edit stands (`written_by.py`)


class StoriesStore(Protocol):
    async def create_story(
        self,
        request_id: int,
        thread_id: str,
        story: UserStory,
        basis: StoryBasis,
        *,
        drafted_run_id: int,
        batch_run_id: int | None = None,
    ) -> int:
        """A `draft` row, with `story.drafted` staged."""
        ...

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        basis: StoryBasis | None = None,
        drafted_run_id: int | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        plane_ref: str | None = None,
        push_error: str | None = None,
        clear_push_error: bool = False,
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
        redrafted: bool = False,
    ) -> None:
        """None leaves a field as it is. `clear_assessment` sets `invest`, `estimate` and `points` to NULL (a
        new draft is not the story they were about); values given in the same call are then saved.
        `redrafted`: a regenerate wrote the text again, told as `story.drafted` (actor `rene`, `again`).
        `plane_ref`: the work item's key (« CAD-12 »), told by `story.pushed` (René's line), not stored."""
        ...

    async def edit_story(
        self,
        story_id: int,
        story: UserStory,
        *,
        invest: InvestVerdict | None = None,
        estimate: Estimate | None = None,
        points: int | None = None,
    ) -> None:
        """The PO's words saved at the review, with `story.edited` staged (the parts changed, « points »
        among them when the PO's `points` differ from the stored ones); `invest` and `estimate`, when given,
        replace the stored ones (the graph marks them stale)."""
        ...

    async def take_back(self, story_id: int) -> None:
        """« Reprendre »: a set-aside story back to `draft`, with `story.taken_back` staged; nothing for a
        story in another status."""
        ...

    async def delete_story(self, story_id: int) -> bool:
        """Marks a live draft or set-aside story deleted, with `story.deleted` staged; False when no row was
        marked (no such story, deleted already, or approved or sent)."""
        ...

    async def restore_story(self, story_id: int) -> bool:
        """Clears a deleted story's mark while it still has its request, with `story.restored` staged; False
        when none was restored."""
        ...

    async def get_story(self, story_id: int) -> StoryRecord | None:
        """A story with a thread, by id: a deleted one too (`deleted_at`)."""
        ...

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        """Live stories with a thread, newest first, optionally of one status and/or of one request."""
        ...

    async def set_aside_request_ids(self) -> set[int]:
        """The requests whose newest live story (with a thread) the PO set aside."""
        ...

    async def start_run(self, provider: str, model: str, graph: str = GRAPH_NAME) -> int: ...

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None: ...

    async def run_row(self, run_id: int) -> RunRow | None:
        """A run by id: the one that drafted a story (`story.drafted_run_id`, its provenance chip), or a
        batch (its report)."""
        ...

    async def open_runs(self, graphs: Collection[str]) -> list[str]:
        """The runs of these graphs going on, whichever process runs them, as « analyze #12 » (ADR-056)."""
        ...

    async def last_run(self, graph: str) -> RunRow | None:
        """The latest run of a graph (the latest batch), None when there is none."""
        ...


def invest_passed(invest: dict[str, Any] | None) -> bool | None:
    """The verdict's `passed` from the stored column; None when there is no verdict (failed, or none yet)."""
    if invest is None or "passed" not in invest:
        return None
    return bool(invest["passed"])


Told = Status | Literal["drafted", "edited", "taken_back", "deleted", "restored", "push_failed"]
EVENT_OF: dict[str, ActivityType] = {  # a story event's type, by what it tells
    "drafted": "story.drafted",
    "approved": "story.approved",
    "set_aside": "story.set_aside",
    "taken_back": "story.taken_back",
    "pushed": "story.pushed",
    "edited": "story.edited",
    "deleted": "story.deleted",
    "restored": "story.restored",
    "push_failed": "story.push_failed",
}
TOLD_STATUSES = frozenset({"approved", "pushed", "set_aside"})  # the status changes `update_story` tells


def story_event(
    told: Told,
    story_id: int,
    request_id: int | None,
    plane_issue_id: str | None = None,
    actor: ActivityActor = "po",
    plane_ref: str | None = None,
    fields: Sequence[StoryField] = (),
    again: bool = False,
) -> NewEvent:
    """`story.<told>`: the story and its request by key (only a story deleted with its request has none); a
    push keeps Plane's item id and key (« CAD-12 », a key, never text). The PO approves, sets aside, takes
    back, edits and deletes; the push follows the PO's approval, and a failed one is told too; René drafts
    (`pipeline` when a batch started the draft), and drafts again on a regenerate (`again`). An edit names
    the parts it changed (`fields`, `written_by.edited_fields`), which is how a story's `title_by` is read."""
    refs: tuple[str, ...] = (format_key("story", story_id),)
    if request_id is not None:
        refs += (format_key("request", request_id),)
    data: dict[str, Any] = {"plane_issue_id": plane_issue_id} if plane_issue_id else {}
    if plane_ref:
        data["plane_ref"] = plane_ref
    if fields:
        data["fields"] = list(fields)
    if again:
        data["again"] = True
    return NewEvent(EVENT_OF[told], actor, refs=refs, data=data)


def drafted_by(run_id: int | None) -> ColumnElement[int | None] | None:
    """A stored story's drafting run, as `title_by_po` reads it (None: none)."""
    return None if run_id is None else literal(run_id)


LIVE = Story.deleted_at.is_(None)  # every list and count reads live stories only (ADR-114)
DELETABLE = (StoryStatus.DRAFT, StoryStatus.SET_ASIDE)  # never one approved or sent (`deleted_unsent`)


class SqlStoriesStore:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], clock: Callable[[], datetime] = now
    ) -> None:
        self._sessions = sessions
        self._clock = clock  # the demo clock (`DEMO_NOW`, rule 13): what a delete is dated

    async def create_story(
        self,
        request_id: int,
        thread_id: str,
        story: UserStory,
        basis: StoryBasis,
        *,
        drafted_run_id: int,
        batch_run_id: int | None = None,
    ) -> int:
        async with self._sessions() as session, session.begin():
            row = Story(
                request_id=request_id,
                payload=story.model_dump(mode="json"),
                thread_id=thread_id,
                basis=basis.model_dump(mode="json"),
                drafted_run_id=drafted_run_id,
                batch_run_id=batch_run_id,
            )
            session.add(row)
            await session.flush()
            actor: ActivityActor = "pipeline" if batch_run_id is not None else "rene"
            await stage(session, story_event("drafted", row.id, request_id, actor=actor))
            return row.id

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        basis: StoryBasis | None = None,
        drafted_run_id: int | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        plane_ref: str | None = None,
        push_error: str | None = None,
        clear_push_error: bool = False,
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
        redrafted: bool = False,
    ) -> None:
        values: dict[str, Any] = {}
        if clear_assessment:
            values |= {"invest": None, "estimate": None, "points": None}
        if clear_push_error:
            values["push_error"] = None
        given: dict[str, Any] = {
            "payload": None if story is None else story.model_dump(mode="json"),
            "basis": None if basis is None else basis.model_dump(mode="json"),
            "drafted_run_id": drafted_run_id,
            "status": status,
            "plane_issue_id": plane_issue_id,
            "push_error": push_error,
            "invest": None if invest is None else invest.model_dump(mode="json"),
            "estimate": None if estimate is None else estimate.model_dump(mode="json"),
            "points": points,
        }
        values |= {column: value for column, value in given.items() if value is not None}
        if not values:
            return
        async with self._sessions() as session, session.begin():
            saved = (
                update(Story)
                .where(Story.id == story_id, STORIES)
                .values(**values)
                .returning(Story.request_id)
            )
            found = (await session.execute(saved)).one_or_none()
            if found is None:
                return
            if status in TOLD_STATUSES:  # the graph sets each status once
                told = story_event(status, story_id, found.request_id, plane_issue_id, plane_ref=plane_ref)
                await stage(session, told)
            if push_error is not None:
                await stage(session, story_event("push_failed", story_id, found.request_id))
            if redrafted:
                again = story_event("drafted", story_id, found.request_id, actor="rene", again=True)
                await stage(session, again)

    async def edit_story(
        self,
        story_id: int,
        story: UserStory,
        *,
        invest: InvestVerdict | None = None,
        estimate: Estimate | None = None,
        points: int | None = None,
    ) -> None:
        values: dict[str, Any] = {"payload": story.model_dump(mode="json")}
        if invest is not None:
            values["invest"] = invest.model_dump(mode="json")
        if estimate is not None:
            values["estimate"] = estimate.model_dump(mode="json")
        if points is not None:
            values["points"] = points
        stored = select(Story.payload, Story.points).where(Story.id == story_id, STORIES).with_for_update()
        async with self._sessions() as session, session.begin():
            before = (await session.execute(stored)).one_or_none()
            if before is None:
                return
            saved = (
                update(Story)
                .where(Story.id == story_id, STORIES)
                .values(**values)
                .returning(Story.request_id)
            )
            found = (await session.execute(saved)).one_or_none()
            if found is not None:
                fields = edited_fields(UserStory.model_validate(before.payload), story, before.points, points)
                await stage(session, story_event("edited", story_id, found.request_id, fields=fields))

    async def take_back(self, story_id: int) -> None:
        taken = (
            update(Story)
            .where(Story.id == story_id, STORIES, Story.status == StoryStatus.SET_ASIDE)
            .values(status=StoryStatus.DRAFT)
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(taken)).one_or_none()
            if found is not None:
                await stage(session, story_event("taken_back", story_id, found.request_id))

    async def delete_story(self, story_id: int) -> bool:
        marked = (
            update(Story)
            .where(Story.id == story_id, STORIES, LIVE, Story.status.in_(DELETABLE))
            .values(deleted_at=self._clock())
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(marked)).one_or_none()
            if found is None:
                return False
            await stage(session, story_event("deleted", story_id, found.request_id))
            return True

    async def restore_story(self, story_id: int) -> bool:
        cleared = (
            update(Story)
            .where(
                Story.id == story_id, STORIES, Story.deleted_at.is_not(None), Story.request_id.is_not(None)
            )
            .values(deleted_at=None)
            .returning(Story.request_id)
        )
        async with self._sessions() as session, session.begin():
            found = (await session.execute(cleared)).one_or_none()
            if found is None:
                return False
            await stage(session, story_event("restored", story_id, found.request_id))
            return True

    async def get_story(self, story_id: int) -> StoryRecord | None:
        async with self._sessions() as session:
            row = await session.get(Story, story_id)
            if row is None or row.thread_id is None or row.kind != StoryKind.STORY:  # a sheet: `bugs/store`
                return None
            edited_title = title_by_po(literal(row.id), drafted_by(row.drafted_run_id))
            edited = await session.scalar(select(edited_title))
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
                    "basis": row.basis,
                    "push_error": row.push_error,
                    "drafted_run_id": row.drafted_run_id,
                    "batch_run_id": row.batch_run_id,
                    "parent_story_id": row.parent_story_id,
                    "deleted_at": row.deleted_at,
                    "title_by": title_by(bool(edited)),
                }
            )

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        query = (
            select(Story, Run.started_at, request_title(), title_by_po(Story.id, Story.drafted_run_id))
            .join(CustomerRequest, CustomerRequest.id == Story.request_id)
            .outerjoin(Run, Run.id == Story.drafted_run_id)
            .where(STORIES, Story.thread_id.is_not(None), LIVE)
            .order_by(Story.id.desc())
        )
        if status is not None:
            query = query.where(Story.status == status)
        if request_id is not None:
            query = query.where(Story.request_id == request_id)
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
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
                push_error=row.push_error,
                batch_run_id=row.batch_run_id,
                drafted_at=drafted_at,
                request_title=shown_title,
                title_by=title_by(edited),
            )
            for row, drafted_at, shown_title, edited in rows
            if row.request_id is not None  # a live story always has one (`live_has_request`)
        ]

    async def set_aside_request_ids(self) -> set[int]:
        newest = (  # one row per request: its newest live story with a thread, as `list_stories` lists them
            select(Story.request_id, Story.status)
            .where(STORIES, Story.thread_id.is_not(None), LIVE)
            .distinct(Story.request_id)
            .order_by(Story.request_id, Story.id.desc())
        )
        async with self._sessions() as session:
            rows = (await session.execute(newest)).tuples().all()
        return {
            request_id
            for request_id, status in rows
            if status == StoryStatus.SET_ASIDE and request_id is not None  # a live story has one
        }

    async def start_run(self, provider: str, model: str, graph: str = GRAPH_NAME) -> int:
        return await runs.start_run(self._sessions, graph, provider, model)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await runs.finish_run(self._sessions, run_id, stats)

    async def run_row(self, run_id: int) -> RunRow | None:
        return (await load_runs(self._sessions, [run_id])).get(run_id)

    async def open_runs(self, graphs: Collection[str]) -> list[str]:
        return await runs.open_runs(self._sessions, graphs)

    async def last_run(self, graph: str) -> RunRow | None:
        async with self._sessions() as session:
            last = (await session.execute(select(func.max(Run.id)).where(Run.graph == graph))).scalar()
        return None if last is None else (await load_runs(self._sessions, [last])).get(last)
