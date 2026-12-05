"""Chat assistant endpoints (T8.1, ADR-045): a thread, its turns in the background, their events live.

- `POST /assistant/threads` → 201 `{thread_id}` (`chat-<uuid>`). The thread exists in its checkpoint from its
  first message on.
- `POST /assistant/threads/{id}/messages {text, context?}` → 202 `{turn_id}` at once: the turn runs in a task
  of this API process, like a graph run (`graph_runs.py`), so a closed tab, a page change or a reload never
  stops it. 409 while a turn of this thread runs, and when the provider is `replay` (it holds fixed answers,
  not conversations: the composer says so). `context` is the PO's page and selection, validated here and
  rendered by code as data.
- `GET /assistant/threads/{id}/events` (server-sent events): the current turn's events from the first, or
  after `Last-Event-ID` / `?after=` (an `EventSource` that reconnects resumes where it was), then live, until
  `done`. Every event carries `seq` (per thread, increasing) and `run_id` (the turn's run row); the client's
  reducer ignores a `seq` it has seen. 204 when this process has no turn for the thread (an `EventSource`
  then stops reconnecting).
- `DELETE /assistant/threads/{id}/turn`: stops the running turn (`done{reason: stopped}`). A story being
  drafted goes on to the PO's review: the draft is detached (`assistant_tools.StoriesDrafts`).
- `GET /assistant/threads/{id}`: what the PO saw (messages, tool chips, answers) from the checkpoint, whether
  a turn runs, the last `seq`, and whether the active provider can chat. 404 for a thread with no message
  that this process did not create.
- History (`app/assistant_threads.py`): `GET /assistant/threads?q=&limit=` lists the conversations that have
  a question, newest activity first, `q` a substring of the title or the text (case and accents ignored);
  `PATCH /assistant/threads/{id} {title}` renames one; `DELETE /assistant/threads/{id}` → 204 erases its
  text everywhere (checkpoint, history row, the model calls' texts; runs and numbers kept), 409 while a turn
  of it runs. `POST /assistant/threads {origin?}` records which frame started it (`product` by default).

Events (`AssistantHub`): `user{index, text, at}` (the PO's message, first),
`status{phase: queued|thinking|tool|answering|checking, tool?, step?}`, `tool_call{id, name, args}`,
`tool_result{id, name, summary{count, ids}, ms, story_id?, error?}`, `token{text}`, `reset{reason}`,
`answer{text, refs, provider, model, seconds, fallback, at}`,
`usage{input_tokens, output_tokens, calls, context_tokens, context_window}` (right after a model's answer,
never after a fallback: the turn's tokens summed by code over its model calls; null tokens when a call
reported none, `context_window` null today; `assistant.py` says why), `error{detail, retryable}`,
`done{reason: answered|stopped|failed}`.

The hub is in memory, per API process, like the trace hub: the checkpoint is the record, the hub the live
view. An API restart mid-turn ends the turn; the thread's next message repairs its dangling tool call.
"""

import asyncio
import json
import logging
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable
from dataclasses import replace
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.assistant_threads import (
    LIST_MAX,
    Origin,
    SqlThreadStore,
    ThreadStore,
    ThreadSummary,
    TitleError,
    clean_title,
    project,
)
from app.backlog_routes import get_snapshot_cache
from app.catalog_routes import SqlCatalogReader, get_scoring_rules
from app.core.clock import now
from app.core.embeddings import get_embedder
from app.core.llm import LLMRouter, LLMUnavailable
from app.core.settings import get_settings
from app.db.runs import finish_run, start_run
from app.db.session import get_sessionmaker
from app.feedback_routes import SqlFeedbackReader
from app.graphs.assistant import (
    CHAT_PREFIX,
    MAX_QUESTION_CHARS,
    AssistantContext,
    PageContext,
    new_thread_id,
    read_entries,
    read_thread,
    run_turn,
)
from app.graphs.assistant_base import ToolEnv
from app.graphs.assistant_tools import SqlAssistantData, StoriesDrafts
from app.graphs.calls import SqlCallSink
from app.graphs.stories import StoriesContext
from app.llm_routes import Router
from app.prioritize_routes import get_ranking_sources
from app.request_routes import get_story_rows
from app.retrieval.feedback_search import SqlFeedbackSearch
from app.stories_routes import get_stories_context, get_stories_runtime
from app.triage_routes import SqlTriageReader, get_triage_rules

log = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])

KEEP_THREADS = 100
HEARTBEAT_S = 15.0  # a comment line while a long step runs (a story draft): proxies keep the stream open
Event = dict[str, Any]


# ── The hub: each thread's current turn, its events, its task ───────────────────────────────────────


class _Live:
    def __init__(self) -> None:
        self.seq = 0  # the last seq given in this thread (this process)
        self.turn: int | None = None
        self.events: list[Event] = []  # the current turn's, from its first
        self.task: asyncio.Task[None] | None = None
        self.stopping = False  # a stop was asked: a second one cancels nothing more (the run row is closing)
        self.done = True
        self.changed = asyncio.Condition()


class AssistantHub:
    """Per thread, in this API process: the running turn's task and its events, for every subscriber."""

    def __init__(self, keep: int = KEEP_THREADS) -> None:
        self._threads: OrderedDict[str, _Live] = OrderedDict()
        self._keep = keep
        self._erasing: set[str] = set()

    def begin_erase(self, thread_id: str) -> bool:
        """A delete starts: no turn may start in this thread until `end_erase`. False while a turn runs."""
        if self.running(thread_id) or thread_id in self._erasing:
            return False
        self._erasing.add(thread_id)
        return True

    def erasing(self, thread_id: str) -> bool:
        return thread_id in self._erasing

    def end_erase(self, thread_id: str, *, erased: bool) -> None:
        """The delete ended; erased, the thread's last turn and its events are forgotten here too."""
        self._erasing.discard(thread_id)
        if erased:
            self._threads.pop(thread_id, None)

    def create(self, thread_id: str) -> None:
        self._threads[thread_id] = _Live()
        for old in list(self._threads)[: max(0, len(self._threads) - self._keep)]:
            if not self.running(old):
                del self._threads[old]

    def known(self, thread_id: str) -> bool:
        return thread_id in self._threads

    def running(self, thread_id: str) -> bool:
        live = self._threads.get(thread_id)
        return live is not None and live.task is not None and not live.task.done()

    def begin(self, thread_id: str, task: asyncio.Task[None]) -> None:
        """A new turn: its events replace the last turn's. Called right after the task is created."""
        if thread_id not in self._threads:
            self.create(thread_id)
        live = self._threads[thread_id]
        live.task, live.events, live.done, live.turn, live.stopping = task, [], False, None, False
        self._threads.move_to_end(thread_id)

    def started(self, thread_id: str, turn: int) -> None:
        self._threads[thread_id].turn = turn

    def status(self, thread_id: str) -> tuple[int | None, int]:
        live = self._threads.get(thread_id)
        return (None, 0) if live is None else (live.turn, live.seq)

    async def publish(
        self, thread_id: str, event: Event, *, last: bool = False, turn_task: asyncio.Task[None] | None = None
    ) -> None:
        """Appends the event to the current turn. With `turn_task`, only while that task's turn is current:
        a detached story draft still reporting its steps after a stop never writes into a later turn."""
        if (live := self._threads.get(thread_id)) is None or live.done:
            return
        if turn_task is not None and live.task is not turn_task:
            return
        async with live.changed:
            live.seq += 1
            live.events.append({"seq": live.seq, "run_id": live.turn, **event})
            live.done = last
            live.changed.notify_all()

    def stop(self, thread_id: str) -> bool:
        """Cancels the running turn once; a second stop while it ends is accepted and does nothing."""
        live = self._threads.get(thread_id)
        if live is None or live.task is None or live.task.done():
            return False
        if not live.stopping:
            live.stopping = True
            live.task.cancel()
        return True

    def has_turn(self, thread_id: str) -> bool:
        live = self._threads.get(thread_id)
        return live is not None and (bool(live.events) or not live.done)

    async def subscribe(
        self, thread_id: str, after: int = 0, heartbeat: float = HEARTBEAT_S
    ) -> AsyncIterator[Event | None]:
        """The current turn's events with a seq above `after`, then live ones, until `done`. `None` is a
        heartbeat: nothing happened for `heartbeat` seconds."""
        if (live := self._threads.get(thread_id)) is None:
            return

        def ready(seen: int) -> Callable[[], bool]:
            return lambda: live.done or any(e["seq"] > seen for e in live.events)

        while True:
            async with live.changed:
                try:
                    await asyncio.wait_for(live.changed.wait_for(ready(after)), heartbeat)
                except TimeoutError:
                    pending = None
                else:
                    pending = [e for e in live.events if e["seq"] > after]
                finished = live.done
            if pending is None:
                yield None
                continue
            for event in pending:
                yield event
                after = event["seq"]
            if finished and not any(e["seq"] > after for e in live.events):
                return


