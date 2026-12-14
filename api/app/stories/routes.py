"""Story endpoints (T6.2 to T6.4, stories v2 since TV.1 S2): draft a story, list and read stories, resume one
with the PO's decision, retry a failed push. The graph and its rules are `app/stories/`; this module maps them
to HTTP.

- `POST /stories/draft {request_id}` drafts, critiques (INVEST, revised at most twice) and estimates, then
  answers once the graph is paused at the review: 201 with the story, its verdict and its estimate,
  `waiting: true`. Synchronous: 3 model calls when the first critique passes, 7 at worst. Nothing is written
  to Plane. One draft per request at a time (D7): a request with a draft running joins it, one with a draft
  waiting gets that draft back, whether the page, René or a batch asked; `another: true` drafts a new story
  beside the waiting ones (rev 2, ADR-114: a request may hold several).
- `GET /stories?status=draft|approved|pushed|set_aside&request_id=`: light rows, newest first, for the
  stories screen; `request_id` keeps the stories of one request (a request's page lists them). An approved
  story with a `push_error` is « Validée, envoi à reprendre ». Each row carries what the list shows and
  filters on: its request's title, when its text was drafted, whether code suggests a split, and once sent
  its work item's reference (`plane_ref`, from the backlog snapshot; Plane is read only when a row was sent).
  The views' counts and the filters are the screen's, on these rows.
- `GET /stories/{id}`: the story as stored, its verdict and estimate (or why there is none), whether it waits
  for the PO, who wrote it (`generated_by`), the theme problem it solves, the needs it cites with their
  channel and account and code's counts of them (`needs`, `counts`), the retours its request gained since the
  draft while it waits (`new_since_draft`, `new_feedback_ids`; `stories/evidence.py`), and, while it waits,
  exactly what Plane would receive (`plane_preview`: labels, priority, parent). Once pushed, the work item's
  reference (`plane_ref`) and page (`plane_url`), from the backlog snapshot (`app/backlog/work_items.py`; null
  while Plane cannot be read). Plane is not read for a story not pushed.
- `POST /stories/{id}/resume {action, story?, points?}`: `approve` (as drafted, or with the PO's edited story
  and points), `set_aside` (« Laisser de côté », ADR-127: kept and editable), `take_back` (« Reprendre »: it
  waits again), `regenerate`, or `edit` with the PO's story, points or both (rev 2, ADR-114: saved, and the
  story stays where it was; nothing is sent). A draft waiting takes `approve`, `set_aside`, `regenerate` and
  `edit`; a set-aside story `take_back` and `edit` (`runner.ACTIONS`); anything else is 409, a deleted
  story included: the push to Plane happens after an approval and only after it. A push that fails answers
  200 with the story `approved` and its `push_error`.
- `GET /stories/{id}` also serves, for the marked edit (ADR-127 rule 5), René's last text while the PO's
  words stand (`story_rene`, from the story's own thread) and the points now (`points`, the PO's when they
  set them; René's in `estimate.points`).
- `DELETE /stories/{id}` (rev 2, ADR-114): a soft delete of a draft or a set-aside story; it leaves every list
  and its thread stays parked. 409 for a story approved or sent to Plane, or still being drafted, with the
  reason.
  `POST /stories/{id}/restore` is its undo; 409 once its request was deleted after it (« sans demande »).
  `GET /stories/{id}` still reads a deleted story, marked `deleted_at`, waiting for nothing.
- `POST /stories/{id}/push`: retries the failed push of an approved story, on the same thread from the node
  that failed (D6); 409 when there is none to retry. One work item, never two.
- `POST /stories/batch {n, lens?, include_set_aside?, trigger?}` (S3): drafts the top N features of the plan
  in the background (`draft_stories`), each its own story waiting for the PO; 202 with the run id at once, the
  live trace at `GET /runs/{id}/trace`. 409 while another run that uses the model is open (an analysis, a
  prioritization, a story draft, a chat turn, another batch) or a reset runs; 422 on an unknown lens. Nothing
  is approved and nothing is written to Plane: approval stays one story at a time (decision 13).
- `GET /stories/batch/{run_id}`: that batch's report (`BatchReport`: each request drafted, skipped with its
  reason, or failed), `running` with the requests done so far while it goes on; `GET /stories/batch`: the
  latest batch's. 404 when there is none.

The graph's checkpointer is the API's shared one (Postgres, `app/db/checkpointer.py`), opened on the first
request that needs it and closed with the API: the other endpoints and the tests never need its pool.
"""

