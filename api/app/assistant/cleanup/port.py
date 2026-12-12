"""The guided cleanup as René's chat reaches it (LT 5c): the session layer (`app/cleanup/session.py`) on the
person's own session, under its rules: one step at a time (`Busy`), an answer to a card that is not the one on
screen resumes nothing. The chat also refuses a step while another run rewrites the analysis, as the guided
analysis does (`routes.busy_now`)."""

from collections.abc import Awaitable, Callable
from dataclasses import replace
from typing import Protocol

from app.changes.service import ProposalView
from app.cleanup import session
from app.cleanup.graph import CleanupContext, CleanupDecision
from app.cleanup.session import CleanupView
from app.runtime.guided.steps import BUSY_DETAIL, Busy, BusyWhat


class CleanupSession(Protocol):
    """The session's moves and reads. The moves raise `Busy`; `decide` also what the change service refuses
    before anything runs (`EditRefused`, `TitleRefused`, `ChoiceRefused`)."""

    async def view(self) -> CleanupView: ...

    async def start(self) -> CleanupView: ...

    async def decide(self, decision: CleanupDecision) -> CleanupView: ...

    async def resume(self) -> CleanupView: ...

    async def proposal(self, proposal_id: int) -> ProposalView | None: ...

    def listen(self, thread_id: str | None) -> None:
        """The conversation that drives the steps: the cards are that thread's."""
        ...


class CleanupPort:
    """`CleanupSession` on the session layer. `open` builds the context (once, on the first call); `busy` says
    why another run forbids a step now, or None."""

    def __init__(
        self,
        open: Callable[[], Awaitable[CleanupContext]],
        busy: Callable[[], BusyWhat | None] = lambda: None,
    ) -> None:
        self._open = open
        self._busy = busy
        self._ctx: CleanupContext | None = None
        self._thread_id: str | None = None

    def listen(self, thread_id: str | None) -> None:
        self._thread_id = thread_id

    async def _context(self) -> CleanupContext:
        if self._ctx is None:
            self._ctx = await self._open()
        return self._ctx if self._thread_id is None else replace(self._ctx, thread_id=self._thread_id)

    async def _free(self) -> CleanupContext:
        if (what := self._busy()) is not None:
            raise Busy(BUSY_DETAIL[what], what)
        return await self._context()

    async def view(self) -> CleanupView:
        return await session.session_view(await self._context())

    async def start(self) -> CleanupView:
        return await session.start(await self._free())

    async def decide(self, decision: CleanupDecision) -> CleanupView:
        return await session.decide(await self._free(), decision)

    async def resume(self) -> CleanupView:
        return await session.resume(await self._free())

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        return await (await self._context()).changes.proposal(proposal_id)
