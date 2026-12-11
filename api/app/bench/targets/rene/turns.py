"""René's chat as the bench drives it: the same thread creation and the same turn start as the chat's own
routes (`assistant.routes.create_thread`, `assistant.routes.start_turn`), so a bench answer is the answer a
PO would get in the chat, with its events, its run row, its model calls and its checkpoint.

Asked alone, a question opens a fresh thread of origin `console`: no history leaks from one question to the
next. Asked in a conversation (TC.17), it is the next turn of the session's conversation thread, with its
history and its focus, as a PO's follow-up in the app. A question with a page is sent with it and its
selection (`SetQuestion.screen`, lane E4). René's history lists the bench's threads with the console's.

The session's model is sent as the chat's choice (`Message.provider` / `Message.model`, ADR-066); the tool set
is the app's own (`ASSISTANT_TOOLS`): a session picks none (ADR-120), its run records the one it ran with.

`LiveThreads` reads one of René's threads for a set taken from it (TC.31, ADR-093): its entries from its
checkpoint, whether this process runs a turn of it, its title in the history and its run rows. A read only.
"""

from dataclasses import dataclass, field
from typing import Protocol

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant.checkpoint import read_entries
from app.assistant.graph.state import AssistantContext, PageContext
from app.assistant.hub import AssistantHub
from app.assistant.routes import Message, NewThreadBody, create_thread, start_turn
from app.assistant.threads import ThreadStore, thread_runs
from app.bench.target import AskInput, Started, TurnRefused, TurnResult
from app.bench.targets.rene.ending import RunRecord, TurnEnd, TurnReason, filled, kind_of_cause, next_turn
from app.bench.targets.rene.questions import screen
from app.bench.targets.rene.recording import ThreadRead, ThreadRun
from app.core.llm import PROVIDERS, LLMRouter, ModelProvider
from app.db.models import BenchErrorKind, Run

LOST = "the turn's events were lost (the API restarted?)"
GONE = "the conversation's thread is gone (deleted from René's history): start a new conversation"


def message_of(text: str, context: PageContext | None, provider: ModelProvider, model: str) -> Message:
    """The chat message a bench question is sent as: the one place the session's model joins the turn. The
    row still records the model from the run row: what ran, not what was asked for."""
    return Message(text=text, context=context, provider=provider, model=model)


def provider_of(name: str) -> ModelProvider | None:
    """A session's provider as the chat names it; None for one René does not run."""
    return next((p for p in PROVIDERS if p == name), None)


class RunReader(Protocol):
    async def run(self, run_id: int) -> RunRecord | None: ...


class SqlRunReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def run(self, run_id: int) -> RunRecord | None:
        async with self._sessions() as session:
            row = (
                await session.execute(select(Run.provider, Run.model, Run.stats).where(Run.id == run_id))
            ).first()
        return None if row is None else RunRecord(provider=row[0], model=row[1], stats=row[2] or {})


@dataclass
class LiveTurn:
    """One turn of René's chat, running: `result` follows its events to `done`, then reads the thread back
    from its checkpoint and the run from its row."""

    hub: AssistantHub
    ctx: AssistantContext
    runs: RunReader
    begun: Started
    _stopped: bool = field(default=False, init=False)

    @property
    def started(self) -> Started:
        return self.begun

    async def result(self) -> TurnResult:
        """A failure's kind is whom its `error` event blames (`cause`, ADR-096); a stream that ended without
        `done` lost the turn: `interrupted`."""
        reason: TurnReason | None = None
        error: str | None = None
        kind: BenchErrorKind | None = None
        async for event in self.hub.subscribe(self.begun.thread_id):
            if event is None:  # a heartbeat
                continue
            if event["type"] == "error":
                error = str(event.get("detail") or "") or None
                kind = kind_of_cause(event.get("cause"))
            elif event["type"] == "done":
                reason = event["reason"]
        if reason is None:  # the stream ended without `done`: this process no longer holds the turn
            reason, error, kind = "failed", LOST, BenchErrorKind.INTERRUPTED
        entries = await read_entries(self.ctx.checkpointer, self.begun.thread_id)
        run = await self.runs.run(self.begun.run_id) if self.begun.run_id is not None else None
        end = TurnEnd(reason=reason, error=error, error_kind=kind, entries=entries, run=run)
        return filled(end, self.begun.turn)

    def stop(self) -> None:
        self.hub.stop(self.begun.thread_id)


@dataclass(frozen=True)
class LiveTurns:
    """Turns on this process's chat: its hub (the turns' tasks and events), its context, its router."""

    hub: AssistantHub
    ctx: AssistantContext
    llm: LLMRouter
    threads: ThreadStore
    runs: RunReader

    async def start(self, q: AskInput) -> LiveTurn:
        """The turn's place is read from the thread's checkpoint: the record matches the thread even when the
        PO also wrote in it from René's history. Our own refusal of the session's model (not configured, not
        allowed, masking off) is René's failure (ADR-096), told before a thread is opened; any other refusal
        (the thread gone or busy, the run row not opened) is the bench's: `interrupted`."""
        provider = provider_of(q.provider)
        if provider is None:
            raise TurnRefused(f"René runs no provider {q.provider!r}", BenchErrorKind.RENE)
        if (why := self.llm.refusal(provider, q.model)) is not None:
            raise TurnRefused(f"the session's model cannot answer: {why}", BenchErrorKind.RENE)
        thread_id = q.thread_id
        if thread_id is None:
            thread_id = (
                await create_thread(self.hub, self.threads, NewThreadBody(origin="console"))
            ).thread_id
            turn = 1
        else:
            turn = next_turn(await read_entries(self.ctx.checkpointer, thread_id))
        message = message_of(q.text, screen(q.question), provider, q.model)
        try:
            run_id = await start_turn(self.hub, self.ctx, self.llm, self.threads, thread_id, message)
        except HTTPException as e:
            raise TurnRefused(GONE if e.status_code == 404 else str(e.detail)) from e
        run = await self.runs.run(run_id)
        begun = Started(
            thread_id=thread_id,
            turn=turn,
            run_id=run_id,
            provider=(run.provider if run else None) or q.provider,
            model=(run.model if run else None) or q.model,
        )
        return LiveTurn(self.hub, self.ctx, self.runs, begun)


@dataclass(frozen=True)
class LiveThreads:
    """`recording.ThreadReader` on this process's chat: what the PO saw (the checkpoint), whether a turn of
    the thread runs here (the hub), its title (René's history) and its runs (`stats.thread_id`, in order)."""

    hub: AssistantHub
    ctx: AssistantContext
    threads: ThreadStore
    sessions: async_sessionmaker[AsyncSession]

    async def read(self, thread_id: str) -> ThreadRead:
        entries = await read_entries(self.ctx.checkpointer, thread_id)
        summary = await self.threads.get(thread_id)
        async with self.sessions() as session:
            rows = await session.execute(
                select(Run.id, Run.provider, Run.model, Run.stats)
                .where(Run.id.in_(thread_runs(thread_id)))
                .order_by(Run.id)
            )
            runs = [
                ThreadRun(id=i, provider=provider, model=model, stats=stats or {})
                for i, provider, model, stats in rows.tuples()
            ]
        return ThreadRead(
            thread_id=thread_id,
            entries=entries,
            known=self.hub.known(thread_id) or summary is not None,
            running=self.hub.running(thread_id),
            title=summary.title if summary is not None else None,
            runs=runs,
        )
