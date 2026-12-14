"""Bug sheet endpoints (plan LB.2, LB.3, ADR-123): draft a bug's sheet, read it, decide on it, retry a failed
send, delete and restore. The graph and its rules are `app/bugs/`; this module maps them to HTTP.

- `POST /bugs/sheets {request_id}`: the bug's sheet, drafted and paused at the PO's review (201), or the one
  already waiting. 404 for no such request; 422 for a feature or a bug with no need to rest on; 409 once the
  bug's sheet is in Plane (`sheet_id`, `plane_issue_id`). Nothing is written to Plane.
- `GET /bugs/sheets?request_id=`: the live sheets, newest first, one request's or every request's (the Stories
  list shows them beside the stories): whether each waits for the PO, code's severity as drafted and the
  PO's now, the accounts, when it was drafted; once sent, its work item's reference and its life from the
  mirror. The views' counts and the filters are the screen's.
- `GET /bugs/sheets/{id}`: the sheet as stored, code's facts now (severity, the PO's, the accounts), and
  while it waits exactly what Plane would receive (`preview`); once sent, its work item (`plane_ref`,
  `plane_url`) and its life read from the mirror (`life`: sent, fixed with the accounts to tell, reopened).
- `POST /bugs/sheets/{id}/resume {action, sheet?}`: `approve` (sent to Plane: the only way there),
  `set_aside` (« Laisser de côté », ADR-127: kept and editable), `take_back` (« Reprendre »: it waits
  again), `regenerate`, or `edit` (the PO's words saved; the sheet stays where it was). The stories' rule: a
  draft waiting takes `approve`, `set_aside`, `regenerate` and `edit`; a set-aside sheet `take_back` and
  `edit` (`runner.ACTIONS`); anything else is 409, a deleted sheet included, and so is a `take_back` while
  another sheet holds the bug. The old `reject` is no action any more (422): only the web sent it. 422 also
  for an edit that rewrites a customer's quote. A send that fails answers 200, `approved` with `push_error`.
- `POST /bugs/sheets/{id}/send`: retries a failed send on the same thread; 409 when there is none.
- `DELETE /bugs/sheets/{id}`, `POST /bugs/sheets/{id}/restore`: the soft delete of a draft or a set-aside
  sheet, and its undo (the sheet comes back as it stood).
"""

from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import PLANE_WAIT_S, SnapshotCache
from app.backlog.work_items import snapshot_refs, work_item_link
from app.bugs.basis import NotABug
from app.bugs.context import BugsContext
from app.bugs.drafting.draft import BugSheetDrafter
from app.bugs.facts_store import SqlBugFacts
from app.bugs.life import life_of, life_view
from app.bugs.model import EditRefused
from app.bugs.runner import (
    AlreadySent,
    AnotherSheetHolds,
    NotDeletable,
    NotRestorable,
    NotRetryable,
    NotWaiting,
    SheetNotFound,
    delete_sheet,
    list_sheets,
    provenance,
    restore_sheet,
    resume_sheet,
    retry_send,
    send_preview,
    sheet_of,
    start_sheet,
    waiting_sheet,
)
from app.bugs.store import SheetRecord, SqlSheetStore
from app.bugs.views import SheetDecision, SheetDeletion, SheetListItem, SheetOutcome, SheetView
from app.connectors.plane import PlaneClient
from app.core.clock import now
from app.core.llm import LLMOutputError, LLMUnavailable, ProviderLimit
from app.core.llm.limits import limit_detail
from app.core.pii_sources import live_pseudonymizer
from app.core.settings import Settings, get_settings
from app.db.checkpointer import shared_checkpointer
from app.db.session import get_sessionmaker
from app.platform.llm import Router
from app.runtime.calls import SqlCallSink
from app.screens.triage import get_triage_rules
from app.seed.world import load_world
from app.stories.basis.select import NoNeedToShow
from app.stories.basis.store import SqlBasisStore
from app.stories.store import RequestNotFound

router = APIRouter(prefix="/bugs", tags=["bugs"])


@lru_cache
def get_drafter() -> BugSheetDrafter:
    """The canon's modules, rendered once; the masker's lexicon is read at each draft."""
    world = load_world(get_settings().repo_dir / "seed" / "world")
    return BugSheetDrafter.from_world(world, live_pseudonymizer())


async def get_bugs_context(llm: Router) -> BugsContext:
    """The live dependencies (the tests override this with fakes)."""
    settings = get_settings()
    sessions = get_sessionmaker()
    return BugsContext(
        router=llm,
        store=SqlSheetStore(sessions),
        basis=SqlBasisStore(sessions),
        facts=SqlBugFacts(sessions, get_triage_rules(), lambda: now(settings)),
        drafter=get_drafter(),
        plane=lambda: PlaneClient.from_settings(settings),
        checkpointer=await shared_checkpointer(),
        project=settings.plane_project,
        calls=SqlCallSink(sessions),
        web_url=settings.web_public_url,
    )


Ctx = Annotated[BugsContext, Depends(get_bugs_context)]
Cache = Annotated[SnapshotCache, Depends(get_snapshot_cache)]


