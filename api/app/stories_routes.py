"""Story endpoints (T6.2 to T6.4): draft a story, list and read stories, resume one with the PO's decision.

- `POST /stories/draft {feature_request_id}` drafts, critiques (INVEST, revised at most twice) and estimates,
  then answers once the graph is paused at the review: 201 with the story, its verdict and its estimate,
  `waiting: true`. Synchronous: 3 model calls when the first critique passes, 7 at worst (about 12 s each on
  the local model, plus a retry when an answer is refused). Nothing is written to Plane.
- `GET /stories?status=draft|approved|pushed|rejected`: light rows, newest first, for the stories screen.
- `GET /stories/{id}`: the story as stored, its verdict and estimate (or why there is none), whether it
  waits for the PO, and who wrote it (`generated_by`: the drafting run and its prompts, `graphs/stories.py`).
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
from app.core.embeddings import get_embedder
from app.core.llm import LLMOutputError, LLMUnavailable
from app.core.settings import get_settings
from app.db.checkpointer import open_checkpointer
from app.db.session import get_sessionmaker
from app.domain.estimation import Estimate
from app.domain.invest import InvestVerdict
from app.domain.story import UserStory
from app.graphs.calls import SqlCallSink
from app.graphs.stories import (
    NotAStory,
    NotWaiting,
    ReviewDecision,
    StoriesContext,
    StoryListItem,
    StoryNotFound,
    StoryOutcome,
    check_edits,
    list_stories,
    resume_story,
    start_story,
    story_provenance,
    waiting_story,
)
from app.graphs.stories_critic import StoryCritic
from app.graphs.stories_draft import StoryDrafter
from app.graphs.stories_estimate import StoryEstimator
from app.graphs.stories_store import FeatureNotFound, SqlStoriesStore, Status, StepFailure
from app.llm_routes import Router
from app.provenance import GeneratedBy
from app.seed.world import load_world
from app.storage_routes import StorageDep

router = APIRouter(prefix="/stories", tags=["stories"])


class StoriesRuntime:
    """The process-wide pieces of the stories graph: the checkpointer (opened once, on first use), and the
    drafter, critic and estimator (the canon's prompts, rendered once; the estimator embeds the reference
    stories on its first estimate, with the in-process embedding model)."""

    def __init__(self) -> None:
        self._stack = AsyncExitStack()
        self._saver: BaseCheckpointSaver[Any] | None = None
        self._lock = asyncio.Lock()
        world = load_world(get_settings().repo_dir / "seed" / "world")
        self.drafter = StoryDrafter.from_world(world)
        self.critic = StoryCritic.from_world(world)
        self.estimator = StoryEstimator.from_world(world, get_embedder)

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
        critic=runtime.critic,
        estimator=runtime.estimator,
        plane=lambda: PlaneClient.from_settings(settings),
        exports=storage,
        checkpointer=await runtime.checkpointer(),
        project=settings.plane_project,
        calls=SqlCallSink(get_sessionmaker()),
    )


Ctx = Annotated[StoriesContext, Depends(get_stories_context)]


class DraftRequest(BaseModel):
    feature_request_id: int


class StoryView(BaseModel):
    """A story as stored. `invest` / `estimate` null with a `…_failure`: the step failed and the story reached
    the PO without it; null with no failure: a story drafted before T6.2 / T6.3."""

    story_id: int
    feature_request_id: int
    status: Status
    waiting: bool
    story: UserStory
    invest: InvestVerdict | None = None
    invest_failure: str | None = None
    estimate: Estimate | None = None
    estimate_failure: str | None = None
    plane_issue_id: str | None = None
    generated_by: GeneratedBy | None = None  # the run that drafted the text; None: no run recorded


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


@router.get("")
async def stories(ctx: Ctx, status: Status | None = None) -> list[StoryListItem]:
    """The stories, newest first, optionally of one status; `waiting` says which wait for the PO."""
    return await list_stories(ctx, status)


@router.get("/{story_id}")
async def get_story(story_id: int, ctx: Ctx) -> StoryView:
    try:
        record, waiting = await waiting_story(ctx, story_id)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    invest, estimate = record.invest, record.estimate
    return StoryView(
        story_id=record.id,
        feature_request_id=record.feature_request_id,
        status=record.status,
        waiting=waiting,
        story=record.story,
        invest=None if isinstance(invest, StepFailure) else invest,
        invest_failure=invest.failure if isinstance(invest, StepFailure) else None,
        estimate=None if isinstance(estimate, StepFailure) else estimate,
        estimate_failure=estimate.failure if isinstance(estimate, StepFailure) else None,
        plane_issue_id=record.plane_issue_id,
        generated_by=await story_provenance(ctx, record.id, invest, estimate),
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
