"""One step of a guided session at a time (ADR-113, ADR-116): the locks, and a step that outlives its caller.

**One step at a time per session.** A step runs the session's graph until it waits for the PO again (or
ends). A second step of the same session while one runs is refused (`Busy`, the page's 409). Steps of
different sessions run side by side, except on the model: a step that calls one waits for the model job of
another person's step (`model=True`: one model job at a time on the model server), never refuses; `holder`
says whose step holds it, so a view can say « le modèle termine l'analyse d'un autre utilisateur ».

**A step outlives the request that started it.** It runs in a task of its own, awaited through
`asyncio.shield`: a chat turn stopped, a connection dropped, the step goes on to the next card; its error,
once its caller left, is logged rather than lost. What a step does before and after (the analysis's run row,
the view it answers) is the workflow's: `exclusive` only runs `work` alone.

The locks are per event loop (the API's; each test's `asyncio.run` has its own).
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Literal
from weakref import WeakKeyDictionary

log = logging.getLogger(__name__)


BusyWhat = Literal["step", "analysis", "prioritize", "reset", "batch"]
# What a route answers (409) while another run rewrites the analysis; the chat says it in French by `what`.
BUSY_DETAIL: dict[BusyWhat, str] = {
    "step": "a step of this guided session is running",
    "analysis": "an analysis is running: continue once it is done",
    "prioritize": "a prioritize run is running: continue once it is done",
    "reset": "a reset is running: continue once it is done",
    "batch": "a story batch is drafting: continue once it is done",
}


class Busy(RuntimeError):
    """A step of this guided session is running (`what` « step »), or another run that rewrites the analysis
    (`what` names it, so the chat says which)."""

    def __init__(self, detail: str, what: BusyWhat = "step") -> None:
        super().__init__(detail)
        self.what: BusyWhat = what


@dataclass
class Gates:
    """The locks of one event loop: one step at a time per session, one model job at a time for all."""

    model: asyncio.Lock = field(default_factory=asyncio.Lock)
    steps: defaultdict[str, asyncio.Lock] = field(default_factory=lambda: defaultdict(asyncio.Lock))
    holder: str | None = None  # the session whose step holds the model now


_gates: WeakKeyDictionary[asyncio.AbstractEventLoop, Gates] = WeakKeyDictionary()


def gates_here() -> Gates:
    return _gates.setdefault(asyncio.get_running_loop(), Gates())


def is_running(session: str) -> bool:
    """Whether a step of this session runs now, in this process."""
    return gates_here().steps[session].locked()


def waits_for_model(session: str) -> bool:
    """Whether a step of this session waits for the model, which another session's step holds."""
    gates = gates_here()
    return is_running(session) and gates.model.locked() and gates.holder != session


async def exclusive[T](session: str, work: Callable[[], Awaitable[T]], *, model: bool = True) -> T:
    """`work`, alone in its session (`Busy` when a step of it runs), after any other session's model job when
    `model`, in a task the caller's cancellation does not reach (`asyncio.shield`)."""
    if is_running(session):
        raise Busy(f"a step of the guided session {session} is running")
    gates = gates_here()
    lock = gates.steps[session]
    await lock.acquire()  # free (checked above, no await since): taken at once

    async def held() -> T:
        try:
            if not model:
                return await work()
            async with gates.model:
                gates.holder = session
                try:
                    return await work()
                finally:
                    gates.holder = None
        finally:
            lock.release()

    task = asyncio.get_running_loop().create_task(held(), name=f"guided step {session}")
    task.add_done_callback(_retrieved)
    return await asyncio.shield(task)


def _retrieved(task: "asyncio.Task[object]") -> None:
    """A step whose caller left: its error is logged here rather than lost."""
    if not task.cancelled() and (error := task.exception()) is not None:
        log.error("a guided step ended in error after its caller left: %r", error)
