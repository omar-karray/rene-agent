"""One draft per request at a time, everywhere (S2; review D7, owner decision 6 of §2).

v1 kept this registry private to René's tool (`_drafting` in `assistant/tools/live.py`): the page's
`POST /stories/draft` and a batch did not see it, so two clicks, or the page and the chat, made two drafts.
Here it is process-wide and serves the route, the batch and `start_story` (which René's tool calls, so its own
registry keeps working unchanged until its import switch):

- a request with a draft **in flight** joins it (the caller awaits the same task);
- a request with a draft **waiting** for the PO returns that story instead of drafting another.

The task runs in a fresh `contextvars.Context`, so the story graph starts as a root graph with its own
thread, never as a subgraph of a caller's run (René's reason, kept). Only the acting user and the
conversation are carried over (`activity/scope.py`): the draft's run and events still name the person who
asked for it, and a draft René wrote in a chat turn is recorded in that conversation, so its own « after »
lines leave it out (it said it already, rev 2 layer 4b).
"""

import asyncio
import contextvars
from collections.abc import Awaitable, Callable
from functools import partial

from app.activity.scope import act_as, acting_user, current_thread, enter_thread
from app.stories.views import StoryOutcome


class InFlight:
    """The drafts running in this process, by request. Each runs as its own task, kept here from the garbage
    collector and joined by any caller asking for the same request; a caller that stops waiting
    (`asyncio.shield`) leaves the draft running to the PO's review."""

    def __init__(self) -> None:
        self._tasks: dict[int, asyncio.Task[StoryOutcome]] = {}

    async def draft_once(self, request_id: int, start: Callable[[], Awaitable[StoryOutcome]]) -> StoryOutcome:
        """The in-flight draft of `request_id` if there is one, else `start()` as the request's draft."""
        loop = asyncio.get_running_loop()
        task = self._tasks.get(request_id)
        if task is None or task.done() or task.get_loop() is not loop:
            fresh = contextvars.Context()
            fresh.run(act_as, acting_user())
            if (thread := current_thread()) is not None:
                fresh.run(enter_thread, thread)
            task = loop.create_task(_run(start), context=fresh)
            self._tasks[request_id] = task
            task.add_done_callback(partial(self._forget, request_id))
        return await asyncio.shield(task)

    def running(self, request_id: int) -> bool:
        task = self._tasks.get(request_id)
        return task is not None and not task.done()

    def _forget(self, request_id: int, task: "asyncio.Task[StoryOutcome]") -> None:
        """Drops a finished draft, unless a newer one for the request replaced it."""
        if self._tasks.get(request_id) is task:
            del self._tasks[request_id]


async def _run(start: Callable[[], Awaitable[StoryOutcome]]) -> StoryOutcome:
    return await start()


IN_FLIGHT = InFlight()  # the process's registry
