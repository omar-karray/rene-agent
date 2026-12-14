"""The activity feed's endpoints (René v2 P4, ADR-064): who did what, for the console; run ends, for the chat.

- `GET /console/activity?username=&type=&since=&until=&before=&limit=`: the developer console's « Activity »
  page (English, ADR-025). The feed newest first, filtered by person, by type (repeatable), by day (`since`,
  `until`: inclusive days in the PO's time zone, `DEMO_TIMEZONE`, on the real clock); `before` an event id
  for « load more » (`next_before`, null when the page is the last). With everyone the feed names
  (`usernames`) and the closed vocabularies, for the filters.
- `GET /activity/stream?after=&thread=` (server-sent events): what the open chat hears outside a turn,
  each with its event id as the SSE `id`, so an `EventSource` that reconnects resumes after the last one it
  got (`Last-Event-ID`). Without `after` or `Last-Event-ID` it starts at the newest event: no backlog.
  - `event: notice` (plan §5.7, D5): a run of ingest, analysis or prioritize that ends (finished, failed,
    interrupted), whoever ran it. The web shows a chip written by code (« Analyse terminée · voir »);
    clicking it sends a ready-made question. René never starts a turn by himself.
  - `event: after` (rev 2 layer 2, L7.2): what the signed-in person did elsewhere than in `thread` (the
    conversation that listens): a change on a page, a card decided on the Flux panel, a story drafted, sent
    or deleted from the Stories page (`heard.heard_of`). The web writes René's « after » line from it, by
    code, in French or English, after the turn running in that conversation, if any. A run that made a bug S1
    (rev 2 layer 4b, LB.5) is told both ways: its notice, then its alarm as an « after » line, the same id.
  - `event: changed` (owner, 2026-12-14): on the page's stream (no `thread`), every change applied or undone
    and every story row that comes, goes or changes, whoever made it (René's card, a guided « Valider », a
    run's writes, another person), when no « after » line carries it already (`heard.changed_of`). The web
    refreshes the screens that show what it touched (`web/lib/refresh.ts`), as for the PO's own change.

The stream reads the table every `POLL_S` seconds (one query on the primary key) rather than listening in
process: a run started by `make analysis` or Studio, in another process, is told too, and only once its event
is committed. A comment line every `HEARTBEAT_S` keeps proxies from closing a quiet stream.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.activity.heard import HEARD_TYPES, Changed, Heard, changed_of, heard_of
from app.activity.log import MAX_LIMIT, ActivityLog, ActivityQuery, get_activity_log
from app.activity.scope import acting_user
from app.core.settings import Settings, get_settings
from app.domain.activity import NOTICE_GRAPHS, RUN_ENDS, Event, run_key
from app.domain.vocabulary import ACTIVITY_ACTORS, ACTIVITY_TYPES, ActivityActor, ActivityType

router = APIRouter(tags=["activity"])

POLL_S = 2.0
HEARTBEAT_S = 15.0
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}

Log = Annotated[ActivityLog, Depends(get_activity_log)]


# ── The console's feed ──────────────────────────────────────────────────────────────────────────────


class ActivityPage(BaseModel):
    events: list[Event]  # newest first
    next_before: int | None  # pass as `before` for the next page; None: this is the last one
    usernames: list[str]
    types: list[ActivityType]
    actors: list[ActivityActor]


def day_start(day: date, zone: ZoneInfo) -> datetime:
    """Midnight of `day` in the PO's time zone: where a filter by day starts."""
    return datetime.combine(day, time.min, tzinfo=zone)


@router.get("/console/activity")
async def console_activity(
    activity: Log,
    settings: Annotated[Settings, Depends(get_settings)],
    username: str | None = None,
    type: Annotated[list[ActivityType], Query()] = [],  # noqa: B006 (FastAPI copies a query default)
    since: date | None = None,
    until: date | None = None,
    before: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 100,
) -> ActivityPage:
    """Who did what, newest first: the console's « Activity » page."""
    zone = ZoneInfo(settings.demo_timezone)
    window = ActivityQuery(
        before_id=before,
        since=None if since is None else day_start(since, zone),
        until=None if until is None else day_start(until + timedelta(days=1), zone),
        usernames=() if username is None else (username,),
        types=tuple(type),
        limit=limit,
    )
    events = await activity.query(window)
    return ActivityPage(
        events=events,
        next_before=events[-1].id if len(events) == limit else None,
        usernames=await activity.usernames(),
        types=list(ACTIVITY_TYPES),
        actors=list(ACTIVITY_ACTORS),
    )


