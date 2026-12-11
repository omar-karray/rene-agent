"""One step of the guided analysis from René's chat (TC.37): the move a message asked, run on the session.

The session's own rules hold (`analysis/guided/session.py`): one step at a time (`Busy`), an answer to a
proposal that is not the one on screen resumes nothing, a resume of a session that is not stopped does
nothing. The chat adds what its words need, said back to the PO rather than ignored:

- **the card on screen.** A typed « oui » answers the proposal this thread showed last; a button, the
  proposal its card shows. Either must be the session's proposal now: when the Flux panel (or another
  thread) moved the session meanwhile, nothing is decided and the chat shows the proposal in course
  (`not_on_screen`), so the next « oui » answers what the PO sees;
- **a decision with nothing waiting** (`nothing_waiting`), **a resume with nothing stopped** (`not_paused`);
- **a step refused** while one runs or another run rewrites the analysis (`busy`), **a title refused** by
  the change service before anything runs (`title`, with its problem), **no session here** (`unavailable`);
- **a feedback named while a card waits** (`/analyser FB-412`, what Flux's « Recevoir un retour client »
  sends): the card stays on screen, nothing waits behind a new session; the feedback is `queued`, and the
  thread passes it with the PO's next answer (`named`), which takes it next (`GuidedDecision.next`).

A pause for breath (`quiet`: a step passed a few feedback with nothing to propose) is resumed at once, as the
panel does, a few times at most per message: one message of the PO's never waits on a long queue.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.analysis.guided.graph import GuidedDecision
from app.analysis.guided.session import Busy, GuidedView
from app.assistant.guided.moves import Move, Step
from app.assistant.guided.port import GuidedSession
from app.changes.ops.base import EditRefused
from app.changes.service import ProposalNotFound
from app.domain.changes import TitleRefused

QUIET_RESUMES = 5  # quiet pauses resumed within one message before the PO's « Reprendre » is asked for
DECISIONS: frozenset[Move] = frozenset({"apply", "edit", "reject", "skip", "reread", "stop"})

Refusal = Literal["not_on_screen", "nothing_waiting", "not_paused", "busy", "title", "unavailable"]


class Driven(BaseModel):
    """A step as it went: its move, the session before and after it (None: no session here), and why it
    moved nothing, if it did not (`detail`: a title's problem, or what runs). `queued`: the feedback the PO
    named while a card waited, taken after it (the thread keeps it for her next answer)."""

    model_config = ConfigDict(frozen=True)

    move: Move
    before: GuidedView | None = None
    view: GuidedView | None = None
    refused: Refusal | None = None
    detail: str | None = None
    queued: int | None = None


async def drive(
    port: GuidedSession | None, step: Step, shown: int | None, named: int | None = None
) -> Driven:
    """Runs `step` on the session; `shown`: the proposal this thread showed last (a typed answer's card);
    `named`: a feedback the PO named while that card waited, taken next."""
    if port is None:
        return Driven(move=step.move, refused="unavailable")
    before = await port.view()
    if step.move == "open" and before.status == "waiting" and step.first not in (None, before.feedback_id):
        return Driven(move=step.move, before=before, view=before, queued=step.first)
    try:
        view, refused = await _moved(port, step, before, shown, named)
        return Driven(move=step.move, before=before, view=await _through_quiet(port, view), refused=refused)
    except Busy as e:
        return Driven(move=step.move, before=before, view=before, refused="busy", detail=str(e))
    except ProposalNotFound:
        return Driven(move=step.move, before=before, view=before, refused="not_on_screen")
    except TitleRefused as e:
        return Driven(move=step.move, before=before, view=before, refused="title", detail=e.problem)
    except EditRefused:
        return Driven(move=step.move, before=before, view=before, refused="title", detail="not_editable")


async def _moved(
    port: GuidedSession, step: Step, before: GuidedView, shown: int | None, named: int | None
) -> tuple[GuidedView, Refusal | None]:
    """The session after the move, or as it was with why nothing moved."""
    stopped = before.status in (
        "paused",
        "crashed",
    )  # « Reprendre » runs either on (a crash from its checkpoint)
    if step.move == "open":  # the command: whatever the session's state, the PO gets it going
        if stopped:
            return await port.resume(step.first or named), None
        if before.status == "waiting":
            return before, None
        return await port.start(step.first), None
    if step.move == "resume":
        return (await port.resume(named), None) if stopped else (before, "not_paused")
    if before.status != "waiting" or before.proposal_id is None:
        return before, "nothing_waiting"
    answered = shown if step.proposal_id is None else step.proposal_id
    if answered != before.proposal_id:
        return before, "not_on_screen"
    decision = GuidedDecision(proposal_id=answered, action=step.move, title=step.title, next=named)
    return await port.decide(decision), None


async def _through_quiet(port: GuidedSession, view: GuidedView) -> GuidedView:
    """Resumes a pause for breath at once, `QUIET_RESUMES` times at most."""
    for _ in range(QUIET_RESUMES):
        if view.status != "paused" or view.pause is None or view.pause.reason != "quiet":
            break
        view = await port.resume()
    return view
