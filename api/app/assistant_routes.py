"""Chat assistant endpoints (T8.1, ADR-045): a thread, its turns in the background, their events live.

- `POST /assistant/threads` → 201 `{thread_id}` (`chat-<uuid>`). The thread exists in its checkpoint from its
  first message on.
- `POST /assistant/threads/{id}/messages {text, context?, provider?, model?, tools?}` → 202 `{turn_id}` at
  once: the turn runs in a task of this API process, like a graph run (`graph_runs.py`), so a closed tab, a
  page change or a reload never stops it. 409 while a turn of this thread runs, while replay is on (it holds
  fixed answers, not conversations: the composer says so), and when `provider` cannot answer (Mistral without
  its key) or `model` is not one of its allowed models (TC.14; 422 for a model without its provider).
  `context` is the PO's page and selection, validated here and rendered by code as data. `provider` is the
  PO's own model for the chat, kept by their browser; without it the turn runs on the console's choice for
  `assistant`, else the environment default (ADR-062). `tools` (`classic` | `six`): the turn's tool set, sent
  by the question workbench only, which compares them chat by chat; without it, `ASSISTANT_TOOLS` (ADR-068).
  The turn's run row says which set answered (`stats.toolset`, ADR-073).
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
- Focus (René v2 P1, ADR-061): `GET /assistant/threads/{id}/focus` → what the conversation is about, as the
  chips above the composer show it: `{primary, working_set, skill}`, each object `{type, id, ref, label,
  facts}` (its card, read by code from a tool's data). `PUT /assistant/threads/{id}/focus {primary,
  working_set}` sets it from the chips: an object new to the focus is checked by `get_object`'s fetcher (422
  with the reason in French when it does not exist), 409 while a turn of the thread runs; the next turn reads
  it. A new thread may get a focus before its first message.
- History (`app/assistant_threads.py`): `GET /assistant/threads?q=&limit=` lists the conversations that have
  a question, newest activity first, `q` a substring of the title or the text (case and accents ignored);
  `PATCH /assistant/threads/{id} {title}` renames one; `DELETE /assistant/threads/{id}` → 204 erases its
  text everywhere (checkpoint, history row, the model calls' texts; runs and numbers kept), 409 while a turn
  of it runs. `POST /assistant/threads {origin?}` records which frame started it (`product` by default).

Events (`AssistantHub`): `user{index, text, at, context}` (the PO's message, first, with the screen it was
sent from), `status{phase: queued|thinking|tool|answering|checking, tool?, step?}`,
`tool_call{id, name, args}`,
`tool_result{id, name, summary{count, ids, links?, labels?}, ms, story_id?, error?}` (`labels`: the words
beside each key on the chips, read by code), `token{text}` (a draft: not checked yet), `reset{reason}`,
`answer{text, refs, provider, model, seconds, fallback, at}`,
`usage{input_tokens, output_tokens, calls, context_tokens, context_window}` (right after a model's answer,
never after a fallback: the turn's tokens summed by code over its model calls; null tokens when a call
reported none; `context_window` from `CONTEXT_WINDOW`, null when unset; `assistant.py` says why),
`error{detail, retryable}`,
`done{reason: answered|stopped|failed}`.

The hub is in memory, per API process, like the trace hub: the checkpoint is the record, the hub the live
view. An API restart mid-turn ends the turn; the thread's next message repairs its dangling tool call.
"""