@lru_cache
def get_assistant_hub() -> AssistantHub:
    return AssistantHub()


Hub = Annotated[AssistantHub, Depends(get_assistant_hub)]


# ── Live dependencies (the tests override `get_assistant_context`) ──────────────────────────────────


class SqlRuns:
    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        return await start_run(get_sessionmaker(), "assistant", provider, model, {"thread_id": thread_id})

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await finish_run(get_sessionmaker(), run_id, stats)


def live_assistant_data() -> SqlAssistantData:
    """The tools' reads on the live stack, through the readers the screens use (the eval runner's too)."""
    sessions = get_sessionmaker()
    return SqlAssistantData(
        sessions=sessions,
        searcher=SqlFeedbackSearch(sessions, get_embedder),
        catalog=SqlCatalogReader(sessions),
        ranking_sources=get_ranking_sources(),
        triage_reader=SqlTriageReader(sessions),
        feedback_reader=SqlFeedbackReader(sessions),
        scoring_rules=get_scoring_rules(),
        triage_rules=get_triage_rules(),
        story_rows=get_story_rows(),
        snapshot=get_snapshot_cache(),
        settings=get_settings(),
        now=now,
    )


async def get_assistant_context(
    llm: Router, stories: Annotated[StoriesContext, Depends(get_stories_context)]
) -> AssistantContext:
    return AssistantContext(
        router=llm,
        tools=ToolEnv(data=live_assistant_data(), drafts=StoriesDrafts(stories)),
        checkpointer=await get_stories_runtime().checkpointer(),
        runs=SqlRuns(),
        demo_now=now(),
        calls=SqlCallSink(get_sessionmaker()),
    )


Ctx = Annotated[AssistantContext, Depends(get_assistant_context)]


def get_thread_store() -> ThreadStore:
    return SqlThreadStore(get_sessionmaker())


Threads = Annotated[ThreadStore, Depends(get_thread_store)]


def _now() -> datetime:
    return datetime.now(UTC)


# ── Routes ──────────────────────────────────────────────────────────────────────────────────────────


class NewThread(BaseModel):
    thread_id: str


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    context: PageContext | None = None


class TurnStarted(BaseModel):
    turn_id: int


class ThreadState(BaseModel):
    thread_id: str
    running: bool
    turn_id: int | None  # the turn running, or the last one this process ran
    last_seq: int
    entries: list[dict[str, Any]]
    provider: str
    can_chat: bool  # the active provider can hold a conversation (replay cannot)


def _can_chat(llm: LLMRouter) -> bool:
    return llm.active != "replay"


