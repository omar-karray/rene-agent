"""The PO's changes to the analysis (ADR-063, ADR-065, rev 2's ADR-113 to ADR-119): every operation of
`changes/ops/` from a page, decide René's proposals, undo, history, what became of a request. The rules are
`domain/changes.py` and one module per operation (`changes/ops/`), the transactions `changes/service.py`.

- `POST /changes/preview {operation, …}`: what the operation would do now (`detail`), or why it cannot
  (`refused`, one of `domain.changes.Refusal`); nothing is written. The body is one operation's arguments,
  one typed model per operation told apart by `operation` (`changes/ops/__init__.OperationBody`, every
  operation of the vocabulary but `reanalyse`, which has no body yet): `{operation: "merge", absorbed, into}`,
  `{operation: "rename", target, title}`, `{operation: "release", need, choice}` (an open need set aside, or
  a need taken out of its request), … A new row's id left out
  (`create`'s `request`, `split_need`'s `new_need`, …) is reserved by the service. 404 for an unknown
  request, theme, need or feedback; 422 for a body or a title refused; 501 for an operation not built.
- `POST /changes {operation, …}`: the PO confirms: applied at once (actor `po`, via `screen`), logged with its
  inverse. The one way in for every operation (plan §3c rule 1). 201 with the log entry; 404; 409 `{reason}`
  when it cannot apply; 422 for a body or a title refused; 501 as for the preview.
- `GET /proposals/{id}`: a proposal René made in the chat, as its card shows it (diff, status, the title
  applied). 404 if unknown.
- `POST /proposals/{id}/decision {action: apply|edit|reject, title?, choice?}`: the PO's decision, the only
  way to resume the proposal's graph (`changes/graph.py`); `choice` (`later` | `excluded`) with `apply`, for a
  need taken out of its request (`release`: the PO picks « Plus tard » or « Sans suite » on the card). A
  decided proposal answers its outcome again and nothing is written (a double click applies once). A target
  changed since the proposal answers `stale`, not applied. 404 unknown, 422 an edited title refused (or a
  choice where none is taken, or none where one is needed), 409 a waiting proposal whose graph is not paused,
  and 409
  `{reason: "done"}` for a card the PO made moot on a page (« déjà fait par vous »: the same change applied
  through `POST /changes` closes it; rev 2 layer 2).
- `POST /changes/{id}/undo {via?}`: « Annuler » on an entry: its inverse applied by code (no model), logged as
  an entry of its own (`undoes_id`). 404 unknown; 409 with the reason (`not_undoable`, `already_undone`,
  `target_gone`, `changed_since`) otherwise.
- `GET /changes?target=REQ-34`: a target's history, newest first, each entry saying whether it can be undone
  now and why not. 422 for a key that is not `REQ-n`, `TH-n`, `BES-n` or `FB-n`.
- `GET /changes/fate?target=REQ-34`: what became of a request that no longer exists: merged (into the request
  that holds its needs now) or set aside, by which change, and whether it can be undone. 404 when it exists or
  the log says nothing of it.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.changes.graph import After, ChangesContext, NotWaiting, resume_review
from app.changes.ops import NotBuilt, OperationBody
from app.changes.ops.base import ChoiceRefused, EditRefused
from app.changes.service import (
    Changes,
    ChangeView,
    Decision,
    EntryNotFound,
    Fate,
    Preview,
    ProposalClosed,
    ProposalNotFound,
    ProposalView,
    TargetRef,
    UndoRefused,
)
from app.changes.store import SqlChangeStore
from app.core.embeddings import get_embedder
from app.db.checkpointer import shared_checkpointer
from app.db.session import get_sessionmaker
from app.domain.changes import OperationRefused, Target, TargetKeyError, TargetNotFound, TitleRefused
from app.domain.vocabulary import ChangeVia

router = APIRouter(tags=["changes"])


def get_changes() -> Changes:
    """The change service on Postgres, embedding the needs a change rewords at the change (`vectors.py`)."""
    return Changes(SqlChangeStore(get_sessionmaker()), embedder=get_embedder)


Service = Annotated[Changes, Depends(get_changes)]


def get_changes_after() -> After | None:
    """Who is told of a card the PO decided: no one here. The change service imports nothing of what sits on
    top of it; the app's assembly overrides this dependency (`main.py`: the guided analysis goes on once
    René's card that replaced its card is decided, rev 2 layer 4a)."""
    return None


async def get_changes_context(
    changes: Service, after: Annotated[After | None, Depends(get_changes_after)]
) -> ChangesContext:
    """The proposals' graph on the API's shared checkpointer (one pool, opened on first use), and who is told
    of each card the PO decided (`after`, registered by the app's assembly)."""
    return ChangesContext(changes=changes, checkpointer=await shared_checkpointer(), after=after)


Graph = Annotated[ChangesContext, Depends(get_changes_context)]


class Undo(BaseModel):
    via: ChangeVia = "screen"  # the chat's card says `chat`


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
    except ChoiceRefused as e:
        raise HTTPException(status_code=422, detail=f"choice: {e}") from e


@router.post("/changes", status_code=201)
async def apply(
    body: OperationBody,
    changes: Service,
    thread_id: Annotated[str | None, Query(pattern=r"^chat-[0-9a-f]{32}$")] = None,
) -> ChangeView:
    """The PO's confirmed operation: applied at once, logged, undoable. `thread_id`: made from a card of that
    conversation (the two-step analysis's needs card, ADR-127): logged via the chat and in that thread, so
    the thread tells it once (its `note`), never again as « Pendant ce temps »."""
    try:
        if thread_id is not None:
            return await changes.apply_now(body, via="chat", thread_id=thread_id)
        return await changes.apply_now(body)
    except NotBuilt as e:
        raise HTTPException(status_code=501, detail=str(e)) from e
    except TargetNotFound as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except OperationRefused as e:
        raise HTTPException(status_code=409, detail={"reason": e.reason, "detail": str(e)}) from e
    except TitleRefused as e:
        raise HTTPException(status_code=422, detail=f"{e.problem}: {e}") from e
    except ChoiceRefused as e:
        raise HTTPException(status_code=422, detail=f"choice: {e}") from e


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
        raise HTTPException(status_code=422, detail=f"not_editable: {e}") from e
    except ChoiceRefused as e:
        raise HTTPException(status_code=422, detail=f"choice: {e}") from e
    except ProposalClosed as e:  # « déjà fait par vous »: the card cannot be applied twice
        raise HTTPException(status_code=409, detail={"reason": "done", "detail": str(e)}) from e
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
    """A request's, a theme's, a need's or a feedback's changes (`REQ-34`, `TH-12`, `BES-7`, `FB-885`),
    newest first."""
    try:
        return await changes.history(TargetRef.parse(target))
    except TargetKeyError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


@router.get("/changes/fate")
async def fate(changes: Service, target: Annotated[str, Query(max_length=20)]) -> Fate:
    """What became of a request that no longer exists (`target=REQ-34`): merged or set aside, and by what."""
    found = await changes.fate(_parsed(target))
    if found is None:
        raise HTTPException(status_code=404, detail=f"nothing in the log removed {target}")
    return found
