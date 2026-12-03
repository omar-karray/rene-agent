"""Story endpoints (T6.4): draft a story, read it, and resume it with the PO's decision.

- `POST /stories/draft {feature_request_id}` drafts (one model call, seconds on the local model) and
  answers once the graph is paused at the review: 201 with the story, `waiting: true`. Nothing is written
  to Plane.
- `GET /stories/{id}`: the story as stored, and whether it waits for the PO.
- `POST /stories/{id}/resume {action, story?}`: `approve` (as drafted, or with the PO's edited story),
  `reject` or `regenerate`. Only a waiting story can be decided (409 otherwise): the push to Plane happens
  here and only here.

The graph's checkpointer (Postgres, `app/db/checkpointer.py`) is opened on the first story request and
closed with the API (`close_stories_runtime` in the lifespan): the other endpoints and the tests never need
its pool.
"""

import asyncio
from contextlib import AsyncExitStack
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel

from app.connectors.plane import PlaneClient
from app.core.clock import now
from app.core.llm import LLMOutputError, LLMUnavailable
from app.core.settings import get_settings
from app.db.checkpointer import open_checkpointer
from app.db.session import get_sessionmaker
from app.domain.story import UserStory
from app.graphs.calls import SqlCallSink
from app.graphs.stories import (
    NotAStory,
    NotWaiting,
    ReviewDecision,
    StoriesContext,
    StoryNotFound,
    StoryOutcome,
    check_edits,
    resume_story,
    start_story,
    waiting_story,
)
from app.graphs.stories_draft import StoryDrafter
from app.graphs.stories_store import FeatureNotFound, SqlStoriesStore, Status
from app.llm_routes import Router
from app.seed.world import load_world
from app.storage_routes import StorageDep

router = APIRouter(prefix="/stories", tags=["stories"])


class StoriesRuntime:
    """The process-wide pieces of the stories graph: the checkpointer (opened once, on first use) and the
    drafter (the canon's prompt, rendered once)."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._saver: BaseCheckpointSaver[Any] | None = None
        self._lock = asyncio.Lock()
        settings = get_settings()
        self.drafter = StoryDrafter.from_world(load_world(settings.repo_dir / "seed" / "world"))

    async def checkpointer(self) -> BaseCheckpointSaver[Any]:
        async with self._lock:
            if self._saver is not None:
                return self._saver
            url = get_settings().database_url.get_secret_value()
            saver = await self._stack.enter_async_context(open_checkpointer(url))
            self._saver = saver
            return saver

    async def close(self) -> None:
        await self._stack.aclose()
        self._saver = None


@lru_cache
def get_stories_runtime() -> StoriesRuntime:
    return StoriesRuntime()


async def close_stories_runtime() -> None:
    if get_stories_runtime.cache_info().currsize:
        await get_stories_runtime().close()


async def get_stories_context(llm: Router, storage: StorageDep) -> StoriesContext:
    """The live dependencies (the tests override this with fakes)."""
    settings = get_settings()
    runtime = get_stories_runtime()
    return StoriesContext(
        router=llm,
        store=SqlStoriesStore(get_sessionmaker()),
        drafter=runtime.drafter,
        plane=lambda: PlaneClient.from_settings(settings),
        exports=storage,
        checkpointer=await runtime.checkpointer(),
        clock=lambda: now(settings),
        project=settings.plane_project,
        calls=SqlCallSink(get_sessionmaker()),
    )


Ctx = Annotated[StoriesContext, Depends(get_stories_context)]


class DraftRequest(BaseModel):
    feature_request_id: int


class StoryView(BaseModel):
    story_id: int
    feature_request_id: int
    status: Status
    waiting: bool
    story: UserStory
    plane_issue_id: str | None = None


def _model_error(e: Exception) -> HTTPException:
    if isinstance(e, LLMUnavailable):
        return HTTPException(status_code=503, detail=f"model unreachable: {e}")
    return HTTPException(status_code=502, detail=f"invalid model answer after the retry: {e}")


@router.post("/draft", status_code=201)
async def draft_story(body: DraftRequest, ctx: Ctx) -> StoryOutcome:
    """Drafts a story and pauses for the PO's review; nothing is written to Plane."""
    try:
        return await start_story(ctx, body.feature_request_id)
    except FeatureNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotAStory as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except (LLMUnavailable, LLMOutputError) as e:
        raise _model_error(e) from e


@router.get("/{story_id}")
async def get_story(story_id: int, ctx: Ctx) -> StoryView:
    try:
        record, waiting = await waiting_story(ctx, story_id)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    return StoryView(
        story_id=record.id,
        feature_request_id=record.feature_request_id,
        status=record.status,
        waiting=waiting,
        story=record.story,
        plane_issue_id=record.plane_issue_id,
    )


@router.post("/{story_id}/resume")
async def resume(story_id: int, decision: ReviewDecision, ctx: Ctx) -> StoryOutcome:
    """The PO's decision: approve (pushes to Plane), reject, or regenerate (a new draft, waits again)."""
    try:
        check_edits(decision, ctx.drafter.persona_ids)
    except ValueError as e:  # an edit the canon refuses (persona)
        raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        return await resume_story(ctx, story_id, decision)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotWaiting as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except (LLMUnavailable, LLMOutputError) as e:  # regenerate
        raise _model_error(e) from e