REPLAY = "the replay provider holds recorded answers, not conversations: switch to a model in Réglages"


class NewThreadBody(BaseModel):
    origin: Origin = "product"  # the frame that starts it: René's window, or the console's bench


@router.post("/threads", status_code=201)
async def create_thread(
    hub: Hub, threads: Threads, body: Annotated[NewThreadBody | None, Body()] = None
) -> NewThread:
    thread_id = new_thread_id()
    hub.create(thread_id)
    try:
        await threads.create(thread_id, (body or NewThreadBody()).origin, _now())
    except Exception:  # the history misses its origin; the conversation itself works (its checkpoint)
        log.exception("chat_thread: could not record a new thread")
    return NewThread(thread_id=thread_id)


async def _exists(hub: AssistantHub, ctx: AssistantContext, thread_id: str) -> bool:
    return hub.known(thread_id) or await read_thread(ctx, thread_id) is not None


@router.post("/threads/{thread_id}/messages", status_code=202)
async def post_message(
    thread_id: str, body: Message, hub: Hub, ctx: Ctx, llm: Router, threads: Threads
) -> TurnStarted:
    """Starts a turn; follow it at `GET /assistant/threads/{id}/events`."""
    if not _can_chat(llm):
        raise HTTPException(status_code=409, detail=REPLAY)
    if not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # From here to `begin`, no await: two messages sent at once cannot both start a turn.
    if hub.running(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it or wait")
    if hub.erasing(thread_id):
        raise HTTPException(status_code=409, detail="this conversation is being deleted")
    started: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    def on_started(turn: int) -> None:
        hub.started(thread_id, turn)
        started.set_result(turn)

    owner: list[asyncio.Task[None]] = []  # this turn's task, once created (the emit outlives it in a draft)

    async def emit(event: Event) -> None:
        await hub.publish(thread_id, event, turn_task=owner[0])

    task = asyncio.create_task(
        _turn(hub, threads, replace(ctx, emit=emit), thread_id, body, on_started, started),
        name=f"assistant {thread_id}",
    )
    owner.append(task)
    hub.begin(thread_id, task)
    try:
        return TurnStarted(turn_id=await asyncio.shield(started))
    except Exception as e:  # the run row could not be opened (database down)
        raise HTTPException(status_code=503, detail=f"the turn could not start: {type(e).__name__}") from e


async def _project(threads: ThreadStore, ctx: AssistantContext, thread_id: str) -> None:
    """The history row from what the checkpoint holds now. Never fails the turn: the checkpoint is the
    record, and the next turn projects it again."""
    try:
        entries = await read_entries(ctx.checkpointer, thread_id)
        await threads.turn_ended(thread_id, project(entries), ctx.clock())
    except Exception:
        log.exception("chat_thread: could not project %s", thread_id)


async def _turn(
    hub: AssistantHub,
    threads: ThreadStore,
    ctx: AssistantContext,
    thread_id: str,
    body: Message,
    on_started: Callable[[int], None],
    started: "asyncio.Future[int]",
) -> None:
    def unblock(e: BaseException) -> None:  # the POST still waits for the run row: it must not hang
        if not started.done():
            started.set_exception(RuntimeError(f"turn ended before it started: {type(e).__name__}"))

    try:
        try:  # the title shows while the first answer is written
            await threads.question(thread_id, body.text, ctx.clock())
        except Exception:
            log.exception("chat_thread: could not record a question in %s", thread_id)
        await run_turn(ctx, thread_id, body.text, body.context, on_started)
    except asyncio.CancelledError as e:
        unblock(e)
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "stopped"}, last=True)
        return  # the stop is this task's normal end
    except LLMUnavailable as e:
        unblock(e)
        await hub.publish(
            thread_id, {"type": "error", "detail": f"modèle injoignable : {e}", "retryable": True}
        )
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "failed"}, last=True)
    except Exception as e:  # recorded in the run row; the PO sees the error and may retry
        log.exception("assistant turn failed")
        unblock(e)
        await hub.publish(thread_id, {"type": "error", "detail": type(e).__name__, "retryable": False})
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "failed"}, last=True)
    else:
        # Before `done`: a client that reads the history on `done` sees this turn in it.
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "answered"}, last=True)


