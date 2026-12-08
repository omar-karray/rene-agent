"""René's chat as the workbench drives it: the same thread creation and the same turn start as the chat's own
routes (`assistant.routes.create_thread`, `assistant.routes.start_turn`), so a bench answer is the answer a
PO would get in the chat, with its events, its run row, its model calls and its checkpoint.

Asked alone, a question opens a fresh thread of origin `console`: no history leaks from one question to the
next. Asked in a conversation (TC.17), it is the next turn of the chat's conversation thread, with its history
and its focus, as a PO's follow-up in the app. René's history lists the bench's threads with the console's.
"""

from dataclasses import dataclass
from typing import Protocol

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.assistant.checkpoint import read_entries
from app.assistant.graph.state import AssistantContext, PageContext
from app.assistant.hub import AssistantHub
from app.assistant.routes import Message, NewThreadBody, create_thread, start_turn
from app.assistant.threads import ThreadStore
from app.bench.model import ModelChoice, RunRecord, TurnEnd, TurnReason, next_turn
from app.bench.runner import Asked, TurnRefused
from app.core.llm import LLMRouter
from app.db.models import Run

LOST = "the turn's events were lost (the API restarted?)"
GONE = "the conversation's thread is gone (deleted from René's history): start a new conversation"


def message_of(text: str, context: PageContext | None, choice: ModelChoice) -> Message:
    """The chat message a bench question is sent as: the one place the chat's model choice joins the turn
    (`Message.provider` / `Message.model`, ADR-066; `Message.tools`, ADR-073). The row still records the model
    and the tool set from the run row: what ran, not what was asked for."""
    return Message(
        text=text, context=context, provider=choice.provider, model=choice.model, tools=choice.tools
    )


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


@dataclass(frozen=True)
class LiveTurns:
    """`Turns` on this process's chat: its hub (the turns' tasks and events), its context, its router."""

    hub: AssistantHub
    ctx: AssistantContext
    llm: LLMRouter
    threads: ThreadStore
    runs: RunReader

    def model_name(self, choice: ModelChoice) -> str:
        return choice.model or self.llm.configs[choice.provider].model

    async def ask(
        self, text: str, context: PageContext | None, choice: ModelChoice, thread_id: str | None
    ) -> Asked:
        """The turn's place is read from the thread's checkpoint: the record matches the thread even when the
        PO also wrote in it from René's history."""
        if thread_id is None:
            thread_id = (
                await create_thread(self.hub, self.threads, NewThreadBody(origin="console"))
            ).thread_id
            turn = 1
        else:
            turn = next_turn(await read_entries(self.ctx.checkpointer, thread_id))
        try:
            run_id = await start_turn(
                self.hub, self.ctx, self.llm, self.threads, thread_id, message_of(text, context, choice)
            )
        except HTTPException as e:
            raise TurnRefused(GONE if e.status_code == 404 else str(e.detail)) from e
        run = await self.runs.run(run_id)
        return Asked(
            thread_id=thread_id,
            turn=turn,
            run_id=run_id,
            provider=(run.provider if run else None) or choice.provider,
            model=(run.model if run else None) or self.model_name(choice),
        )

    async def wait(self, asked: Asked) -> TurnEnd:
        """Follows the turn's events to `done` (the chat's own stream, from its first event), then reads the
        thread back from its checkpoint and the run from its row."""
        reason: TurnReason | None = None
        error: str | None = None
        async for event in self.hub.subscribe(asked.thread_id):
            if event is None:  # a heartbeat
                continue
            if event["type"] == "error":
                error = str(event.get("detail") or "") or None
            elif event["type"] == "done":
                reason = event["reason"]
        if reason is None:  # the stream ended without `done`: this process no longer holds the turn
            reason, error = "failed", LOST
        entries = await read_entries(self.ctx.checkpointer, asked.thread_id)
        return TurnEnd(reason=reason, error=error, entries=entries, run=await self.runs.run(asked.run_id))

    def stop(self, thread_id: str) -> None:
        self.hub.stop(thread_id)
