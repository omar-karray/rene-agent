"""The bench's queue: which turn runs when, in this API process, and what each one writes.

**One lane per provider.** A lane runs its jobs one after the other, in the order they came; lanes run side by
side. So two sessions on the self-hosted server (one model loaded at a time) answer one after the other, a
local session and a cloud session answer together, and the bench never has more than one turn per provider
going: it never floods the model server the PO's own chat also uses.

**A job** is one question of one session asked once: the target starts the turn (`BenchTarget.ask`), the row
opens with the turn's thread and run (so the chat view shows it live), the turn's end fills it. Asked alone,
the turn opens a fresh thread; in a conversation (TC.17), it is the next turn of the session's conversation
(the first opens it). A question queued or running in its session is not queued twice. « Stop » empties
the session's queue and stops its running turn; a turn stopped before its row exists is stopped as soon as it
starts.

**A thread is released when it ends** (ADR-100): once a job's thread has no turn left in its lane (asked
alone, the last step of a conversation, or the rest stopped), `BenchTarget.release` tidies what it wrote (René
takes back the changes it applied), so the next scenario reads the data the first one read.

**A launch that writes has a lane of its own** (`WRITES_LANE`, ADR-100): two such sessions act on the same
rows, so their turns run one at a time across providers, each launch whole and its threads released before
the next one starts. That lane may run beside a provider's own: launch nothing else while it runs.

**A conversation's turns run one after the other, in the order they came:** they all wait in one lane (the
one its turns already wait in, else the job's own), so its thread never has two turns at once.

The queue and each session's current conversation live in memory, like the chat's turns: an API restart ends
the queue, and the rows it left `running` are written `failed`, `interrupted` (not answered, ADR-096), when
the session is next read (`BenchStore.settle_orphans`); a session's conversation is then the one its latest
answers were asked in.
"""

import asyncio
import logging
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from app.bench.model import NewAnswer, Pending, SessionActivity
from app.bench.store import BenchStore
from app.bench.target import AskInput, BenchTarget, RunningTurn, TurnRefused, TurnResult
from app.db.models import BenchErrorKind, BenchStatus

log = logging.getLogger(__name__)

JobKey = tuple[int, str]  # (session, question)
WRITES_LANE = "writes"  # every launch that writes: one turn at a time across providers (ADR-100)


@dataclass(eq=False)
class Conversation:
    """A session's conversation (TC.17): the thread its questions are asked in, in order. `thread_id` None: a
    new conversation, which its first question opens. Compared by identity: the jobs of one conversation hold
    the same object."""

    thread_id: str | None = None


@dataclass(frozen=True)
class Job:
    session_id: int
    set_id: str  # what the bench's activity names
    ask: AskInput  # the question, the text to send, the session's model
    conversation: Conversation | None = None  # None: asked alone, in a fresh thread
    writes: bool = False  # its launch holds a question that writes: it waits in `WRITES_LANE`

    @property
    def key(self) -> JobKey:
        return (self.session_id, self.ask.question.id)

    @property
    def lane(self) -> str:
        return WRITES_LANE if self.writes else self.ask.provider


@dataclass(frozen=True)
class Ports:
    """What a job writes to and asks through, taken from the request that queued it."""

    store: BenchStore
    target: BenchTarget


@dataclass
class _Running:
    job: Job
    turn: RunningTurn | None = None
    stopped: bool = False

    def stop(self) -> None:
        self.stopped = True
        if self.turn is not None:
            self.turn.stop()


@dataclass
class _Lane:
    queue: deque[tuple[Job, Ports]] = field(default_factory=deque)
    worker: asyncio.Task[None] | None = None
    current: _Running | None = None

    def jobs(self) -> list[Job]:
        """Its jobs, the running one first."""
        return ([self.current.job] if self.current is not None else []) + [job for job, _ in self.queue]