import asyncio
import json
import logging
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import lru_cache
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.activity.log import get_activity_log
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
from app.changes_routes import get_changes_context
from app.core.clock import now
from app.core.embeddings import get_embedder
from app.core.llm import LLMRouter, LLMUnavailable, ModelProvider
from app.core.settings import get_settings
from app.db.runs import finish_run, start_run
from app.db.session import get_sessionmaker
from app.feedback_routes import SqlFeedbackReader
from app.graphs.assistant import (
    CHAT_PREFIX,
    MAX_QUESTION_CHARS,
    AssistantContext,
    FocusError,
    PageContext,
    RunLog,
    new_thread_id,
    read_entries,
    read_focus,
    read_thread,
    run_turn,
    write_focus,
)
from app.graphs.assistant_base import ToolEnv
from app.graphs.assistant_budget import ContextBudget
from app.graphs.assistant_changes import ChatProposals
from app.graphs.assistant_focus import MAX_WORKING_SET, Fact, Focus
from app.graphs.assistant_refs import ObjectRef, ObjectType
from app.graphs.assistant_tools import SqlAssistantData, StoriesDrafts
from app.graphs.assistant_toolsets import TOOLSETS, ToolSetName
from app.graphs.calls import SqlCallSink
from app.graphs.changes import ChangesContext
from app.graphs.stories import StoriesContext
from app.llm_routes import Router
from app.prioritize_routes import get_ranking_sources
from app.request_routes import get_story_rows
from app.retrieval.feedback_search import SqlFeedbackSearch
from app.retrieval.knowledge_search import RENE_LEAVES_OUT, KnowledgeSearch, SqlChunkQueries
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
        self._editing: set[str] = set()  # a focus being set: no turn starts until it is written

    def begin_erase(self, thread_id: str) -> bool:
        """A delete starts: no turn may start in this thread until `end_erase`. False while a turn runs or
        its focus is being set."""
        if self.running(thread_id) or thread_id in self._erasing or thread_id in self._editing:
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

    def begin_edit(self, thread_id: str) -> bool:
        """The PO's focus edit starts: no turn may start in this thread until `end_edit`. False while a turn
        runs, or while the thread is erased or edited."""
        if self.running(thread_id) or thread_id in self._erasing or thread_id in self._editing:
            return False
        self._editing.add(thread_id)
        return True

    def editing(self, thread_id: str) -> bool:
        return thread_id in self._editing

    def end_edit(self, thread_id: str) -> None:
        self._editing.discard(thread_id)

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


@dataclass(frozen=True)
class ToolsetRuns:
    """A turn's run log that writes which tool set answered into its row (`stats.toolset`, ADR-073): what the
    workbench reads to name a chat's answers, and what tells two runs of one model apart."""

    runs: RunLog
    toolset: ToolSetName

    async def start_run(self, provider: str, model: str, thread_id: str) -> int:
        return await self.runs.start_run(provider, model, thread_id)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        await self.runs.finish_run(run_id, {**stats, "toolset": self.toolset})


def turn_context(ctx: AssistantContext, tools: ToolSetName | None) -> AssistantContext:
    """The context a turn runs in: the message's tool set (the workbench's), else the global one, written into
    its run row either way."""
    toolset = ctx.toolset if tools is None else TOOLSETS[tools]
    return replace(ctx, toolset=toolset, runs=ToolsetRuns(ctx.runs, toolset.name))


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
        # the docs' legacy pages (v1) left out of his searches, not of the index (ADR-073)
        knowledge=KnowledgeSearch(
            SqlChunkQueries(sessions), get_embedder, get_settings(), now, RENE_LEAVES_OUT
        ),
        settings=get_settings(),
        now=now,
    )


