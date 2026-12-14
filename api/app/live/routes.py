"""René live (R7, ADR-126): what René does to each object now, for the product's screens.

- `GET /live/work?kind=&id=`: the snapshot a screen opens on. `now`, the objects a run going on works on
  (their latest row is a `start`: « lit le retour », « juge les besoins »); `recent`, the `end` and `fail`
  rows of the last `RECENT_S` seconds (what a step just found); `last_id`, where the stream resumes. `kind`
  and `id` narrow it to a kind or one object (a panel asks about its own).
- `GET /live/stream?after=` (server-sent events, `event: work`, the row's id as the SSE `id`): every row
  after `after` (or the browser's `Last-Event-ID` on a reconnect), as the runs write them. Without either it
  starts at the newest row: no backlog. Read from the table every `POLL_S` seconds, like `/activity/stream`:
  a run started in another process (`make analysis`) is seen too, once its rows are committed. A comment
  line every `HEARTBEAT_S` keeps proxies from closing a quiet stream.

The rows carry keys, codes, numbers and René's own titles, never customer text (`runtime/work.py`).
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.activity.routes import SSE_HEADERS, resume_mark
from app.domain.vocabulary import WorkKind
from app.live.store import MAX_ROWS, Focus, LiveWorkStore, WorkView, get_live_work

router = APIRouter(prefix="/live", tags=["live"])

POLL_S = 1.0  # a screen sees a step about a second after it began (the writer's tick included)
HEARTBEAT_S = 15.0

Store = Annotated[LiveWorkStore, Depends(get_live_work)]


class LiveWork(BaseModel):
    now: list[WorkView]  # by id: the objects René works on now
    recent: list[WorkView]  # by id: what the last `RECENT_S` seconds of steps found
    last_id: int  # pass as the stream's `after`


@router.get("/work")
async def live_work(
    store: Store, kind: WorkKind | None = None, id: Annotated[int | None, Query(ge=1)] = None
) -> LiveWork:
    """What René works on now and what he just found, for every object, a kind, or one object."""
    focus = Focus(kind=kind, object_id=id)
    last_id = await store.latest_id()  # first: a row written meanwhile comes again by the stream, never lost
    return LiveWork(now=await store.now(focus), recent=await store.recent(focus), last_id=last_id)


def sse(row: WorkView) -> str:
    return f"id: {row.id}\nevent: work\ndata: {row.model_dump_json()}\n\n"


async def work_rows(
    store: LiveWorkStore,
    mark: int,
    *,
    poll: float = POLL_S,
    heartbeat: float = HEARTBEAT_S,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> AsyncIterator[str]:
    """The rows after `mark`, oldest first, as they are committed; a comment line when quiet for `heartbeat`
    seconds. Ends when the client goes (the response cancels it)."""
    quiet = 0.0
    while True:
        rows = await store.after(mark, MAX_ROWS)
        for row in rows:
            mark = row.id
            yield sse(row)
        if rows:
            quiet = 0.0
            if len(rows) == MAX_ROWS:
                continue  # more waiting: no sleep before the next page
        elif quiet >= heartbeat:
            quiet = 0.0
            yield ": keepalive\n\n"
        await sleep(poll)
        quiet += poll


@router.get("/stream")
async def live_stream(
    store: Store,
    after: Annotated[int | None, Query(ge=0)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    """Every row of the work log as the runs write it, as server-sent events (`event: work`)."""
    mark = resume_mark(last_event_id, after)
    start = await store.latest_id() if mark is None else mark
    return StreamingResponse(work_rows(store, start), media_type="text/event-stream", headers=SSE_HEADERS)