class BenchRunner:
    """The bench's lanes and the sessions' current conversations in this process. Every method but `idle` is
    synchronous: no await between a check and the change it guards, so two requests cannot queue the same job
    twice."""

    def __init__(self) -> None:
        self._lanes: dict[str, _Lane] = {}
        self._conversations: dict[int, Conversation] = {}

    # ── Conversations ──

    def conversation(self, session_id: int, stored: str | None) -> Conversation:
        """The session's current conversation: the one this process holds, else the one its answers were last
        asked in (`stored`: that thread, None when it has none)."""
        return self._conversations.setdefault(session_id, Conversation(stored))

    def conversing(self, session_id: int) -> bool:
        """A turn of the session's conversations is queued or running."""
        return any(
            job.session_id == session_id and job.conversation is not None
            for lane in self._lanes.values()
            for job in lane.jobs()
        )

    def new_conversation(self, session_id: int) -> bool:
        """Starts a new conversation in the session (the earlier ones keep their answers); False, and nothing
        changes, while a turn of its conversation is queued or running."""
        if self.conversing(session_id):
            return False
        self._conversations[session_id] = Conversation()
        return True

    def forget(self, session_id: int) -> None:
        """The session is deleted: its conversation goes."""
        self._conversations.pop(session_id, None)

    # ── The queue ──

    def state(self, key: JobKey) -> Pending | None:
        for lane in self._lanes.values():
            if lane.current is not None and lane.current.job.key == key:
                return "running"
            if any(job.key == key for job, _ in lane.queue):
                return "queued"
        return None

    def pending(self, session_id: int) -> dict[str, Pending]:
        """The session's questions queued or running now."""
        out: dict[str, Pending] = {}
        for lane in self._lanes.values():
            for job, _ in lane.queue:
                if job.session_id == session_id:
                    out[job.ask.question.id] = "queued"
            if lane.current is not None and lane.current.job.session_id == session_id:
                out[lane.current.job.ask.question.id] = "running"
        return out

    def activity(self) -> list[SessionActivity]:
        """Every session with turns queued or running now, by session id, with how many wait and how many run.
        Read from the lanes in memory: no database, cheap to poll."""
        found: dict[int, SessionActivity] = {}

        def of(job: Job) -> SessionActivity:
            return found.setdefault(
                job.session_id, SessionActivity(session_id=job.session_id, set_id=job.set_id)
            )

        for lane in self._lanes.values():
            if lane.current is not None:
                of(lane.current.job).running += 1
            for job, _ in lane.queue:
                of(job).queued += 1
        return [found[session_id] for session_id in sorted(found)]

    def enqueue(self, jobs: Sequence[Job], ports: Ports) -> int:
        """Queues each job not already queued or running; returns how many were queued."""
        queued = 0
        for job in jobs:
            if self.state(job.key) is not None:
                continue
            name = self._conversation_lane(job.conversation) or job.lane
            lane = self._lanes.setdefault(name, _Lane())
            lane.queue.append((job, ports))
            queued += 1
            if lane.worker is None:
                lane.worker = asyncio.create_task(self._work(lane), name=f"bench {name}")
        return queued

    def _conversation_lane(self, conversation: Conversation | None) -> str | None:
        """The lane where the conversation's turns are queued or running; None when none is."""
        if conversation is None:
            return None
        for name, lane in self._lanes.items():
            if any(job.conversation is conversation for job in lane.jobs()):
                return name
        return None

    def stop(self, session_id: int) -> int:
        """Drops the session's queued jobs and stops its running turn; returns how many jobs it ended."""
        ended = 0
        for lane in self._lanes.values():
            kept = deque((j, p) for j, p in lane.queue if j.session_id != session_id)
            ended += len(lane.queue) - len(kept)
            lane.queue = kept
            current = lane.current
            if current is not None and current.job.session_id == session_id and not current.stopped:
                current.stop()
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
                lane.current = running = _Running(job)
                try:
                    await ask(job, ports, running)
                except Exception:  # a bug or the database: logged, the lane goes on with the next question
                    log.exception("bench: %s of session %s failed", job.ask.question.id, job.session_id)
                finally:
                    lane.current = None
                thread = running.turn.started.thread_id if running.turn is not None else None
                if thread is not None and not _continues(job, lane):
                    await _release(ports, thread)
        finally:
            lane.worker = None


def _continues(job: Job, lane: _Lane) -> bool:
    """A turn of the job's conversation still waits in its lane (its turns all wait in one)."""
    return job.conversation is not None and any(j.conversation is job.conversation for j, _ in lane.queue)


async def _release(ports: Ports, thread_id: str) -> None:
    """The ended thread released to its target; a failure is logged, the lane goes on."""
    try:
        await ports.target.release(thread_id)
    except Exception:
        log.exception("bench: releasing %s failed", thread_id)


async def ask(job: Job, ports: Ports, running: _Running) -> None:
    """One job: the turn (in a fresh thread, or the next of its conversation's), its row opened as it starts,
    filled when it ends. A refused turn reached no thread: its row keeps none, and turn 1."""
    store, target = ports.store, ports.target
    opened = NewAnswer(
        session_id=job.session_id,
        question_id=job.ask.question.id,
        provider=job.ask.provider,
        model=job.ask.model,
        question=job.ask.text,
    )
    conversation = job.conversation
    thread = conversation.thread_id if conversation is not None else None
    try:
        turn = await target.ask(replace(job.ask, thread_id=thread))
    except TurnRefused as e:
        refused = {"status": BenchStatus.FAILED, "error": str(e)[:500], "error_kind": e.kind}
        await store.add_answer(opened.model_copy(update=refused))
        return
    started = turn.started
    if conversation is not None:
        conversation.thread_id = started.thread_id  # its first turn opened it; the next ones follow in it
    running.turn = turn
    if running.stopped:  # « Stop » came while the turn was starting
        turn.stop()
    answer_id = await store.add_answer(
        opened.model_copy(
            update={
                "thread_id": started.thread_id,
                "turn": started.turn,
                "run_id": started.run_id,
                "provider": started.provider,
                "model": started.model,
            }
        )
    )
    try:
        result = await turn.result()
    except Exception as e:  # the turn could not be read back: the row says so, the lane goes on
        log.exception("bench: reading the end of %s failed", started.thread_id)
        # the bench lost the turn's end, whatever the target answered: not answered (ADR-096)
        result = TurnResult.failed(f"{type(e).__name__}: {e}", BenchErrorKind.INTERRUPTED)
    await store.finish_answer(answer_id, result)
