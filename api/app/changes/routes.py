"""The PO's changes to the analysis (ADR-063, ADR-065): rename, merge, move, « Pas une demande » and place on
a page, decide René's proposals, undo, history, what became of a request. The rules are `domain/changes.py`
and one module per operation (`changes/ops/`), the transactions `changes/service.py`.

- `POST /changes/preview {operation, …}`: what the operation would do now (`detail`), or why it cannot
  (`refused`: `same_request`, `same_theme`, `last_need`, `has_story`, `has_po_priority`); nothing is written.
  The body is one operation's arguments, one typed model per operation told apart by `operation`
  (`changes/ops/__init__.OperationBody`, every operation of the vocabulary but `reanalyse`): `{operation:
  "merge", absorbed, into}`, `{operation: "rename", target, title}`, … and rev 2's, whose bodies are fixed
  before their logic (`ops/_bodies.py`). 404 for an unknown request, theme or need; 422 for a body or a title
  refused; 501 for an operation not built yet, or `create` (applied through its proposal only).
- `POST /changes {operation, …}`: the PO confirms: applied at once (actor `po`, via `screen`), logged with its
  inverse. The one way in for every operation (plan §3c rule 1). 201 with the log entry; 404; 409 `{reason}`
  when it cannot apply; 422 for a body or a title refused; 501 as for the preview.
- `POST /requests/{id}/rename {title}`, `POST /themes/{id}/rename {title}`: the PO renames on the page, the
  same `rename` as `POST /changes {operation: "rename"}` (aliases, kept for the web); the change is applied at
  once (actor `po`, via `screen`) and logged. 201 with the log entry; 404 for an unknown
  target; 422 for a title empty, too long (300 / 200 characters) or the one shown now.
- `GET /proposals/{id}`: a proposal René made in the chat, as its card shows it (diff, status, the title
  applied). 404 if unknown.
- `POST /proposals/{id}/decision {action: apply|edit|reject, title?}`: the PO's decision, the only way to
  resume the proposal's graph (`changes/graph.py`). A decided proposal answers its outcome again and nothing
  is written (a double click applies once). A target changed since the proposal answers `stale`, not applied.
  404 unknown, 422 an edited title refused, 409 a waiting proposal whose graph is not paused.
- `POST /changes/{id}/undo {via?}`: « Annuler » on an entry: its inverse applied by code (no model), logged as
  an entry of its own (`undoes_id`). 404 unknown; 409 with the reason (`not_undoable`, `already_undone`,
  `target_gone`, `changed_since`) otherwise.
- `GET /changes?target=REQ-34`: a target's history, newest first, each entry saying whether it can be undone
  now and why not. 422 for a key that is not `REQ-n` or `TH-n`.
- `GET /changes/fate?target=REQ-34`: what became of a request that no longer exists: merged (into the request
  that holds its needs now) or set aside, by which change, and whether it can be undone. 404 when it exists or
  the log says nothing of it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.changes.graph import ChangesContext, NotWaiting, resume_review
from app.changes.ops import NotBuilt, OperationBody
from app.changes.ops.base import EditRefused
from app.changes.service import (
    Changes,
    ChangeView,
    Decision,
    EntryNotFound,
    Fate,
    Preview,
    ProposalNotFound,
    ProposalView,
    UndoRefused,
)
from app.changes.store import SqlChangeStore
from app.db.checkpointer import shared_checkpointer
from app.db.session import get_sessionmaker
from app.domain.changes import OperationRefused, Target, TargetKeyError, TargetNotFound, TitleRefused
from app.domain.vocabulary import ChangeVia

router = APIRouter(tags=["changes"])


def get_changes() -> Changes:
    return Changes(SqlChangeStore(get_sessionmaker()))


Service = Annotated[Changes, Depends(get_changes)]


async def get_changes_context(changes: Service) -> ChangesContext:
    """The proposals' graph on the API's shared checkpointer (one pool, opened on first use)."""
    return ChangesContext(changes=changes, checkpointer=await shared_checkpointer())


Graph = Annotated[ChangesContext, Depends(get_changes_context)]


class Rename(BaseModel):
    title: str = Field(max_length=2000)  # checked once trimmed: 1 to 300 (request) or 200 (theme) characters


class Undo(BaseModel):
    via: ChangeVia = "screen"  # the chat's card says `chat`


async def _rename(changes: Changes, target: Target, title: str) -> ChangeView:
    try:
        return await changes.rename_now(target, title)
    except TargetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e


@router.post("/changes/preview")
async def preview(body: OperationBody, changes: Service) -> Preview:
    """What the operation would change now, or why it cannot; nothing is written."""
    try:
        return await changes.preview(body)
    except NotBuilt as e:
        raise HTTPException(status_code=501, detail=str(e)) from e
    except TargetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e


@router.post("/changes", status_code=201)
async def apply(body: OperationBody, changes: Service) -> ChangeView:
    """The PO's confirmed operation: applied at once, logged, undoable."""
    try:
        return await changes.apply_now(body)
    except NotBuilt as e:
        raise HTTPException(status_code=501, detail=str(e)) from e
    except TargetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except OperationRefused as e:
        raise HTTPException(status_code=409, detail={"reason": e.reason, "detail": str(e)}) from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e


@router.post("/requests/{request_id}/rename", status_code=201)
async def rename_request(request_id: int, body: Rename, changes: Service) -> ChangeView:
    """The PO's own title for a request, shown instead of the generated one; a run never overwrites it."""
    return await _rename(changes, Target("request", request_id), body.title)


@router.post("/themes/{theme_id}/rename", status_code=201)
async def rename_theme(theme_id: int, body: Rename, changes: Service) -> ChangeView:
    """The PO's own label for a theme, shown instead of the generated one; a run never overwrites it."""
    return await _rename(changes, Target("theme", theme_id), body.title)


@router.get("/proposals/{proposal_id}")
async def get_proposal(proposal_id: int, changes: Service) -> ProposalView:
    view = await changes.proposal(proposal_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"proposal {proposal_id} does not exist")
    return view


@router.post("/proposals/{proposal_id}/decision")
async def decide(proposal_id: int, decision: Decision, graph: Graph) -> ProposalView:
    """Appliquer, Modifier (with the PO's title) or Ignorer; a second decision answers the first."""
    try:
        return await resume_review(graph, proposal_id, decision)
    except ProposalNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e
    except EditRefused as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except NotWaiting as e:
        raise HTTPException(status_code=409, detail=str(e)) from e


@router.post("/changes/{entry_id}/undo", status_code=201)
async def undo(entry_id: int, changes: Service, body: Undo | None = None) -> ChangeView:
    """Undoes a change by code, once, while its target is as the change left it."""
    try:
        return await changes.undo(entry_id, via=(body or Undo()).via)
    except EntryNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except UndoRefused as e:
        raise HTTPException(status_code=409, detail=e.reason) from e


def _parsed(target: str) -> Target:
    try:
        return Target.parse(target)
    except TargetKeyError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/changes")
async def history(changes: Service, target: Annotated[str, Query(max_length=20)]) -> list[ChangeView]:
    """A request's or a theme's changes (`target=REQ-34`, `TH-12`), newest first."""
    return await changes.history(_parsed(target))


@router.get("/changes/fate")
async def fate(changes: Service, target: Annotated[str, Query(max_length=20)]) -> Fate:
    """What became of a request that no longer exists (`target=REQ-34`): merged or set aside, and by what."""
    found = await changes.fate(_parsed(target))
    if found is None:
        raise HTTPException(status_code=404, detail=f"nothing in the log removed {target}")
    return found
