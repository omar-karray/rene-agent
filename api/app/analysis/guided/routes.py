"""The guided analysis's endpoints (P7, G10): what the Flux panel « Analyser avec René » reads and posts.

Every route reads the signed-in person's own session (ADR-116, `session.session_of`).

- `GET /analysis/guided`: the session as the panel shows it (`GuidedView`): `idle` with the new and partial
  counts, a proposal `waiting`, `paused` (with why), `running`, `crashed` (« Reprendre » runs it on), or
  `done`.
- `POST /analysis/guided/start` (`{first?, scope?, named?}`, optional): starts a session over the new feedback
  (`scope` `new`, the default) or the partial ones (`partial`), or over the `named` feedback only, in that
  order, read or not, and runs it to its first proposal (synchronous, like a story draft: a step is one
  feedback's reading, grounding and writing on the model, a few at most when they leave nothing to propose).
  `first`, a feedback id, is read before the others: Flux's « Recevoir un retour client » starts the session
  on the feedback that just arrived (`app/seedgen/sample.py`). A session that waits is answered as it is; one
  that crashed is run on.
- `POST /analysis/guided/decision {proposal_id, action, title?}`: Appliquer (`apply`), Modifier (`edit`, a
  new request's title), Ignorer (`reject`), Passer (`skip`: the rest of this feedback), Arrêter (`stop`). The
  answer to a proposal that is not the one on screen resumes nothing (a double click applies once). 404 for an
  unknown proposal, 422 for an edit refused (an operation with no title, a title empty, too long or
  unchanged).
- `POST /analysis/guided/resume`: « Reprendre » a paused session where it stopped, or a crashed one.

409 while a step of the person's session runs, and while another run that uses the model or rewrites the
analysis goes on (an analysis, a prioritization, a story batch, a reset): the same rule as `POST
/analysis/run`.

René's chat drives the same session (« Analyser les retours », TC.37, `app/assistant/guided/`): it builds its
context with `get_guided_context` and asks `busy_now` before a step, so the panel and the chat move one
session under one rule.
"""

from collections.abc import Callable, Coroutine
from dataclasses import replace
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.activity.scope import acting_user
from app.analysis.context import AnalysisContext, SqlRunStore, live_context
from app.analysis.guided import session
from app.analysis.guided.claims import SqlClaimStore
from app.analysis.guided.facts import SqlFactsReader
from app.analysis.guided.graph import GRAPH_NAME, GuidedContext, GuidedDecision
from app.analysis.guided.queue import Scope
from app.analysis.guided.session import Busy, GuidedView, session_of
from app.changes.ops.base import EditRefused
from app.changes.service import Changes, ProposalNotFound
from app.changes.store import SqlChangeStore
from app.core.settings import Settings, get_settings
from app.db.checkpointer import shared_checkpointer
from app.db.session import get_sessionmaker
from app.domain.changes import TitleRefused
from app.platform.llm import Router
from app.runtime.graph_runs import (
    GraphRunner,
    get_analysis_runner,
    get_batch_runner,
    get_prioritize_runner,
    get_reset_runner,
)

router = APIRouter(tags=["analysis"])

NAMED_MAX = 50  # feedback one session may be started on by name


def get_analysis_factory(
    settings: Annotated[Settings, Depends(get_settings)],
) -> Callable[..., AnalysisContext]:
    """The analysis stages' live dependencies, their runs named after the guided analysis (the tests override
    this with fakes)."""

    def make(llm: Router) -> AnalysisContext:
        live = live_context(settings, llm, log_call=lambda line: None)
        return replace(live, runs=SqlRunStore(get_sessionmaker(), graph=GRAPH_NAME))

    return make


async def get_guided_context(
    llm: Router, make: Annotated[Callable[..., AnalysisContext], Depends(get_analysis_factory)]
) -> GuidedContext:
    """The signed-in person's session (ADR-116): the person is the task's acting user (`current_user`, set
    for every route, and carried into a chat turn's task), so the chat, which calls this directly, gets the
    same session as the routes."""
    username = acting_user()
    sessions = get_sessionmaker()
    return GuidedContext(
        analysis=make(llm),
        changes=Changes(SqlChangeStore(sessions)),
        checkpointer=await shared_checkpointer(),
        facts=SqlFactsReader(sessions),
        claims=SqlClaimStore(sessions),
        username=username,
        session=session_of(username, get_settings().analysis_owner),
    )


Guided = Annotated[GuidedContext, Depends(get_guided_context)]


def busy_reason(
    analysis: GraphRunner, prioritize: GraphRunner, reset: GraphRunner, batch: GraphRunner
) -> str | None:
    """Why a step cannot run now, or None: a step reads and places on the one model, from the requests another
    run rewrites, so one at a time. The panel's routes and René's chat (TC.37) ask the same question."""
    for runner, what in ((analysis, "an analysis"), (prioritize, "a prioritize run"), (reset, "a reset")):
        if runner.busy:
            return f"{what} is running: continue once it is done"
    if batch.busy:
        return "a story batch is drafting: continue once it is done"
    return None


def busy_now() -> str | None:
    """`busy_reason` on this process's runners, for a caller outside a route (René's chat, TC.37)."""
    return busy_reason(get_analysis_runner(), get_prioritize_runner(), get_reset_runner(), get_batch_runner())


def refuse_while_busy(
    analysis: Annotated[GraphRunner, Depends(get_analysis_runner)],
    prioritize: Annotated[GraphRunner, Depends(get_prioritize_runner)],
    reset: Annotated[GraphRunner, Depends(get_reset_runner)],
    batch: Annotated[GraphRunner, Depends(get_batch_runner)],
) -> None:
    """409 with `busy_reason`'s words while another run goes on."""
    if (why := busy_reason(analysis, prioritize, reset, batch)) is not None:
        raise HTTPException(status_code=409, detail=why)


Free = Depends(refuse_while_busy)


async def _stepped(step: Coroutine[Any, Any, GuidedView]) -> GuidedView:
    try:
        return await step
    except Busy as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.get("/analysis/guided")
async def guided_view(ctx: Guided) -> GuidedView:
    return await session.session_view(ctx)


class GuidedStart(BaseModel):
    """What a session walks (L4.3): `scope`, the new feedback (the default) or the partial ones; or `named`,
    those feedback only, in that order, read or not. `first`: a feedback read before the scope's others."""

    model_config = ConfigDict(extra="forbid")

    first: int | None = Field(default=None, ge=1)
    scope: Scope = "new"
    named: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list, max_length=NAMED_MAX)


@router.post("/analysis/guided/start", dependencies=[Free])
async def guided_start(ctx: Guided, body: Annotated[GuidedStart | None, Body()] = None) -> GuidedView:
    """The first proposal, or the session that already waits."""
    given = body or GuidedStart()
    return await _stepped(session.start(ctx, given.first, scope=given.scope, named=given.named))


@router.post("/analysis/guided/decision", dependencies=[Free])
async def guided_decision(decision: GuidedDecision, ctx: Guided) -> GuidedView:
    try:
        return await _stepped(session.decide(ctx, decision))
    except ProposalNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=f"not_editable: {e}") from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e


@router.post("/analysis/guided/resume", dependencies=[Free])
async def guided_resume(ctx: Guided) -> GuidedView:
    return await _stepped(session.resume(ctx))