async def get_assistant_context(
    llm: Router,
    stories: Annotated[StoriesContext, Depends(get_stories_context)],
    changes: Annotated[ChangesContext, Depends(get_changes_context)],
) -> AssistantContext:
    settings = get_settings()
    writes = settings.assistant_writes  # D7: René proposes changes only when on (ADR-063)
    return AssistantContext(
        router=llm,
        tools=ToolEnv(
            data=live_assistant_data(),
            drafts=StoriesDrafts(stories),
            changes=ChatProposals(changes) if writes else None,
            activity=get_activity_log(),  # the digest and `get_activity` (ADR-064)
            activity_zone=ZoneInfo(settings.demo_timezone),
        ),
        checkpointer=await get_stories_runtime().checkpointer(),
        runs=SqlRuns(),
        demo_now=now(),
        calls=SqlCallSink(get_sessionmaker()),
        writes=writes,
        toolset=TOOLSETS[settings.assistant_tools],  # ADR-068
        budget=ContextBudget(window=settings.context_window),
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
    # The PO's own model for the chat, kept by their browser (ADR-062); None: the console's choice
    provider: ModelProvider | None = None
    # One of that provider's allowed models (TC.14); None: the console's model of it, else its default
    model: str | None = Field(default=None, min_length=1, max_length=100)
    # The turn's tool set, from the question workbench only (ADR-073); None: the global `ASSISTANT_TOOLS`
    tools: ToolSetName | None = None

    @model_validator(mode="after")
    def _model_has_its_provider(self) -> "Message":
        if self.model is not None and self.provider is None:
            raise ValueError("a model needs its provider")
        return self


class TurnStarted(BaseModel):
    turn_id: int


class ThreadState(BaseModel):
    thread_id: str
    running: bool
    turn_id: int | None  # the turn running, or the last one this process ran
    last_seq: int
    entries: list[dict[str, Any]]
    provider: str  # the chat's provider until the PO chooses one: replay, or the console's choice
    can_chat: bool  # the chat can hold a conversation (not while replay is on)


def _can_chat(llm: LLMRouter) -> bool:
    return not llm.replaying


REPLAY = "replay is on: it holds recorded answers, not conversations; turn it off in Réglages"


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
    return TurnStarted(turn_id=await start_turn(hub, ctx, llm, threads, thread_id, body))


async def start_turn(
    hub: AssistantHub,
    ctx: AssistantContext,
    llm: LLMRouter,
    threads: ThreadStore,
    thread_id: str,
    body: Message,
) -> int:
    """Starts a turn of the thread in a task of this process; returns its run id once its run row is open.
    The one way a turn starts: the chat's POST and the console's question workbench (TC.15) both call it.
    Refuses as the POST answers (`HTTPException` 409, 404, 503)."""
    if not _can_chat(llm):
        raise HTTPException(status_code=409, detail=REPLAY)
    if body.provider is not None and (why := llm.refusal(body.provider, body.model)) is not None:
        raise HTTPException(status_code=409, detail=f"the chosen model cannot answer: {why}")
    if not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # From here to `begin`, no await: two messages sent at once cannot both start a turn.
    if hub.running(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it or wait")
    if hub.erasing(thread_id):
        raise HTTPException(status_code=409, detail="this conversation is being deleted")
    if hub.editing(thread_id):
        raise HTTPException(status_code=409, detail="the focus of this conversation is being set")
    started: asyncio.Future[int] = asyncio.get_running_loop().create_future()

    def on_started(turn: int) -> None:
        hub.started(thread_id, turn)
        started.set_result(turn)

    owner: list[asyncio.Task[None]] = []  # this turn's task, once created (the emit outlives it in a draft)

    async def emit(event: Event) -> None:
        await hub.publish(thread_id, event, turn_task=owner[0])

    task = asyncio.create_task(
        _turn(
            hub,
            threads,
            replace(turn_context(ctx, body.tools), emit=emit),
            thread_id,
            body,
            on_started,
            started,
        ),
        name=f"assistant {thread_id}",
    )
    owner.append(task)
    hub.begin(thread_id, task)
    try:
        return await asyncio.shield(started)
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
        await run_turn(
            ctx, thread_id, body.text, body.context, on_started, chosen=body.provider, chosen_model=body.model
        )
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
        provider=await llm.provider_for("assistant"),
        can_chat=_can_chat(llm),
    )


# ── Focus: what the conversation is about, as the PO sees and edits it (ADR-061) ───────────────────────


class FocusRef(BaseModel):
    type: ObjectType
    id: int | str  # an int for every type but a module (its key)

    def object_ref(self) -> ObjectRef:
        return ObjectRef(self.type, self.id)


class FocusItem(FocusRef):
    ref: str  # its key, as a chip reads it (« REQ-34 », ADR-060)
    label: str | None  # read by code from a tool's data; None: the chip shows the type and the id
    facts: dict[str, Fact]


class FocusView(BaseModel):
    primary: FocusItem | None
    working_set: list[FocusItem]
    skill: str | None


class FocusEdit(BaseModel):
    primary: FocusRef | None = None
    working_set: list[FocusRef] = Field(default_factory=list, max_length=MAX_WORKING_SET)


def _item(focus: Focus, ref: ObjectRef) -> FocusItem:
    card = focus.card(ref)
    return FocusItem(type=ref.type, id=ref.id, ref=str(ref), label=card.label, facts=dict(card.facts))


def focus_view(focus: Focus) -> FocusView:
    return FocusView(
        primary=None if focus.primary is None else _item(focus, focus.primary),
        working_set=[_item(focus, ref) for ref in focus.working_set],
        skill=focus.skill,
    )


@router.get("/threads/{thread_id}/focus")
async def get_focus(thread_id: str, hub: Hub, ctx: Ctx) -> FocusView:
    """The thread's focus, from its checkpoint: empty before anything was named."""
    if not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    return focus_view(await read_focus(ctx.checkpointer, thread_id))


@router.put("/threads/{thread_id}/focus")
async def set_focus(thread_id: str, body: FocusEdit, hub: Hub, ctx: Ctx) -> FocusView:
    """Sets the focus from the chips; the next turn reads it. 422 when an object does not exist."""
    if not thread_id.startswith(CHAT_PREFIX) or not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # No await between the running check and the mark: a message cannot start a turn while it is written.
    if not hub.begin_edit(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it or wait")
    try:
        primary = None if body.primary is None else body.primary.object_ref()
        focus = await write_focus(ctx, thread_id, primary, [r.object_ref() for r in body.working_set])
    except FocusError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    finally:
        hub.end_edit(thread_id)
    return focus_view(focus)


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