class SheetRequest(BaseModel):
    request_id: int


def _model_error(e: Exception) -> HTTPException:
    if isinstance(e, ProviderLimit):  # the provider's rate limit or quota (rev 3): the page says so
        return HTTPException(status_code=503, detail=f"{limit_detail(e)}: {e}")
    if isinstance(e, LLMUnavailable):
        return HTTPException(status_code=503, detail=f"model unreachable: {e}")
    return HTTPException(status_code=502, detail=f"invalid model answer after the retry: {e}")


@router.post("/sheets", status_code=201, response_model=SheetOutcome)
async def draft_sheet(body: SheetRequest, ctx: Ctx) -> SheetOutcome | JSONResponse:
    """Drafts the bug's sheet and pauses for the PO's review, or answers the one waiting."""
    try:
        return await start_sheet(ctx, body.request_id)
    except RequestNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except (NotABug, NoNeedToShow) as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except AlreadySent as e:
        detail = {"detail": str(e), "sheet_id": e.sheet_id, "plane_issue_id": e.plane_issue_id}
        return JSONResponse(status_code=409, content=detail)
    except (LLMUnavailable, LLMOutputError) as e:
        raise _model_error(e) from e


@router.get("/sheets")
async def sheets(ctx: Ctx, cache: Cache, request_id: int | None = None) -> list[SheetListItem]:
    """The live sheets, newest first, one request's or all; a sent one with its work item's reference and its
    life, read from the backlog mirror (Plane is read only when a row was sent)."""
    rows = await list_sheets(ctx, request_id)
    sent = [i for row in rows if (i := row.plane_issue_id)]
    if not sent:
        return rows
    mirror = await cache.within(PLANE_WAIT_S)
    if mirror is None:  # Plane unreadable: the ids, no reference, no life (nothing guessed)
        return rows
    items = {item.id: item for item in mirror.items if item.id in sent}
    shown = []
    for row in rows:
        item = items.get(row.plane_issue_id or "")
        if item is not None:
            facts = await ctx.facts.facts(row.request_id)
            row = row.model_copy(
                update={"plane_ref": item.ref, "life": life_view(life_of(item, facts), facts)}
            )
        shown.append(row)
    return shown


@router.get("/sheets/{sheet_id}")
async def get_sheet(
    sheet_id: int, ctx: Ctx, cache: Cache, settings: Annotated[Settings, Depends(get_settings)]
) -> SheetView:
    try:
        record, waiting = await waiting_sheet(ctx, sheet_id)
    except SheetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    facts = await ctx.facts.facts(record.request_id) if record.request_id is not None else None
    sent = record.plane_issue_id
    plane, life = None, None
    if sent:
        refs = await snapshot_refs(cache, [sent])
        plane = work_item_link(sent, refs.get(sent), settings)
        mirror = await cache.within(PLANE_WAIT_S)
        item = next((i for i in mirror.items if i.id == sent), None) if mirror is not None else None
        life = life_view(life_of(item, facts), facts)
    return SheetView(
        sheet_id=record.id,
        request_id=record.request_id,
        status=record.status,
        waiting=waiting,
        sheet=sheet_of(record),
        facts=facts,
        preview=send_preview(ctx, record, facts) if waiting else None,
        plane_issue_id=sent,
        plane_ref=None if plane is None else plane.ref,
        plane_url=None if plane is None else plane.url,
        push_error=record.push_error,
        life=life,
        generated_by=await provenance(ctx, record),
        deleted_at=record.deleted_at,
    )


@router.post("/sheets/{sheet_id}/resume")
async def resume(sheet_id: int, decision: SheetDecision, ctx: Ctx) -> SheetOutcome:
    """The PO's decision: approve (sent to Plane), set aside, take back, regenerate, or edit (saved, nothing
    sent)."""
    try:
        return await resume_sheet(ctx, sheet_id, decision)
    except SheetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except (NotWaiting, AnotherSheetHolds) as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except (LLMUnavailable, LLMOutputError) as e:  # regenerate
        raise _model_error(e) from e


@router.post("/sheets/{sheet_id}/send")
async def send_again(sheet_id: int, ctx: Ctx) -> SheetOutcome:
    """Retries the failed send of an approved sheet."""
    try:
        return await retry_send(ctx, sheet_id)
    except SheetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotRetryable as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


def _deletion(record: SheetRecord) -> SheetDeletion:
    return SheetDeletion(
        sheet_id=record.id, request_id=record.request_id, status=record.status, deleted_at=record.deleted_at
    )


@router.delete("/sheets/{sheet_id}")
async def delete(sheet_id: int, ctx: Ctx) -> SheetDeletion:
    try:
        return _deletion(await delete_sheet(ctx, sheet_id))
    except SheetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotDeletable as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/sheets/{sheet_id}/restore")
async def restore(sheet_id: int, ctx: Ctx) -> SheetDeletion:
    try:
        return _deletion(await restore_sheet(ctx, sheet_id))
    except SheetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except NotRestorable as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
