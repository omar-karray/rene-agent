"""Serves the chat API (ADR-045): a thread, its turns run in the background, their events live.

| Endpoint                                    | Does                                                         |
|---------------------------------------------|--------------------------------------------------------------|
| `POST /assistant/threads {origin?}`         | 201 `{thread_id}` (`chat-<uuid>`); `origin` is the frame     |
|                                             | that started it (`product` by default)                       |
| `POST /assistant/threads/{id}/messages`     | 202 `{turn_id}` at once; the turn runs in a task of this     |
|                                             | process (`start_turn`), so a closed tab never stops it       |
| `GET /assistant/threads/{id}/events`        | server-sent events of the current turn, then live            |
| `DELETE /assistant/threads/{id}/turn`       | stops the running turn                                       |
| `GET /assistant/threads/{id}`               | what the PO saw, whether a turn runs, the last `seq`; René's |
|                                             | « after » lines at their place (`after_lines.py`)            |
| `GET`, `PUT /assistant/threads/{id}/focus`  | the focus the chips show and edit (ADR-061)                  |
| `GET /assistant/skills`                     | the skills the PO may start: name, title, description,       |
|                                             | command (ADR-091)                                            |
| `POST /assistant/threads/{id}/skill`        | `{name, target?, pinned?}` starts a skill: 200 the focus;    |
|                                             | 404 unknown skill or thread, 409 while a turn runs, 422 bad  |
|                                             | target                                                       |
| `PATCH /assistant/threads/{id}/skill`       | `{pinned}` pins the skill or unpins it (rev 2 L6.4): 200 the |
|                                             | focus; 404 unknown thread or no skill, 409 while a turn runs |
| `DELETE /assistant/threads/{id}/skill`      | leaves it (« Quitter »): 200 the focus                       |
| `GET /assistant/threads?q=&limit=`          | the history, newest activity first (`threads.py`)            |
| `PATCH /assistant/threads/{id} {title}`     | renames a conversation                                       |
| `DELETE /assistant/threads/{id}`            | 204: erases its text everywhere; runs and numbers stay       |

A message is `{text, context?, provider?, model?, tools?, guided?}`. `context` is the PO's page and
selection, rendered by code as data. `provider` and `model` are the PO's own model for the chat (ADR-062);
without them the turn runs on the console's choice for `assistant`, else the environment default; 409 when
that provider cannot answer or the model is not one it allows, 422 for a model without its provider.
`tools` (`v1` | `v2`, older stored names read as them, ADR-084) is the turn's tool set, sent by the question
workbench only; without it, `ASSISTANT_TOOLS` (ADR-068). `guided` is the button of a guided entry the PO
pressed (TC.37: `{action, proposal_id?, title?}`): code runs that step of « Analyser les retours », no model
call. A message, a focus edit and a delete are refused with 409 while a turn of the thread runs.

Events carry `seq` (per thread, increasing) and `run_id` (the turn's run row); a client resumes after
`Last-Event-ID` or `?after=`, and its reducer ignores a `seq` it has seen. 204 when this process has no turn
for the thread (an `EventSource` then stops reconnecting). The events:
`user{index, text, at, context}`, `status{phase: queued|thinking|tool|answering|checking, tool?, step?}`,
`tool_call{id, name, args}`, `tool_result{id, name, summary{count, ids, links?, labels?}, ms, story_id?,
proposal_id?, preview?, error?}`, `token{text}` (a draft, not checked yet), `reset{reason}`, `answer{text,
refs, provider, model, seconds, fallback, dropped_links?, tools?, guided?, at}` (`guided`: a step of the
guided analysis code ran, TC.37; with `flow: cleanup`, a step of the backlog's guided cleanup, rev 2 layer
4b), `usage{input_tokens, output_tokens,
calls, context_tokens, context_window}` (after a
model's answer, never after a fallback), `skill{name, pinned, by: po|rene, reason: start|auto|end|leave|pin,
line, left}` (the thread's skill changed in the turn, or René stayed in a pinned one; `line`: René's, in
French, None for the PO's own change; `left`: the skill an end or René's switch left, else None; also kept
in the thread, rev 2 L6, `skills/switch.py`), `error{turn, detail, summary, retryable}` (a failed turn,
also kept in the thread, ADR-081) and `done{reason: answered|stopped|failed}`.

Each conversation is the signed-in person's (rev 2, ADR-116, `threads.py`): the history lists their own only,
and every route on another person's thread answers 404 before anything else, never its content or its live
events. Admins included: the console's read-only view of every thread is an open decision (#10).

The hub (`hub.py`) is the live view, the checkpoint the record: an API restart mid-turn ends the turn, and the
thread's next message repairs its dangling tool call.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.activity.log import ActivityLog, get_activity_log
from app.activity.scope import acting_user
from app.assistant.after_lines import with_after_lines
from app.assistant.checkpoint import (
    FocusError,
    NoSkill,
    read_entries,
    read_focus,
    read_thread,
    write_focus,
    write_pin,
    write_skill,
)
from app.assistant.dependencies import Ctx, Threads, turn_context
from app.assistant.graph.binding import SKILL_SETS
from app.assistant.graph.state import MAX_QUESTION_CHARS, AssistantContext, PageContext
from app.assistant.guided.moves import GuidedButton
from app.assistant.hub import AssistantHub, Event, Hub
from app.assistant.memory.focus import MAX_WORKING_SET, Fact, Focus
from app.assistant.refs import ObjectRef, ObjectType, RefError, parse_ref
from app.assistant.skills.model import Skill
from app.assistant.skills.registry import SKILLS, skill_named
from app.assistant.threads import (
    LIST_MAX,
    Origin,
    ThreadStore,
    ThreadSummary,
    TitleError,
    clean_title,
    owner_of,
    project,
)
from app.assistant.tools.sets.names import ToolSetChoice
from app.assistant.turn import CHAT_PREFIX, new_thread_id, run_turn
from app.core.llm import LLMRouter, LLMUnavailable, ModelProvider
from app.platform.llm import Router

log = logging.getLogger(__name__)


router = APIRouter(prefix="/assistant", tags=["assistant"])

Activity = Annotated[ActivityLog, Depends(get_activity_log)]


def _now() -> datetime:
    """The wall clock, for the history rows' times."""
    return datetime.now(UTC)


