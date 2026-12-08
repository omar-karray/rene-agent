"""The workbench's queue: which turn runs when, in this API process, and what each one writes.

**One lane per provider.** A lane runs its jobs one after the other, in the order they came; lanes run side by
side. So two chats on the Mac mini (`local`, one model loaded at a time) answer one after the other, a local
chat and a Mistral chat answer together, and the bench never has more than one turn per provider going: it
never floods the model server the PO's own chat also uses. The rule is `lane_of`, tested on its own.

**A job** is one (question, chat) asked once: a turn (`Turns.ask`), its end (`Turns.wait`), the row filled
(`model.filled`). Alone, the turn opens a fresh thread; in a conversation (TC.17), it is the next turn of the
chat's conversation thread (the first opens it). A job whose question and chat are already queued or running
is not queued again. « Stop » empties the session's queues and stops its running turns; a turn stopped before
its row exists is stopped as soon as it has one.

**A conversation's turns run one after the other, in the order they came:** all of them wait in one lane (the
lane its turns already wait in, else its provider's), so its thread never has two turns at once. The routes
refuse a model of another provider while a conversation still has turns waiting (the provider rule above).

The queue and the chats' current conversations live in memory, like the chat's turns: an API restart ends the
queue, and the rows it left `running` are written `failed` when the session is next read
(`BenchStore.settle_orphans`); a chat's conversation is then the one its latest answers were asked in.
"""

import asyncio
import logging
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from app.assistant.graph.state import PageContext
from app.bench.model import SLOTS, AnswerFill, ModelChoice, NewAnswer, Pending, TurnEnd, filled
from app.bench.store import BenchStore
from app.db.models import BenchMode, BenchSlot, BenchStatus

log = logging.getLogger(__name__)

JobKey = tuple[int, str, BenchSlot]  # (session, question, chat)


class TurnRefused(Exception):
    """The turn could not start (the model refused, the database down): the row says why."""


@dataclass(frozen=True)
class Asked:
    """A turn that started: its thread, its place in it, its run, and what the run row says it runs on."""

    thread_id: str
    turn: int
    run_id: int
    provider: str
    model: str


class Turns(Protocol):
    """René's chat, as the bench drives it (`turns.LiveTurns`; a fake in the tests)."""

    def model_name(self, choice: ModelChoice) -> str:
        """The model a choice runs on, before any run says it (a refused turn's row)."""
        ...

    async def ask(
        self, text: str, context: PageContext | None, choice: ModelChoice, thread_id: str | None
    ) -> Asked:
        """Starts a turn: the next one of `thread_id`, or the first of a fresh `console` thread (None);
        raises `TurnRefused`."""
        ...

    async def wait(self, asked: Asked) -> TurnEnd:
        """Waits for the turn's end; returns how it ended, its thread's entries and its run."""
        ...

    def stop(self, thread_id: str) -> None: ...


@dataclass(eq=False)
class Conversation:
    """One chat's conversation in a session (TC.17): the thread its questions are asked in, in order.
    `thread_id` None: a new conversation, which its first question opens. Compared by identity: the jobs of
    one conversation hold the same object."""

    thread_id: str | None = None


@dataclass(frozen=True)
class Job:
    session_id: int
    question_id: str
    slot: BenchSlot
    text: str  # as the PO edited it, else the set's
    context: PageContext | None
    choice: ModelChoice
    conversation: Conversation | None = None  # None: asked alone, in a fresh thread

    @property
    def key(self) -> JobKey:
        return (self.session_id, self.question_id, self.slot)

    @property
    def mode(self) -> BenchMode:
        return BenchMode.ALONE if self.conversation is None else BenchMode.CONVERSATION


@dataclass(frozen=True)
class Ports:
    """What a job writes to and asks through, taken from the request that queued it."""

    store: BenchStore
    turns: Turns


def lane_of(choice: ModelChoice) -> str:
    """The queue a choice waits in: its provider. One model server, one turn at a time from the bench."""
    return choice.provider


@dataclass
class _Running:
    job: Job
    turns: Turns
    thread_id: str | None = None
    stopped: bool = False

    def stop(self) -> None:
        self.stopped = True
        if self.thread_id is not None:
            self.turns.stop(self.thread_id)


@dataclass
class _Lane:
    queue: deque[tuple[Job, Ports]] = field(default_factory=deque)
    worker: asyncio.Task[None] | None = None
    current: _Running | None = None

    def jobs(self) -> list[Job]:
        """Its jobs, the running one first."""
        return ([self.current.job] if self.current is not None else []) + [job for job, _ in self.queue]


