"""`GET /backlog` (T7.6): the Plane project's work items, read-only, joined with what René knows about them.

Each item: its reference (`CAD-12`), title, state and state group, whether René pushed it (a story approved by
the PO carries `external_source = po-copilot`, `external_id = story-<id>`, T6.4), the requests tied to it (the
backlog check's match with its verdict, or a pushed story), the number of distinct feedback behind it
(`app/backlog/links.py`: request evidence, story evidence, comments under it, its intake origin) and its page
in Plane (`app/core/links.py`, the one place the URL shape lives).

Order: the items with feedback first, most first, then by sequence id: « ce que disent les clients → ce qui
est dans le backlog » reads from the top. Counts and order are code (rule 1); no model is called.

The work items come from a snapshot cached a minute (`app/backlog/snapshot.py`); `?refresh=true` reads Plane
again (after a push). Plane unreachable or the project missing: 503 with a typed reason, and `/feed` keeps
working without it.
"""

import re
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.backlog.links import BacklogIndex, LinkReader, RequestOnItem, get_link_reader
from app.backlog.snapshot import PlaneItem, PlaneUnavailable, SnapshotCache, UnavailableReason, snapshot_cache
from app.core.links import work_item_url
from app.core.settings import Settings, get_settings
from app.stories.delivery.plane import EXTERNAL_SOURCE

router = APIRouter(tags=["backlog"])

_STORY_ID = re.compile(r"story-(\d+)")


class StateView(BaseModel):
    name: str  # the project's own state name ("In Progress")
    group: str  # backlog | unstarted | started | completed | cancelled ("" if Plane did not say)


class BacklogItemView(BaseModel):
    id: str  # Plane's id: what `GET /feed?backlog_item=` takes
    ref: str  # CAD-12
    sequence_id: int
    title: str  # written in Plane by anyone with access: data, shown as plain text
    state: StateView
    by_rene: bool  # pushed by René after the PO's approval
    story_id: int | None  # our story, when René pushed it
    requests: list[RequestOnItem]
    feedback_count: int  # distinct feedback behind it, whatever the link
    url: str  # its page in Plane


class BacklogView(BaseModel):
    project: str
    items: list[BacklogItemView]


class BacklogError(BaseModel):
    reason: UnavailableReason
    detail: str  # technical, English


def story_id(item: PlaneItem) -> int | None:
    """Our story's id when René pushed this item; None for any other author."""
    if item.external_source != EXTERNAL_SOURCE or not item.external_id:
        return None
    found = _STORY_ID.fullmatch(item.external_id)
    return int(found.group(1)) if found else None


def backlog_view(index: BacklogIndex, settings: Settings) -> BacklogView:
    assert index.snapshot is not None
    views = []
    for item in index.snapshot.items:
        story = story_id(item)
        views.append(
            BacklogItemView(
                id=item.id,
                ref=item.ref,
                sequence_id=item.sequence_id,
                title=item.title,
                state=StateView(name=item.state, group=item.group),
                by_rene=story is not None,
                story_id=story,
                requests=index.requests_on(item.id),
                feedback_count=len(index.feedback_of(item.id)),
                url=work_item_url(item.ref, settings),
            )
        )
    views.sort(key=lambda v: (v.feedback_count == 0, -v.feedback_count, v.sequence_id))
    return BacklogView(project=index.snapshot.project, items=views)


def get_snapshot_cache() -> SnapshotCache:
    return snapshot_cache(get_settings())


Cache = Annotated[SnapshotCache, Depends(get_snapshot_cache)]
Links = Annotated[LinkReader, Depends(get_link_reader)]


@router.get("/backlog", response_model=BacklogView, responses={503: {"model": BacklogError}})
async def backlog(
    cache: Cache,
    links: Links,
    settings: Annotated[Settings, Depends(get_settings)],
    refresh: bool = False,
) -> BacklogView | JSONResponse:
    """The Plane project's work items with the feedback behind each, the most backed first."""
    try:
        snapshot = await cache.get(refresh=refresh)
    except PlaneUnavailable as e:
        error = BacklogError(reason=e.reason, detail=str(e))
        return JSONResponse(status_code=503, content=error.model_dump())
    return backlog_view(BacklogIndex(snapshot, await links.link_rows()), settings)
