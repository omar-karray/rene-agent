"""The guided session as René's chat reaches it (TC.37): the session layer the Flux panel's routes call
(`analysis/guided/session.py`), on the same context, under the same rule.

One session whichever way it starts: the chat and the panel both call `session.start`, `decide` and `resume`
on the one checkpointed thread, so a decision from either moves it, and a step while one runs is refused
(`session.Busy`, the panel's 409). The chat also refuses a step while another run rewrites the analysis, as
the routes do (`routes.busy_now`).
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import replace
from typing import Literal, Protocol

from app.analysis.guided import session
from app.analysis.guided.graph import GuidedContext, GuidedDecision, StageAnswer
from app.analysis.guided.queue import Scope, queue_of
from app.analysis.guided.session import Busy, GuidedView
from app.analysis.guided.states import feedback_status
from app.changes.service import ChangeView, ProposalView
from app.domain.vocabulary import FeedbackStatus
from app.runtime.guided.steps import BUSY_DETAIL, BusyWhat

# Where a feedback the PO named stands (`GuidedSession.named`): its state, or held by another person's
# session.
Named = FeedbackStatus | Literal["claimed"]


class GuidedSession(Protocol):
    """The session's moves and reads. The moves raise `Busy`; `decide` also what the change service refuses
    before anything runs (`EditRefused`, `TitleRefused`, `ProposalNotFound`)."""

    async def view(self) -> GuidedView:
        """The session as the panel shows it; no step, no model call."""
        ...

    async def start(
        self,
        first: int | None = None,
        *,
        scope: Scope = "new",
        named: Sequence[int] = (),
        again: bool = False,
    ) -> GuidedView:
        """A new session over `scope` (the new feedback, or the partial ones), or over the feedback `named`
        only, in order (`again`: read again, the PO said « oui » to « je le réanalyse ? »); `first` read
        before the scope's others."""
        ...

    async def waiting(self) -> tuple[list[int], list[int]]:
        """The new feedback and the partial ones a session would take, oldest first (a bare `/analyser`)."""
        ...

    async def named(self, feedback_ids: Sequence[int]) -> dict[int, Named]:
        """Where each feedback the PO named stands: its state, or `claimed` (another person's session holds
        it); an id with no feedback is left out."""
        ...

    async def decide(self, decision: GuidedDecision | StageAnswer) -> GuidedView:
        """The PO's answer to the card on screen: a proposal's, or a step's of the two-step analysis."""
        ...

    async def resume(self, next: int | None = None) -> GuidedView:
        """A stopped session goes on, `next` (a feedback the PO named) taken after the current one."""
        ...

    def listen(self, on_reading: Callable[[int], Awaitable[None]], thread_id: str | None = None) -> None:
        """Who is told the feedback each step is about to read (the chat's live status), and the conversation
        that drives the steps (its proposals are that thread's, rev 2 layer 2)."""
        ...

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        """A proposal as its card shows it; None when there is no such proposal."""
        ...

    async def change(self, entry_id: int) -> ChangeView | None:
        """A change the PO made, as the log keeps it (a need's change told back); None when there is none."""
        ...


class SessionPort:
    """`GuidedSession` on the session layer. `open` builds the context the panel's routes use (once, on the
    first call: a chat turn makes a few); `busy` says why another run forbids a step now, or None."""

    def __init__(
        self,
        open: Callable[[], Awaitable[GuidedContext]],
        busy: Callable[[], BusyWhat | None] = lambda: None,
    ) -> None:
        self._open = open
        self._busy = busy
        self._ctx: GuidedContext | None = None
        self._on_reading: Callable[[int], Awaitable[None]] | None = None
        self._thread_id: str | None = None

    def listen(self, on_reading: Callable[[int], Awaitable[None]], thread_id: str | None = None) -> None:
        self._on_reading, self._thread_id = on_reading, thread_id

    async def _context(self) -> GuidedContext:
        if self._ctx is None:
            self._ctx = await self._open()
        if self._on_reading is None:
            return self._ctx
        return replace(self._ctx, on_reading=self._on_reading, thread_id=self._thread_id)

    async def _free(self) -> GuidedContext:
        if (what := self._busy()) is not None:
            raise Busy(BUSY_DETAIL[what], what)
        return await self._context()

    async def view(self) -> GuidedView:
        return await session.session_view(await self._context())

    async def start(
        self,
        first: int | None = None,
        *,
        scope: Scope = "new",
        named: Sequence[int] = (),
        again: bool = False,
    ) -> GuidedView:
        ctx = await self._free()
        return await session.start(ctx, first, scope=scope, named=list(named), again=again)

    async def waiting(self) -> tuple[list[int], list[int]]:
        facts = await (await self._context()).facts.facts()
        return queue_of(facts, scope="new"), queue_of(facts, scope="partial")

    async def named(self, feedback_ids: Sequence[int]) -> dict[int, Named]:
        ctx = await self._context()
        facts = await ctx.facts.facts(feedback_ids)
        holders = await ctx.claims.holders(feedback_ids, ctx.analysis.clock())
        mine = ctx.username
        return {f.id: "claimed" if holders.get(f.id, mine) != mine else feedback_status(f) for f in facts}

    async def decide(self, decision: GuidedDecision | StageAnswer) -> GuidedView:
        return await session.decide(await self._free(), decision)

    async def resume(self, next: int | None = None) -> GuidedView:
        return await session.resume(await self._free(), next)

    async def proposal(self, proposal_id: int) -> ProposalView | None:
        return await (await self._context()).changes.proposal(proposal_id)

    async def change(self, entry_id: int) -> ChangeView | None:
        return await (await self._context()).changes.entry(entry_id)