class NewThread(BaseModel):
    thread_id: str


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)
    context: PageContext | None = None
    # The PO's own model for the chat, kept by their browser (ADR-062); None: the console's choice
    provider: ModelProvider | None = None
    # One of that provider's allowed models; None: the console's model of it, else its default
    model: str | None = Field(default=None, min_length=1, max_length=100)
    # The turn's tool set, from the question workbench only (ADR-073); None: the global `ASSISTANT_TOOLS`.
    # `v1` | `v2`, older stored names read as them (ADR-084).
    tools: ToolSetChoice | None = None
    # The button of a guided entry the PO pressed (TC.37): its card's decision, « Passer », « Arrêter »,
    # « Reprendre »; `text` is what her message shows. Code runs that step of the guided analysis.
    guided: GuidedButton | None = None

    @model_validator(mode="after")
    def _model_has_its_provider(self) -> "Message":
        """A model is one of a provider's: it comes with its provider."""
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
    provider: str  # the chat's provider until the PO chooses one: the console's choice, else the default


class NewThreadBody(BaseModel):
    origin: Origin = "product"  # the frame that starts it: René's window, or the console's bench


@router.post("/threads", status_code=201)
async def create_thread(
    hub: Hub, threads: Threads, body: Annotated[NewThreadBody | None, Body()] = None
) -> NewThread:
    """A new thread of the signed-in person's, known to this process at once and listed in their history from
    its first question."""
    thread_id = new_thread_id()
    owner = acting_user()
    hub.create(thread_id, owner)
    try:
        await threads.create(thread_id, (body or NewThreadBody()).origin, _now(), owner)
    except Exception:  # the history misses its origin; the conversation itself works (its checkpoint)
        log.exception("chat_thread: could not record a new thread")
    return NewThread(thread_id=thread_id)


async def _exists(hub: AssistantHub, ctx: AssistantContext, thread_id: str) -> bool:
    """A thread this process created, or one with a checkpoint."""
    return hub.known(thread_id) or await read_thread(ctx, thread_id) is not None


