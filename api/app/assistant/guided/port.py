"""The guided session as René's chat reaches it (TC.37): the session layer the Flux panel's routes call
(`analysis/guided/session.py`), on the same context, under the same rule.

One session whichever way it starts: the chat and the panel both call `session.start`, `decide` and `resume`
on the one checkpointed thread, so a decision from either moves it, and a step while one runs is refused
(`session.Busy`, the panel's 409). The chat also refuses a step while another run rewrites the analysis, as
the routes do (`routes.busy_now`).
"""

from collections.abc import Awaitable, Callable
from typing import Protocol

from app.analysis.guided import session
from app.analysis.guided.graph import GuidedContext, GuidedDecision
from app.analysis.guided.session import Busy, GuidedView
from app.changes.service import ProposalView


class GuidedSession(Protocol):
    """The session's moves and reads. The moves raise `Busy`; `decide` also what the change service refuses
    before anything runs (`EditRefused`, `TitleRefused`, `ProposalNotFound`)."""

    async def view(self) -> GuidedView:
        """The session as the panel shows it; no step, no model call."""
        ...

    async def start(self, first: int | None = None) -> GuidedView:
        """A new session, `first` (a feedback id) read before the others when it is unread."""
        ...

    async def decide(self, decision: GuidedDecision) -> GuidedView: ...

    async def resume(self) -> GuidedView: ...

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        """A proposal as its card shows it; None when there is no such proposal."""
        ...


class SessionPort:
    """`GuidedSession` on the session layer. `open` builds the context the panel's routes use (once, on the
    first call: a chat turn makes a few); `busy` says why another run forbids a step now, or None."""

    def __init__(
        self,
        open: Callable[[], Awaitable[GuidedContext]],
        busy: Callable[[], str | None] = lambda: None,
    ) -> None:
        self._open = open
        self._busy = busy
        self._ctx: GuidedContext | None = None

    async def _context(self) -> GuidedContext:
        if self._ctx is None:
            self._ctx = await self._open()
        return self._ctx

    async def _free(self) -> GuidedContext:
        if (why := self._busy()) is not None:
            raise Busy(why)
        return await self._context()

    async def view(self) -> GuidedView:
        return await session.session_view(await self._context())

    async def start(self, first: int | None = None) -> GuidedView:
        return await session.start(await self._free(), first)

    async def decide(self, decision: GuidedDecision) -> GuidedView:
        return await session.decide(await self._free(), decision)

    async def resume(self) -> GuidedView:
        return await session.resume(await self._free())

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        return await (await self._context()).changes.proposal(proposal_id)
