"""One step of the guided cleanup from René's chat (LT 5c): the move a message asked, run on the session.

The session's own rules hold (`app/cleanup/session.py`). The chat adds what its words need, said back to the
PO rather than ignored: the card on screen (a typed « oui » answers the cleanup card this thread showed last,
a button the card it is on; when the session moved meanwhile, nothing is decided: `not_on_screen`), a decision
with nothing waiting (`nothing_waiting`), a resume with nothing stopped (`not_paused`), a step refused while
one runs or another run rewrites the analysis (`busy`), a title refused (`title`), « Plus tard » / « Sans
suite » on a card that has no need to set aside (`choice`), a typed « oui » on a card whose need's fate is the
PO's choice (`choose`: « Sans suite » or « Plus tard » ?), no session here (`unavailable`).
"""

from typing import Literal, cast

from pydantic import BaseModel, ConfigDict

from app.assistant.cleanup.port import CleanupSession
from app.assistant.guided.moves import Move, Step
from app.changes.ops.base import ChoiceRefused, EditRefused
from app.changes.service import ProposalNotFound
from app.cleanup.graph import Action, CleanupDecision
from app.cleanup.session import CleanupView
from app.domain.changes import TitleRefused
from app.runtime.guided.steps import Busy, BusyWhat

DECISIONS: frozenset[Move] = frozenset({"apply", "edit", "reject", "skip", "later", "excluded", "stop"})
Refusal = Literal[
    "not_on_screen", "nothing_waiting", "not_paused", "busy", "title", "choice", "choose", "unavailable"
]


class Driven(BaseModel):
    """What a step did: its move, a refusal (`detail`: the service's words), the session before and after."""

    model_config = ConfigDict(frozen=True)

    move: Move
    refused: Refusal | None = None
    detail: str | None = None
    busy: BusyWhat | None = None  # a « busy » refusal: what runs (the line says it)
    before: CleanupView | None = None
    view: CleanupView | None = None


async def drive(port: CleanupSession | None, step: Step, shown: int | None) -> Driven:
    """Runs `step` on the session; `shown`: the cleanup card the thread showed last (a typed answer's)."""
    if port is None:
        return Driven(move=step.move, refused="unavailable")
    before = await port.view()
    try:
        return await _moved(port, step, shown, before)
    except Busy as busy:
        return Driven(
            move=step.move, refused="busy", detail=str(busy), busy=busy.what, before=before, view=before
        )


async def _moved(port: CleanupSession, step: Step, shown: int | None, before: CleanupView) -> Driven:
    if step.move == "open":  # a stopped session goes on where it was, as « Reprendre » does
        view = await (port.resume() if before.status == "paused" else port.start())
        return Driven(move="open", before=before, view=view)
    if step.move == "resume":
        if before.status not in ("paused", "crashed"):
            return Driven(move="resume", refused="not_paused", before=before, view=before)
        return Driven(move="resume", before=before, view=await port.resume())
    if step.move not in DECISIONS:  # the analysis's own moves (Réanalyser, Modifier le besoin): not here
        return Driven(move=step.move, refused="nothing_waiting", before=before, view=before)
    if before.status != "waiting" or before.proposal_id is None:
        return Driven(move=step.move, refused="nothing_waiting", before=before, view=before)
    answered = step.proposal_id if step.proposal_id is not None else shown
    if answered != before.proposal_id:
        return Driven(move=step.move, refused="not_on_screen", before=before, view=before)
    if step.move == "apply" and step.proposal_id is None and await _choosing(port, answered):
        return Driven(move=step.move, refused="choose", before=before, view=before)
    decision = CleanupDecision(proposal_id=answered, action=cast(Action, step.move), title=step.title)
    try:
        return Driven(move=step.move, before=before, view=await port.decide(decision))
    except (EditRefused, TitleRefused) as refused:
        return Driven(move=step.move, refused="title", detail=str(refused), before=before, view=before)
    except ChoiceRefused as refused:
        return Driven(move=step.move, refused="choice", detail=str(refused), before=before, view=before)
    except ProposalNotFound:
        return Driven(move=step.move, refused="not_on_screen", before=before, view=await port.view())


async def _choosing(port: CleanupSession, proposal_id: int) -> bool:
    """A « Pas une demande » card: its need's fate is the PO's choice (LT 5b), never a typed « oui »'s."""
    card = await port.proposal(proposal_id)
    return card is not None and card.operation == "delete"