async def _owned(hub: AssistantHub, threads: ThreadStore, thread_id: str) -> None:
    """404 unless the thread is the signed-in person's (ADR-116): another person's conversation is neither
    shown nor said to exist."""
    if owner_of(await threads.owner_of(thread_id), hub.owner(thread_id)) != acting_user():
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")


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
    The one way a turn starts: the chat's POST and the console's question workbench both call it.
    Refuses as the POST answers (`HTTPException` 409, 404, 503)."""
    if body.provider is not None and (why := llm.refusal(body.provider, body.model)) is not None:
        raise HTTPException(status_code=409, detail=f"the chosen model cannot answer: {why}")
    await _owned(hub, threads, thread_id)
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
        await threads.turn_ended(thread_id, project(entries), ctx.clock(), acting_user())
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
    """The turn's task: records the question, runs the turn, projects the history row, then ends the event
    stream with `done` (answered, stopped or failed)."""

    def unblock(e: BaseException) -> None:  # the POST still waits for the run row: it must not hang
        if not started.done():
            started.set_exception(RuntimeError(f"turn ended before it started: {type(e).__name__}"))

    try:
        try:  # the title shows while the first answer is written
            await threads.question(thread_id, body.text, ctx.clock(), acting_user())
        except Exception:
            log.exception("chat_thread: could not record a question in %s", thread_id)
        await run_turn(
            ctx,
            thread_id,
            body.text,
            body.context,
            on_started,
            chosen=body.provider,
            chosen_model=body.model,
            button=body.guided,
        )
    except asyncio.CancelledError as e:
        unblock(e)
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "stopped"}, last=True)
        return  # the stop is this task's normal end
    except Exception as e:
        # A turn that started: `run_turn` recorded it in the run row and in the thread, and sent its `error`
        # event (ADR-081). One that did not (its run row could not open): the POST answers 503.
        if not isinstance(e, LLMUnavailable):  # a provider out of service is expected; anything else, a bug
            log.exception("assistant turn failed")
        unblock(e)
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "failed"}, last=True)
    else:
        # Before `done`: a client that reads the history on `done` sees this turn in it.
        await _project(threads, ctx, thread_id)
        await hub.publish(thread_id, {"type": "done", "reason": "answered"}, last=True)


def _sse(event: Event) -> str:
    """One event in the server-sent events format, its `seq` as the event id."""
    return f"id: {event['seq']}\nevent: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.get("/threads/{thread_id}/events")
async def thread_events(
    thread_id: str,
    hub: Hub,
    threads: Threads,
    after: Annotated[int, Query(ge=0)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> Response:
    """Server-sent events of the current turn, replayed after `after` (or `Last-Event-ID`), then live."""
    await _owned(hub, threads, thread_id)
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
async def stop_turn(thread_id: str, hub: Hub, threads: Threads) -> dict[str, bool]:
    """Stops the running turn; a story draft it started goes on to the PO's review."""
    await _owned(hub, threads, thread_id)
    if not hub.stop(thread_id):
        raise HTTPException(status_code=409, detail="no turn of this thread is running")
    return {"stopping": True}