import logging
from functools import lru_cache, partial
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import SnapshotCache
from app.backlog.work_items import snapshot_refs, work_item_link
from app.connectors.plane import PlaneClient
from app.core.embeddings import get_embedder
from app.core.llm import LLMOutputError, LLMRouter, LLMUnavailable, ProviderLimit
from app.core.llm.limits import limit_detail
from app.core.pii_sources import live_pseudonymizer
from app.core.settings import Settings, get_settings
from app.db.checkpointer import shared_checkpointer
from app.db.session import get_sessionmaker
from app.platform.llm import Router
from app.platform.storage import StorageDep
from app.prioritization.context import live_context
from app.prioritization.ranking import current_plan
from app.prioritization.rules.plan import Plan
from app.prioritization.rules.scoring import MoSCoW
from app.runtime.calls import SqlCallSink
from app.runtime.graph_runs import GraphRunner, Started, get_batch_runner, get_reset_runner, get_trace_hub
from app.runtime.trace import TraceHub
from app.runtime.work import SqlWorkSink
from app.seed.world import load_world
from app.stories.basis.select import NoNeedToShow
from app.stories.basis.store import SqlBasisStore
from app.stories.context import StoriesContext
from app.stories.drafting.draft import StoryDrafter
from app.stories.estimation.estimate import StoryEstimator
from app.stories.evidence import cited_evidence, new_since_draft
from app.stories.graphs.runner import (
    DraftInProgress,
    ModelBusy,
    NotDeletable,
    NotRestorable,
    NotRetryable,
    NotWaiting,
    StoryDeleted,
    StoryNotFound,
    batch_report,
    busy_runs,
    check_edits,
    delete_story,
    list_stories,
    plane_preview,
    rene_story,
    restore_story,
    resume_story,
    retry_push,
    run_batch,
    start_story,
    story_provenance,
    thread_input,
    waiting_story,
)
from app.stories.review.critic import StoryCritic
from app.stories.store import NotAStory, RequestNotFound, SqlStoriesStore, Status, StepFailure, StoryRecord
from app.stories.views import (
    BatchReport,
    BatchRequest,
    ProblemView,
    ReviewDecision,
    StoryDeletion,
    StoryListItem,
    StoryOutcome,
    StoryView,
)

router = APIRouter(prefix="/stories", tags=["stories"])
log = logging.getLogger(__name__)


class StoriesRuntime:
    """The process-wide pieces of the stories graph: the drafter, critic and estimator (the canon's prompts,
    rendered once; the estimator embeds the reference stories on its first estimate, with the configured
    embedder). The checkpointer is the API's shared one (`app/db/checkpointer.py`)."""

    def __init__(self) -> None:
        world = load_world(get_settings().repo_dir / "seed" / "world")
        self.drafter = StoryDrafter.from_world(world, live_pseudonymizer())
        self.critic = StoryCritic.from_world(world)
        self.estimator = StoryEstimator.from_world(world, get_embedder)


@lru_cache
def get_stories_runtime() -> StoriesRuntime:
    return StoriesRuntime()


async def plan_category(llm: LLMRouter, request_id: int) -> MoSCoW | None:
    """The request's MoSCoW category in the plan now (no lens), for its Plane priority; None when it is not
    in the plan (a bug, not judged yet) or the plan cannot be read: the priority is then « none », never a
    guess."""
    try:
        plan = await plan_now(llm, None)
    except Exception as e:  # a priority is an aid: never the reason a push fails or cannot be retried
        log.warning("stories: no plan category for request %s (%s)", request_id, type(e).__name__)
        return None
    return next((f.moscow.category for f in plan.features if f.request_id == request_id), None)


async def plan_now(llm: LLMRouter, lens: str | None) -> Plan:
    """The plan now under a lens (`prioritization.ranking.current_plan`, no model call): what a batch drafts
    the top of. `ValueError` on an unknown lens."""
    return await current_plan(live_context(get_settings(), llm, log_call=lambda line: None), lens)


@lru_cache
def strategy_lenses() -> frozenset[str]:
    """The canon's lens ids (`strategy.yaml`): a batch under another is refused before it starts (422)."""
    world = load_world(get_settings().repo_dir / "seed" / "world")
    return frozenset(lens.id for lens in world.strategy.lenses)