class BenchRunner:
    """The bench's lanes and the chats' current conversations in this process. Every method but `idle` is
    synchronous: no await between a check and the change it guards, so two requests cannot queue the same job
    twice."""

    def __init__(self) -> None:
        self._lanes: dict[str, _Lane] = {}
        self._conversations: dict[tuple[int, BenchSlot], Conversation] = {}

    # ── Conversations ──

    def conversation(self, session_id: int, slot: BenchSlot, stored: str | None) -> Conversation:
        """The chat's current conversation: the one this process holds, else the one its answers were last
        asked in (`stored`: that thread, None when it has none)."""
        return self._conversations.setdefault((session_id, slot), Conversation(stored))

    def conversation_lane(self, conversation: Conversation) -> str | None:
        """The lane where the conversation's turns are queued or running; None when none is."""
        for name, lane in self._lanes.items():
            if any(job.conversation is conversation for job in lane.jobs()):
                return name
        return None

    def conversing(self, session_id: int) -> bool:
        """A turn of one of the session's conversations is queued or running."""
        return any(
            job.session_id == session_id and job.conversation is not None
            for lane in self._lanes.values()
            for job in lane.jobs()
        )

    def new_conversations(self, session_id: int, slots: Sequence[BenchSlot] = SLOTS) -> bool:
        """Starts a new conversation in each chat of the session (`slots`: those chats only; the earlier
        conversations keep their answers); False, and nothing changes, while a turn of one of its
        conversations is queued or running."""
        if self.conversing(session_id):
            return False
        for slot in slots:
            self._conversations[(session_id, slot)] = Conversation()
        return True

    def forget(self, session_id: int) -> None:
        """The session is deleted: its conversations go."""
        for slot in SLOTS:
            self._conversations.pop((session_id, slot), None)

    # ── The queue ──

    def state(self, key: JobKey) -> Pending | None:
        for lane in self._lanes.values():
            if lane.current is not None and lane.current.job.key == key:
                return "running"
            if any(job.key == key for job, _ in lane.queue):
                return "queued"
        return None

    def pending(self, session_id: int) -> dict[tuple[str, BenchSlot], Pending]:
        """The session's (question, chat) pairs queued or running now."""
        out: dict[tuple[str, BenchSlot], Pending] = {}
        for lane in self._lanes.values():
            for job, _ in lane.queue:
                if job.session_id == session_id:
                    out[(job.question_id, job.slot)] = "queued"
            if lane.current is not None and lane.current.job.session_id == session_id:
                out[(lane.current.job.question_id, lane.current.job.slot)] = "running"
        return out

    def enqueue(self, jobs: Sequence[Job], ports: Ports) -> int:
        """Queues each job not already queued or running; returns how many were queued."""
        queued = 0
        for job in jobs:
            if self.state(job.key) is not None:
                continue
            name = self._lane_for(job)
            lane = self._lanes.setdefault(name, _Lane())
            lane.queue.append((job, ports))
            queued += 1
            if lane.worker is None:
                lane.worker = asyncio.create_task(self._work(lane), name=f"bench {name}")
        return queued

    def _lane_for(self, job: Job) -> str:
        """A conversation's turn waits behind its earlier ones (one thread, one turn at a time, in order);
        any other job in its provider's lane."""
        if job.conversation is not None and (lane := self.conversation_lane(job.conversation)) is not None:
            return lane
        return lane_of(job.choice)

    def stop(self, session_id: int) -> int:
        """Drops the session's queued jobs and stops its running turns; returns how many jobs it ended."""
        ended = 0
        for lane in self._lanes.values():
            kept = deque((j, p) for j, p in lane.queue if j.session_id != session_id)
            ended += len(lane.queue) - len(kept)
            lane.queue = kept
            if (
                lane.current is not None
                and lane.current.job.session_id == session_id
                and not lane.current.stopped
            ):
                lane.current.stop()
                ended += 1
        return ended

    async def idle(self) -> None:
        """Waits until every lane has run its queue (the tests)."""
        while workers := [lane.worker for lane in self._lanes.values() if lane.worker is not None]:
            await asyncio.gather(*workers)

    async def _work(self, lane: _Lane) -> None:
        try:
            while lane.queue:
                job, ports = lane.queue.popleft()
                lane.current = _Running(job, ports.turns)
                try:
                    await ask(job, ports, lane.current)
                except Exception:  # a bug or the database: logged, the lane goes on with the next question
                    log.exception("bench: %s on %s failed", job.question_id, job.slot)
                finally:
                    lane.current = None
        finally:
            lane.worker = None


async def ask(job: Job, ports: Ports, running: _Running) -> None:
    """One job: the turn (in a fresh thread, or the next of its conversation's), its row opened when it
    starts, filled when it ends. A refused turn reached no thread: its row keeps none, and turn 1, alone or
    not."""
    store, turns = ports.store, ports.turns
    opened = NewAnswer(
        session_id=job.session_id,
        question_id=job.question_id,
        slot=job.slot,
        provider=job.choice.provider,
        model=turns.model_name(job.choice),
        question=job.text,
        mode=job.mode,
    )
    conversation = job.conversation
    try:
        asked = await turns.ask(
            job.text, job.context, job.choice, conversation.thread_id if conversation else None
        )
    except TurnRefused as e:
        await store.add_answer(
            opened.model_copy(update={"status": BenchStatus.FAILED, "error": str(e)[:500]})
        )
        return
    if conversation is not None:
        conversation.thread_id = asked.thread_id  # its first turn opened it; the next ones follow in it
    running.thread_id = asked.thread_id
    if running.stopped:  # « Stop » came while the turn was starting
        turns.stop(asked.thread_id)
    answer_id = await store.add_answer(
        opened.model_copy(
            update={
                "thread_id": asked.thread_id,
                "turn": asked.turn,
                "run_id": asked.run_id,
                "provider": asked.provider,
                "model": asked.model,
            }
        )
    )
    try:
        fill = filled(await turns.wait(asked), asked.turn)
    except Exception as e:  # the thread could not be read back: the row says so, the lane goes on
        log.exception("bench: reading the end of %s failed", asked.thread_id)
        fill = AnswerFill.failed(f"{type(e).__name__}: {e}")
    await store.finish_answer(answer_id, fill)
