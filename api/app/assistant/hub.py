"""Holds the live side of the chat, per API process: each thread's running turn, its task and its events.

The checkpoint is the record, the hub the live view, like the trace hub. Every event gets `seq` (per thread,
increasing) and `run_id`; a subscriber resumes after the last `seq` it saw. An API restart mid-turn ends the
turn; the thread's next message repairs its dangling tool call.
"""

import asyncio
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable
from functools import lru_cache
from typing import Annotated, Any

from fastapi import Depends

KEEP_THREADS = 100  # threads whose last turn stays in memory; the oldest idle ones are dropped first
HEARTBEAT_S = 15.0  # a comment line while a long step runs (a story draft): proxies keep the stream open


Event = dict[str, Any]  # one chat event as streamed: `type`, its payload, then `seq` and `run_id`


class _Live:
    """One thread's live state: its current turn's task and events, and the condition subscribers wait on."""

    def __init__(self, owner: str | None = None) -> None:
        self.owner = owner  # who this process created the thread for; None: a thread it only ran a turn of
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
        """Whether a delete of this thread is under way."""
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
        """Whether the PO's focus edit of this thread is under way."""
        return thread_id in self._editing

    def end_edit(self, thread_id: str) -> None:
        """The focus edit ended: turns may start again."""
        self._editing.discard(thread_id)

    def create(self, thread_id: str, owner: str | None = None) -> None:
        """Starts tracking a thread created for `owner` (ADR-116), dropping the oldest idle ones beyond
        `KEEP_THREADS`."""
        self._threads[thread_id] = _Live(owner)
        for old in list(self._threads)[: max(0, len(self._threads) - self._keep)]:
            if not self.running(old):
                del self._threads[old]

    def known(self, thread_id: str) -> bool:
        """Whether this process tracks the thread."""
        return thread_id in self._threads

    def owner(self, thread_id: str) -> str | None:
        """Who this process created the thread for; None when it did not create it (or forgot it)."""
        live = self._threads.get(thread_id)
        return None if live is None else live.owner

    def running(self, thread_id: str) -> bool:
        """Whether a turn of this thread is running in this process."""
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
        """The turn's run row exists: its id becomes the events' `run_id`."""
        self._threads[thread_id].turn = turn

    def status(self, thread_id: str) -> tuple[int | None, int]:
        """The thread's current run id and last seq given; `(None, 0)` for a thread not tracked."""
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
        """Whether the thread has a turn to replay: events kept, or one still running."""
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
    """The process's one hub."""
    return AssistantHub()


Hub = Annotated[AssistantHub, Depends(get_assistant_hub)]
