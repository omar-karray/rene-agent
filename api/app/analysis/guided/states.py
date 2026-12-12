"""Where a need and a feedback stand in the analysis (rev 2, L4.2, ADR-113), derived by code from their facts,
never stored. Pure: no I/O. The guided queue, the Flux page and René's counts read these two functions, so the
state is said one way everywhere.

**A need** (`need_status`): `placed` (in a request: the PO validated it, or the pipeline placed it, which
counts as decided), `later` (« Plus tard », `later_at`: open, it comes back), `excluded` (« Sans suite »,
`excluded_at`: out for good unless the PO brings it back), else `open`. The database holds one of the three
facts at most (`one_aside`, `aside_open`).

**A feedback** (`feedback_status`), from its own facts and its needs':

| The facts                                                               | State      |
|-------------------------------------------------------------------------|------------|
| the PO took it out (« sors FB-n », `feedback.excluded_at`)               | `excluded` |
| never read (a failed reading stays unread)                               | `new`      |
| read, and a need still undecided (open: no card decided, a crash, …)     | `new`      |
| read, no need undecided, at least one « plus tard »                      | `partial`  |
| read, every need decided (placed or « sans suite », all of them « sans   | `analysed` |
| suite » included), or nothing to decide (a compliment, a question)      |            |

A need the documentation answers (`exists`, `shipped`: `domain.needs.is_open` false) asks for no decision: a
feedback holding only such needs is `analysed`. Neither does a **flagged need** (its feedback holds an
instruction aimed at the AI, `suspicious_instruction`, rule 11): no model writes from its words, so code
leaves it open when it joins no saved request, and it would keep its feedback `new` for good; the PO still
sees and may place it. « Hors analyse » is the feedback's own fact, distinct from
`reading_frozen_at` (a reading the PO shaped): it wins over every other row.

Not in the plan's table, decided here: a feedback with one need « plus tard » and another still undecided is
`new` (something in it was never decided, so the next « analyse » of the new ones takes it).
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.needs import is_open
from app.domain.vocabulary import FEEDBACK_STATUSES, AnalysisState, FeedbackStatus, NeedStatus, Resolution


@dataclass(frozen=True)
class NeedFacts:
    """What decides a need's status: its request, its two « aside » facts, what grounding said of it."""

    request_id: int | None
    later: bool  # `later_at` set: « Plus tard »
    excluded: bool  # `excluded_at` set: « Sans suite »
    resolution: Resolution | None = None  # None: not grounded yet (still asks for a decision)
    flagged: bool = False  # its feedback is flagged (`suspicious_instruction`): it asks for no decision


@dataclass(frozen=True)
class FeedbackFacts:
    """A feedback as the analysis sees it: read or not, taken out by the PO or not, its needs; `frozen`: its
    reading is the PO's (`changes.keep.frozen_feedback`), so a feedback never read cannot be read either."""

    id: int
    read: bool  # `processed_at` set
    excluded: bool = False  # `feedback.excluded_at` set: « hors analyse »
    frozen: bool = False
    needs: tuple[NeedFacts, ...] = ()
    praise: bool = False  # read as a compliment (`feedback.kind`): René says so (« c'est un compliment »)

    @property
    def readable(self) -> bool:
        """Whether a session can take it: read already (its open needs are proposed again), or readable now.
        A feedback whose reading the PO froze before it was ever read has nothing a session could do."""
        return self.read or not self.frozen


def need_status(need: NeedFacts) -> NeedStatus:
    if need.request_id is not None:
        return "placed"
    if need.excluded:
        return "excluded"
    if need.later:
        return "later"
    return "open"


def asks_for_decision(need: NeedFacts) -> bool:
    """Whether the need waits on the PO: not decided, not answered by the documentation, not flagged."""
    return need_status(need) in ("open", "later") and is_open(need.resolution) and not need.flagged


def feedback_status(feedback: FeedbackFacts) -> FeedbackStatus:
    """The feedback's state (the table in the module's note)."""
    if feedback.excluded:
        return "excluded"
    if not feedback.read:
        return "new"
    waiting = [need_status(n) for n in feedback.needs if asks_for_decision(n)]
    if "open" in waiting:
        return "new"
    return "partial" if waiting else "analysed"


def analysis_state(feedback: FeedbackFacts) -> AnalysisState:
    """The state as the Flux inbox filters it: `feedback_status` with `new` split in two, never read
    (`unread`, René's R0) or read with a need still to decide (`pending`, R1). `facts.analysis_condition` is
    its SQL twin: the filter and the counts select what this function says, row for row."""
    status = feedback_status(feedback)
    if status == "new":
        return "pending" if feedback.read else "unread"
    return status


def waiting_needs(feedback: FeedbackFacts) -> int:
    """The needs « plus tard » of a feedback (« FB-a (2 besoins en attente) »)."""
    return sum(1 for n in feedback.needs if asks_for_decision(n) and need_status(n) == "later")


def status_counts(feedbacks: Iterable[FeedbackFacts]) -> dict[FeedbackStatus, int]:
    """How many feedback stand in each state, every state present (« 12 nouveaux, 4 partiels, 1 hors
    analyse »)."""
    counted = Counter(feedback_status(f) for f in feedbacks)
    return {status: counted.get(status, 0) for status in FEEDBACK_STATUSES}