async def get_stories_context(llm: Router, storage: StorageDep) -> StoriesContext:
    """The live dependencies (the tests override this with fakes)."""
    settings = get_settings()
    runtime = get_stories_runtime()
    sessions = get_sessionmaker()
    return StoriesContext(
        router=llm,
        store=SqlStoriesStore(sessions),
        basis=SqlBasisStore(sessions),
        drafter=runtime.drafter,
        critic=runtime.critic,
        estimator=runtime.estimator,
        plane=lambda: PlaneClient.from_settings(settings),
        exports=storage,
        checkpointer=await shared_checkpointer(),
        project=settings.plane_project,
        calls=SqlCallSink(sessions),
        works=SqlWorkSink(sessions),
        category=partial(plan_category, llm),
        web_url=settings.web_public_url,
        plan=partial(plan_now, llm),
    )


Ctx = Annotated[StoriesContext, Depends(get_stories_context)]


class DraftRequest(BaseModel):
    request_id: int
    another: bool = False  # a new story beside the request's waiting ones (rev 2, ADR-114)


def _model_error(e: Exception) -> HTTPException:
    if isinstance(e, ProviderLimit):  # the provider's rate limit or quota (rev 3): the page says so
        return HTTPException(status_code=503, detail=f"{limit_detail(e)}: {e}")
    if isinstance(e, LLMUnavailable):
        return HTTPException(status_code=503, detail=f"model unreachable: {e}")
    return HTTPException(status_code=502, detail=f"invalid model answer after the retry: {e}")


@router.post("/draft", status_code=201)
async def draft_story(body: DraftRequest, ctx: Ctx) -> StoryOutcome:
    """Drafts a story and pauses for the PO's review, or joins the request's draft in flight, or answers its
    waiting draft; nothing is written to Plane."""
    try:
        return await start_story(ctx, body.request_id, another=body.another)
    except RequestNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except (NotAStory, NoNeedToShow) as e:  # a bug, or only flagged needs: nothing a story may rest on
        raise HTTPException(status_code=422, detail=str(e)) from e
    except (LLMUnavailable, LLMOutputError) as e:
        raise _model_error(e) from e


@router.get("")
async def stories(
    ctx: Ctx,
    cache: Annotated[SnapshotCache, Depends(get_snapshot_cache)],
    status: Status | None = None,
    request_id: int | None = None,
) -> list[StoryListItem]:
    """The stories, newest first, optionally of one status and/or of one request; `waiting` says which wait
    for the PO, `plane_ref` names a sent one's work item. An unknown request has no story: an empty list, not
    a 404."""
    rows = await list_stories(ctx, status, request_id)
    refs = await snapshot_refs(cache, [i for row in rows if (i := row.plane_issue_id)])
    return [row.model_copy(update={"plane_ref": refs.get(row.plane_issue_id or "")}) for row in rows]


BatchRunner = Annotated[GraphRunner, Depends(get_batch_runner)]


@router.post("/batch", status_code=202)
async def draft_batch(
    body: BatchRequest,
    ctx: Ctx,
    hub: Annotated[TraceHub, Depends(get_trace_hub)],
    runner: BatchRunner,
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
) -> Started:
    """Starts a batch of drafts in the background; follow it at `GET /runs/{run_id}/trace` and read its report
    at `GET /stories/batch/{run_id}`."""
    if body.lens is not None and body.lens not in strategy_lenses():
        raise HTTPException(status_code=422, detail=f"unknown lens {body.lens!r}")
    if busy := await busy_runs(ctx):  # every process's runs (ADR-056); `run_batch` checks it again
        raise HTTPException(
            status_code=409, detail=f"a run that uses the model is going on: {', '.join(busy)}"
        )
    # No await from here to the launch: a second request sees this one busy.
    if runner.busy or reset.busy:
        raise HTTPException(status_code=409, detail="a batch or a reset is running: draft once it is done")
    try:
        run_id = await runner.launch(
            lambda on_started: run_batch(ctx, body, trace=hub, on_started=on_started)
        )
    except ModelBusy as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return Started(run_id=run_id)


@router.get("/batch")
async def latest_batch(ctx: Ctx) -> BatchReport:
    """The latest batch's report."""
    if (report := await batch_report(ctx)) is None:
        raise HTTPException(status_code=404, detail="no batch of stories yet")
    return report


