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
  the change service before anything runs (`title`, with its problem), **a need's new words refused**
  (`statement`), **no session here** (`unavailable`);
- **a feedback named while a card waits** (`/analyser FB-412`, what Flux's « Recevoir un retour client »
  sends): the card stays on screen, nothing waits behind a new session; the feedback is `queued`, and the
  thread passes it with the PO's next answer (`named`), which takes it next (`GuidedDecision.next`);
- **the starts** (rev 2 layer 4a, §3.10 A). A bare `/analyser` with new and partial feedback both waiting
  asks which first (`ask_scope`, code's lists); with one kind only, it starts on it. Named feedback are the
  session's whole queue, in order: one that does not exist (`not_found`), is « hors analyse »
  (`hors_analyse`) or is analysed by another person (`claimed`) is said, with its ids, and nothing starts;
  those already analysed are asked about (`ask_reanalyse`) when all are, else left out and said
  (`Driven.analysed`), the others started;
- **a typed « non » on a card** asks « plus tard » or « sans suite » (`ask_aside`): the card waits, and the
  PO's next answer decides it; the same for a « oui » on a card whose operation needs that choice.

A pause for breath (`quiet`: a step passed a few feedback with nothing to propose) is resumed at once, as the
panel does, a few times at most per message: one message of the PO's never waits on a long queue.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.analysis.guided.decisions import NeedEditRefused
from app.analysis.guided.graph import GuidedDecision
from app.analysis.guided.queue import Scope
from app.analysis.guided.session import Busy, GuidedView
from app.assistant.guided.moves import Ask, Asked, Move, Step
from app.assistant.guided.port import GuidedSession
from app.changes.ops.base import ChoiceRefused, EditRefused
from app.changes.service import ProposalNotFound
from app.domain.changes import TitleRefused
from app.runtime.guided.steps import BusyWhat

__all__ = ["DECISIONS", "Ask", "Asked", "Driven", "Refusal", "drive"]

QUIET_RESUMES = 5  # quiet pauses resumed within one message before the PO's « Reprendre » is asked for
DECISIONS: frozenset[Move] = frozenset(
    {"apply", "edit", "reject", "skip", "reread", "stop", "later", "excluded", "edit_need"}
)

# Why a step moved nothing. Rev 2 layer 4a (§3.10 A), on the feedback the PO named (`Driven.feedback_ids`):
# `claimed`, another person's session analyses it (« réessayez quand il sera libéré »); `not_found`, no such
# feedback (« pouvez-vous vérifier le numéro ? »); `hors_analyse`, the PO took it out of the analysis;
# `statement`, « Modifier le besoin » refused before anything ran (a need not on the card, or words refused:
# `detail`).
Refusal = Literal[
    "not_on_screen",
    "nothing_waiting",
    "not_paused",
    "busy",
    "title",
    "unavailable",
    "claimed",
    "not_found",
    "hors_analyse",
    "statement",
]


class Driven(BaseModel):
    """A step as it went: its move, the session before and after it (None: no session here), and why it
    moved nothing, if it did not (`detail`: a title's problem, or what runs; `feedback_ids`: the named
    feedback a refusal is about, or those a named start took, in order). `queued`: the feedback the PO named
    while a card waited, taken after it (the thread keeps it for their next answer). `asked`: what René asked
    instead of moving, for their answer. `analysed`: named feedback left out, analysed already (« FB-x est
    déjà analysé : je m'occupe donc de FB-y. »)."""

    model_config = ConfigDict(frozen=True)

    move: Move
    before: GuidedView | None = None
    view: GuidedView | None = None
    refused: Refusal | None = None
    detail: str | None = None
    busy: BusyWhat | None = None  # a « busy » refusal: what runs (the line says it)
    feedback_ids: list[int] = []
    queued: int | None = None
    asked: Asked | None = None
    analysed: list[int] = []
    scope: Scope | None = None  # a start on a scope: the one the PO chose, or the only kind waiting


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
    if step.move == "dismiss":  # « Non » to René's question: nothing moves, the question is closed
        return Driven(move=step.move, before=before, view=before)
    try:
        if step.move == "open" and before.status not in ("waiting", "paused", "crashed"):
            return await _started(port, step, before)
        if (asked := _asks_aside(step, before, shown)) is not None:
            return Driven(move=step.move, before=before, view=before, asked=asked)
        view, refused = await _moved(port, step, before, shown, named)
        return Driven(move=step.move, before=before, view=await _through_quiet(port, view), refused=refused)
    except Busy as e:
        return Driven(move=step.move, before=before, view=before, refused="busy", detail=str(e), busy=e.what)
    except ProposalNotFound:
        return Driven(move=step.move, before=before, view=before, refused="not_on_screen")
    except TitleRefused as e:
        return Driven(move=step.move, before=before, view=before, refused="title", detail=e.problem)
    except EditRefused:
        return Driven(move=step.move, before=before, view=before, refused="title", detail="not_editable")
    except NeedEditRefused as e:
        return Driven(move=step.move, before=before, view=before, refused="statement", detail=str(e))
    except ChoiceRefused:  # a « oui » on a card that needs « plus tard » or « sans suite »: asked
        aside = Asked(kind="ask_aside", proposal_id=before.proposal_id)
        return Driven(move=step.move, before=before, view=before, asked=aside)


def _asks_aside(step: Step, before: GuidedView, shown: int | None) -> Asked | None:
    """A typed « non » on the card on screen (rev 2 layer 4a: « Ignorer » is gone): René asks « plus tard » or
    « sans suite » rather than deciding. A button's « Ignorer » (a card parked before rev 2) still decides."""
    typed_no = step.move == "reject" and step.proposal_id is None
    if (
        not typed_no
        or before.status != "waiting"
        or before.proposal_id is None
        or shown != before.proposal_id
    ):
        return None
    return Asked(kind="ask_aside", proposal_id=before.proposal_id)


async def _started(port: GuidedSession, step: Step, before: GuidedView) -> Driven:
    """`/analyser` on a session with nothing on screen: the named feedback, or the scope chosen, or René's
    question (see the module's note)."""
    if step.named:
        return await _named_start(port, step, before)
    if step.scope is None:
        new, partial = await port.waiting()
        if new and partial and step.first is None:  # a start on a feedback of theirs takes it first
            asked = Asked(kind="ask_scope", new=new, partial=partial)
            return Driven(move=step.move, before=before, view=before, asked=asked)
        scope: Scope = "partial" if partial and not new else "new"
    else:
        scope = step.scope
    view = await port.start(step.first, scope=scope)
    return Driven(move=step.move, before=before, view=await _through_quiet(port, view), scope=scope)


async def _named_start(port: GuidedSession, step: Step, before: GuidedView) -> Driven:
    """The feedback the PO named, alone, in order (see the module's note)."""
    states = await port.named(step.named)
    refusals: list[tuple[Refusal, list[int]]] = [
        ("not_found", [i for i in step.named if i not in states]),
        ("hors_analyse", [i for i in step.named if states.get(i) == "excluded"]),
        ("claimed", [i for i in step.named if states.get(i) == "claimed"]),
    ]
    for refused, ids in refusals:
        if ids:
            return Driven(move=step.move, before=before, view=before, refused=refused, feedback_ids=ids)
    analysed = [] if step.again else [i for i in step.named if states.get(i) == "analysed"]
    taken = [i for i in step.named if i not in analysed]
    if not taken:
        asked = Asked(kind="ask_reanalyse", feedback_ids=analysed)
        return Driven(move=step.move, before=before, view=before, asked=asked, feedback_ids=analysed)
    view = await port.start(named=taken, again=step.again)
    return Driven(
        move=step.move,
        before=before,
        view=await _through_quiet(port, view),
        feedback_ids=taken,
        analysed=analysed,
    )


async def _moved(
    port: GuidedSession, step: Step, before: GuidedView, shown: int | None, named: int | None
) -> tuple[GuidedView, Refusal | None]:
    """The session after the move, or as it was with why nothing moved."""
    stopped = before.status in (
        "paused",
        "crashed",
    )  # « Reprendre » runs either on (a crash from its checkpoint)
    if step.move == "open":  # the command on a session under way: the PO gets it going
        if stopped:
            return await port.resume(step.first or named), None
        return before, None
    if step.move == "dismiss":  # handled before: nothing moves
        return before, None
    if step.move == "resume":
        return (await port.resume(named), None) if stopped else (before, "not_paused")
    if before.status != "waiting" or before.proposal_id is None:
        return before, "nothing_waiting"
    answered = shown if step.proposal_id is None else step.proposal_id
    if answered != before.proposal_id:
        return before, "not_on_screen"
    decision = GuidedDecision(
        proposal_id=answered,
        action=step.move,
        title=step.title,
        statement=step.statement,
        kind=step.kind,
        need=step.need,
        next=named,
    )
    return await port.decide(decision), None


async def _through_quiet(port: GuidedSession, view: GuidedView) -> GuidedView:
    """Resumes a pause for breath at once, `QUIET_RESUMES` times at most."""
    for _ in range(QUIET_RESUMES):
        if view.status != "paused" or view.pause is None or view.pause.reason != "quiet":
            break
        view = await port.resume()
    return view