# ── The chat's notices ──────────────────────────────────────────────────────────────────────────────


class Notice(BaseModel):
    """A run that ended, as the chat's chip needs it: numbers, codes and a key; never text."""

    id: int  # the event's
    type: ActivityType
    graph: str
    run_id: int
    ref: str  # RUN-281
    at: datetime


def notice_of(event: Event) -> Notice | None:
    """The chat is told about the end of an ingest, an analysis or a prioritize run, nothing else."""
    graph = event.data.get("graph")
    if event.type not in RUN_ENDS or graph not in NOTICE_GRAPHS or event.run_id is None:
        return None
    run_id = event.run_id
    return Notice(id=event.id, type=event.type, graph=graph, run_id=run_id, ref=run_key(run_id), at=event.at)


def sse(told: Notice | Heard | Changed) -> str:
    kind = "notice" if isinstance(told, Notice) else "after" if isinstance(told, Heard) else "changed"
    return f"id: {told.id}\nevent: {kind}\ndata: {json.dumps(told.model_dump(mode='json'))}\n\n"


@dataclass(frozen=True)
class Listener:
    """Who listens: the signed-in person, and the conversation open in their chat (its own events are not
    told again)."""

    username: str
    thread_id: str | None = None


def told_to(event: Event, listener: Listener | None) -> tuple[Notice | Heard | Changed, ...]:
    """What the event is to the listener: a run's notice, an « after » line, both (an analysis that made a
    bug S1: its notice, then its alarm), or nothing; on the page's stream (no conversation), a change no
    « after » line carries is sent as `changed`, so every screen follows it, whoever made it."""
    notice = notice_of(event)
    heard = None if listener is None else heard_of(event, listener.username, listener.thread_id)
    page = listener is not None and listener.thread_id is None
    changed = changed_of(event) if page and heard is None else None
    return tuple(told for told in (notice, heard, changed) if told is not None)


async def notices(
    activity: ActivityLog,
    mark: int,
    listener: Listener | None = None,
    *,
    poll: float = POLL_S,
    heartbeat: float = HEARTBEAT_S,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> AsyncIterator[str]:
    """The run ends after `mark` and, with a listener, what they did elsewhere, oldest first, as they are
    committed; a comment line when quiet for `heartbeat` seconds. Ends when the client goes (the response
    cancels it)."""
    types = RUN_ENDS if listener is None else (*RUN_ENDS, *HEARD_TYPES)
    quiet = 0.0
    while True:
        found = await activity.query(ActivityQuery(after_id=mark, types=types, limit=MAX_LIMIT))
        for event in reversed(found):
            mark = max(mark, event.id)
            for told in told_to(event, listener):
                quiet = 0.0
                yield sse(told)
        if quiet >= heartbeat:
            quiet = 0.0
            yield ": keepalive\n\n"
        await sleep(poll)
        quiet += poll


def resume_mark(last_event_id: str | None, after: int | None) -> int | None:
    """Where a stream resumes: the browser's `Last-Event-ID` (a reconnect), else `after`; None: the newest."""
    if last_event_id is not None and last_event_id.strip().isdigit():
        return int(last_event_id.strip())
    return after


@router.get("/activity/stream")
async def activity_stream(
    activity: Log,
    after: Annotated[int | None, Query(ge=0)] = None,
    thread: Annotated[str | None, Query(max_length=64)] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> StreamingResponse:
    """Run ends and the PO's own actions elsewhere than in `thread`, as server-sent events, for the open
    chat (plan §5.7, D5; rev 2 layer 2, L7.2)."""
    mark = resume_mark(last_event_id, after)
    start = await activity.latest_id() if mark is None else mark
    listener = Listener(acting_user(), thread)  # read here, in the request's task (`current_user`)
    stream = notices(activity, start, listener)
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)