@router.get("/threads/{thread_id}")
async def get_thread(
    thread_id: str, hub: Hub, ctx: Ctx, llm: Router, threads: Threads, activity: Activity
) -> ThreadState:
    """What the PO saw of the thread, with René's « after » lines at their place (`after_lines.py`), whether a
    turn runs, and the chat's provider. 404 for another person's thread, and for a thread with no message that
    this process did not create."""
    await _owned(hub, threads, thread_id)
    thread = await read_thread(ctx, thread_id)
    if thread is None and not hub.known(thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    turn, seq = hub.status(thread_id)
    return ThreadState(
        thread_id=thread_id,
        running=hub.running(thread_id),
        turn_id=turn,
        last_seq=seq,
        entries=[]
        if thread is None
        else await with_after_lines(
            thread.entries, activity=activity, thread=await threads.get(thread_id), owner=acting_user()
        ),
        provider=await llm.provider_for("assistant"),
    )


# ── Focus: what the conversation is about, as the PO sees and edits it (ADR-061) ───────────────────────


class FocusRef(BaseModel):
    type: ObjectType
    id: int | str  # an int for every type but a module (its key)

    def object_ref(self) -> ObjectRef:
        """The reference the focus holds."""
        return ObjectRef(self.type, self.id)


class FocusItem(FocusRef):
    ref: str  # its key, as a chip reads it (« REQ-34 », ADR-060)
    label: str | None  # read by code from a tool's data; None: the chip shows the type and the id
    facts: dict[str, Fact]


class SkillView(BaseModel):
    """A skill as the chat lists it (the `/` menu, the banner): never its method, only the model reads it."""

    name: str
    title: str
    description: str
    command: str  # « /organiser »
    version: int
    mode: str  # the short name René's switch line says (« Je passe en mode Analyse. », rev 2 L6.5)
    holds_subject: bool  # the subject is the skill's work: the chips cannot change it while it runs


def skill_view(skill: Skill) -> SkillView:
    """A shipped skill as the chat shows it."""
    return SkillView(
        name=skill.name,
        title=skill.title,
        description=skill.description,
        command=skill.command,
        version=skill.version,
        mode=skill.mode,
        holds_subject=skill.holds_subject,
    )


class FocusView(BaseModel):
    primary: FocusItem | None
    working_set: list[FocusItem]
    skill: SkillView | None  # the active skill (ADR-091); None outside one
    pinned: bool  # the skill is pinned (rev 2 L6.4): René never switches from it; false outside a skill


class FocusEdit(BaseModel):
    primary: FocusRef | None = None
    working_set: list[FocusRef] = Field(default_factory=list, max_length=MAX_WORKING_SET)


def _item(focus: Focus, ref: ObjectRef) -> FocusItem:
    """One focus object with its card, as a chip shows it."""
    card = focus.card(ref)
    return FocusItem(type=ref.type, id=ref.id, ref=str(ref), label=card.label, facts=dict(card.facts))


def focus_view(focus: Focus) -> FocusView:
    """The focus as the chips show it."""
    skill = skill_named(focus.skill)
    return FocusView(
        primary=None if focus.primary is None else _item(focus, focus.primary),
        working_set=[_item(focus, ref) for ref in focus.working_set],
        skill=None if skill is None else skill_view(skill),
        pinned=skill is not None and focus.pinned,
    )


@router.get("/threads/{thread_id}/focus")
async def get_focus(thread_id: str, hub: Hub, ctx: Ctx, threads: Threads) -> FocusView:
    """The thread's focus, from its checkpoint: empty before anything was named."""
    await _owned(hub, threads, thread_id)
    if not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    return focus_view(await read_focus(ctx.checkpointer, thread_id))


@router.put("/threads/{thread_id}/focus")
async def set_focus(thread_id: str, body: FocusEdit, hub: Hub, ctx: Ctx, threads: Threads) -> FocusView:
    """Sets the focus from the chips; the next turn reads it. 422 when an object does not exist; 409 when a
    turn runs, or when the thread's skill holds its subject and the edit changes it (`holds_subject`)."""
    await _owned(hub, threads, thread_id)
    if not thread_id.startswith(CHAT_PREFIX) or not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # No await between the running check and the mark: a message cannot start a turn while it is written.
    if not hub.begin_edit(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it or wait")
    try:
        primary = None if body.primary is None else body.primary.object_ref()
        current = await read_focus(ctx.checkpointer, thread_id)
        skill = skill_named(current.skill)
        if skill is not None and skill.holds_subject and primary != current.primary:
            held = f"the subject belongs to the skill {skill.name}: leave it first"
            raise HTTPException(status_code=409, detail=held)
        focus = await write_focus(ctx, thread_id, primary, [r.object_ref() for r in body.working_set])
    except FocusError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    finally:
        hub.end_edit(thread_id)
    return focus_view(focus)


# ── Skills: the PO starts, pins and leaves them (ADR-091, rev 2 L6) ─────────────────────────────────
# René's code also loads one on a clear action and leaves it on its end event, in a turn (`skills/switch.py`).


class SkillStart(BaseModel):
    name: str
    target: str | None = Field(default=None, max_length=40)  # a key: « REQ-12 », « TH-3 »
    pinned: bool = False  # a skill starts unpinned unless the PO pins it at once


class SkillPin(BaseModel):
    pinned: bool


SKILL_TARGETS: tuple[ObjectType, ...] = ("request", "theme")


@router.get("/skills")
async def list_skills(ctx: Ctx) -> list[SkillView]:
    """The skills the PO may start, for the composer's `/` menu: title, description, command. None on a
    tool set the skills are not written in (`SKILL_SETS`): there a command starts nothing."""
    if ctx.toolset.name not in SKILL_SETS:
        return []
    return [skill_view(s) for s in SKILLS.values()]


async def _edit_skill(
    thread_id: str,
    hub: AssistantHub,
    ctx: AssistantContext,
    threads: ThreadStore,
    write: Callable[[], Awaitable[Focus]],
) -> FocusView:
    """Runs `write` on the thread's skill between turns: 404 unknown (or another person's) thread, or no
    skill to pin; 409 while a turn runs; 422 bad target."""
    await _owned(hub, threads, thread_id)
    if not thread_id.startswith(CHAT_PREFIX) or not await _exists(hub, ctx, thread_id):
        raise HTTPException(status_code=404, detail=f"unknown thread {thread_id}")
    # No await between the running check and the mark: a message cannot start a turn while it is written.
    if not hub.begin_edit(thread_id):
        raise HTTPException(status_code=409, detail="a turn of this thread is running: stop it or wait")
    try:
        focus = await write()
    except FocusError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except NoSkill as e:
        raise HTTPException(status_code=404, detail="no skill to pin in this conversation") from e
    finally:
        hub.end_edit(thread_id)
    return focus_view(focus)


@router.post("/threads/{thread_id}/skill")
async def start_skill(thread_id: str, body: SkillStart, hub: Hub, ctx: Ctx, threads: Threads) -> FocusView:
    """Starts a skill on the thread (the chat's button; a `/organiser` message does the same in its turn):
    its tools are bound and its method loaded from the next turn on. `target`, a request or a theme, becomes
    the subject. It starts unpinned unless `pinned` (the same skill started again too). 404 for a skill this
    API does not ship."""
    if skill_named(body.name) is None or ctx.toolset.name not in SKILL_SETS:
        raise HTTPException(status_code=404, detail=f"unknown skill {body.name} on this tool set")
    target: ObjectRef | None = None
    if body.target is not None:
        try:
            target = parse_ref(body.target, SKILL_TARGETS)
        except RefError as e:
            raise HTTPException(status_code=422, detail=str(e)) from e
    return await _edit_skill(
        thread_id,
        hub,
        ctx,
        threads,
        lambda: write_skill(ctx, thread_id, body.name, target, pinned=body.pinned),
    )


@router.patch("/threads/{thread_id}/skill")
async def pin_skill(thread_id: str, body: SkillPin, hub: Hub, ctx: Ctx, threads: Threads) -> FocusView:
    """Pins the thread's skill, or unpins it (📌, rev 2 L6.4). Pinned, René never switches to another skill
    nor leaves it on its end event; he still does every base action. 404 when no skill is active."""
    return await _edit_skill(thread_id, hub, ctx, threads, lambda: write_pin(ctx, thread_id, body.pinned))


@router.delete("/threads/{thread_id}/skill")
async def leave_skill(thread_id: str, hub: Hub, ctx: Ctx, threads: Threads) -> FocusView:
    """Leaves the thread's skill (« Quitter »), its pin with it: the next turn binds the set's tools again."""
    return await _edit_skill(thread_id, hub, ctx, threads, lambda: write_skill(ctx, thread_id, None))


# ── History: list, rename, delete ──────────────────────────────────────────────────────────────────


@router.get("/threads")
async def list_threads(
    threads: Threads,
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=LIST_MAX)] = 50,
) -> list[ThreadSummary]:
    """The signed-in person's conversations that have a question, newest activity first; `q`: a substring of
    the title or the text, case and accents ignored."""
    return await threads.search(q.strip() if q and q.strip() else None, limit, acting_user())


class Rename(BaseModel):
    title: str = Field(max_length=400)  # checked once trimmed and collapsed: 1 to 80 characters


@router.patch("/threads/{thread_id}")
async def rename_thread(thread_id: str, body: Rename, hub: Hub, threads: Threads) -> ThreadSummary:
    """Renames a conversation. 422 for a title empty or too long once trimmed."""
    await _owned(hub, threads, thread_id)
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
    await _owned(hub, threads, thread_id)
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