@router.get("/batch/{run_id}")
async def get_batch(run_id: int, ctx: Ctx) -> BatchReport:
    """A batch's report, `running` while it goes on."""
    if (report := await batch_report(ctx, run_id)) is None:
        raise HTTPException(status_code=404, detail=f"run {run_id} is not a batch of stories")
    return report


@router.get("/{story_id}")
async def get_story(
    story_id: int,
    ctx: Ctx,
    cache: Annotated[SnapshotCache, Depends(get_snapshot_cache)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> StoryView:
    try:
        record, waiting = await waiting_story(ctx, story_id)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    invest, estimate = record.invest, record.estimate
    pushed = record.plane_issue_id
    refs = await snapshot_refs(cache, [pushed] if pushed else [])
    plane = work_item_link(pushed, refs.get(pushed), settings) if pushed else None
    basis = record.basis
    story_input = await thread_input(ctx, record)
    problem = None
    if basis is not None and basis.problem_index is not None and basis.problem and story_input is not None:
        problem = ProblemView(index=basis.problem_index, of=len(story_input.problems), text=basis.problem)
    preview = None
    if waiting and story_input is not None:
        preview = await plane_preview(ctx, record, story_input)
    needs, counts = await cited_evidence(ctx, record)
    since = await new_since_draft(ctx, record, waiting)
    return StoryView(
        story_id=record.id,
        request_id=record.request_id,
        status=record.status,
        waiting=waiting,
        story=record.story,
        story_rene=await rene_story(ctx, record),
        points=record.points,
        needs=needs,
        problem=problem,
        counts=counts,
        new_since_draft=None if since is None else since.retours,
        new_feedback_ids=[] if since is None else list(since.new_feedback),
        invest=None if isinstance(invest, StepFailure) else invest,
        invest_failure=invest.failure if isinstance(invest, StepFailure) else None,
        estimate=None if isinstance(estimate, StepFailure) else estimate,
        estimate_failure=estimate.failure if isinstance(estimate, StepFailure) else None,
        plane_preview=preview,
        plane_issue_id=pushed,
        plane_ref=None if plane is None else plane.ref,
        plane_url=None if plane is None else plane.url,
        push_error=record.push_error,
        batch_run_id=record.batch_run_id,
        parent_story_id=record.parent_story_id,
        ranking_run_id=None if basis is None else basis.ranking_run_id,
        rank=None if basis is None else basis.rank,
        generated_by=await story_provenance(ctx, record),
        deleted_at=record.deleted_at,
        title_by=record.title_by,
    )


@router.post("/{story_id}/resume")
async def resume(story_id: int, decision: ReviewDecision, ctx: Ctx) -> StoryOutcome:
    """The PO's decision: approve (pushes to Plane), set aside, take back, regenerate (a new draft, waits
    again), or edit (saved, nothing sent)."""
    try:
        check_edits(decision, ctx.drafter.persona_ids)
    except ValueError as e:  # an edit the canon refuses (persona)
        raise HTTPException(status_code=422, detail=str(e)) from e
    try:
        return await resume_story(ctx, story_id, decision)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except (NotWaiting, StoryDeleted) as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except (LLMUnavailable, LLMOutputError) as e:  # regenerate
        raise _model_error(e) from e


def _deletion(record: StoryRecord) -> StoryDeletion:
    return StoryDeletion(
        story_id=record.id,
        request_id=record.request_id,
        status=record.status,
        deleted_at=record.deleted_at,
    )


@router.delete("/{story_id}")
async def delete(story_id: int, ctx: Ctx) -> StoryDeletion:
    """Soft-deletes a draft or a set-aside story; deleting a deleted one changes nothing."""
    try:
        return _deletion(await delete_story(ctx, story_id))
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except (NotDeletable, DraftInProgress) as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/{story_id}/restore")
async def restore(story_id: int, ctx: Ctx) -> StoryDeletion:
    """Undoes a delete: the story is back where it stood; restoring a live one changes nothing."""
    try:
        return _deletion(await restore_story(ctx, story_id))
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotRestorable as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/{story_id}/push")
async def push_again(story_id: int, ctx: Ctx) -> StoryOutcome:
    """Retries the failed push of an approved story; the answer says whether it went (`pushed`) or failed
    again (`approved` with its `push_error`)."""
    try:
        return await retry_push(ctx, story_id)
    except StoryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotRetryable as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