def _sse(event: Event) -> str:
    return f"id: {event['seq']}\nevent: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.get("/threads/{thread_id}/events")
async def thread_events(
    thread_id: str,
    hub: Hub,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> Response:
    """Server-sent events of the current turn, replayed after `after` (or `Last-Event-ID`), then live."""
    if not hub.has_turn(thread_id):
        return Response(status_code=204)
    if last_event_id is not None and last_event_id.isdigit():
        after = max(after, int(last_event_id))

    async def events() -> AsyncIterator[str]:
        async for event in hub.subscribe(thread_id, after):
            yield ": ping\n\n" if event is None else _sse(event)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)


@router.delete("/threads/{thread_id}/turn", status_code=202)
async def stop_turn(thread_id: str, hub: Hub) -> dict[str, bool]:
    """Stops the running turn; a story draft it started goes on to the PO's review."""
    if not hub.stop(thread_id):
        raise HTTPException(status_code=409, detail="no turn of this thread is running")
    return {"stopping": True}


@router.get("/threads/{thread_id}")
async def get_thread(thread_id: str, hub: Hub, ctx: Ctx, llm: Router) -> ThreadState:
    thread = await read_thread(ctx, thread_id)
    if thread is None and not hub.known(thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    turn, seq = hub.status(thread_id)
    return ThreadState(
        thread_id=thread_id,
        running=hub.running(thread_id),
        turn_id=turn,
        last_seq=seq,
        entries=[] if thread is None else thread.entries,
        provider=llm.active,
        can_chat=_can_chat(llm),
    )


# ── History: list, rename, delete ──────────────────────────────────────────────────────────────────


@router.get("/threads")
async def list_threads(
    threads: Threads,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=LIST_MAX)] = 50,
) -> list[ThreadSummary]:
    """The conversations that have a question, newest activity first; `q`: a substring of the title or the
    text, case and accents ignored."""
    return await threads.search(q.strip() if q and q.strip() else None, limit)


class Rename(BaseModel):
    title: str = Field(max_length=400)  # checked once trimmed and collapsed: 1 to 80 characters


@router.patch("/threads/{thread_id}")
async def rename_thread(thread_id: str, body: Rename, threads: Threads) -> ThreadSummary:
    try:
        title = clean_title(body.title)
    except TitleError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    renamed = await threads.rename(thread_id, title)
    if renamed is None:
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    return renamed


@router.delete("/threads/{thread_id}", status_code=204)
async def delete_thread(thread_id: str, hub: Hub, ctx: Ctx, threads: Threads) -> Response:
    """Erases the conversation's text everywhere: its checkpoint, then (one transaction) its model calls'
    texts and its history row. Runs and the calls' numbers stay. Safe to repeat after a failure."""
    if not thread_id.startswith(CHAT_PREFIX):  # never another graph's checkpoint (a story paused on review)
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # No await between the running check and the mark: a message cannot start a turn in between.
    if not hub.begin_erase(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it first")
    erased = False
    try:
        known = (
            hub.known(thread_id)
            or await threads.get(thread_id) is not None
            or await read_thread(ctx, thread_id) is not None
        )
        if not known:
            raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
        # The checkpoint first: if the database step then fails, the row still lists the conversation and
        # the PO can delete it again (each step is idempotent).
        await ctx.checkpointer.adelete_thread(thread_id)
        done = await threads.erase(thread_id)
        erased = True
        log.info("chat thread %s erased: %d runs, %d calls", thread_id, done.runs, done.calls)
    finally:
        hub.end_erase(thread_id, erased=erased)
    return Response(status_code=204)
