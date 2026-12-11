"""The guided analysis's queue and what it keeps of each feedback, pure (no I/O, no model).

- **The queue** (rev 2, L4.3, ADR-113): what a session walks, from each feedback's state (`states.py`), oldest
  first (by id: the order ingest saved them). A session walks one scope: the `new` feedback (the default:
  never read, or read with a need still undecided), or the `partial` ones (a need « plus tard », the others
  decided); or only the feedback the PO named, in her order, read or not (L3.3: a named feedback is taken even
  when read; its open needs are proposed again). « Hors analyse » is never queued, named or not, and neither
  is a feedback whose reading the PO froze before it was ever read (nothing can be read). `first` (Flux's
  « Recevoir un retour client ») comes ahead of the scope's feedback, read or not. In a session of the new
  ones, a feedback that turns new meanwhile joins the end of the queue when the session reaches it
  (`arrivals`): nothing waits for a session to end. One already queued is never taken twice, so a reading that
  failed (it stays new) does not come back in the same session. Who else analyses a feedback is the claims'
  business (`claims.py`), checked when the session takes it.
- **The tally**: what the PO decided over the session, by outcome. Every decision counts once.
- **The notes**: what a feedback leaves besides proposals, said to the PO rather than hidden: its reading
  failed (it stays unread), nothing in it asks for a request (praise, a question the documentation answers),
  it is flagged (a suspicious instruction: no model ever writes from its words, rule 11, so its needs that
  join no saved request stay open, as the automated run leaves them), a request code completed after the
  model's retry failed.
"""

from collections.abc import Mapping, Sequence
from typing import Literal, get_args

from pydantic import BaseModel

from app.analysis.guided.states import FeedbackFacts, feedback_status
from app.analysis.requests.place import Placement

# What a session walks (L4.3): the new feedback, or the partial ones; named feedback are their own scope.
Scope = Literal["new", "partial"]

# What became of one proposal: applied as proposed, applied with the PO's own title, ignored, stale (the
# analysis changed under it, nothing applied), passed over with the rest of its feedback, or set aside for
# René to read its feedback again (« Réanalyser »); or done (rev 2 layer 2): the PO made that change on a page
# meanwhile, « déjà fait par vous ». Rev 2 layer 4a (ADR-113, the owner's decisions 1 and 4): its need kept
# « plus tard » (`later`: it comes back with the waiting needs) or classed « sans suite » (`excluded`: never
# proposed again), the PO's choice on the card; or `replaced`: René's own card for that need closed it
# (« remplacée »), and the PO decides his. Added last: a tally checkpointed before keeps its keys.
Outcome = Literal[
    "applied", "edited", "rejected", "stale", "skipped", "reread", "done", "later", "excluded", "replaced"
]
OUTCOMES: tuple[Outcome, ...] = get_args(Outcome)

# What a feedback taken held, as René says it when he takes it (§3.10 B): needs to place (`need`), one of
# them a bug (`bug`: « c'est un bug »), no need and its reading is praise (`compliment`), no need otherwise
# (`question`: « rien à vous proposer »), or instructions aimed at René (`flagged`: nothing is written from
# its words, whatever else it held; its needs are counted beside).
Held = Literal["need", "bug", "compliment", "question", "flagged"]

# `kept`: « Réanalyser » on a feedback that holds a need the PO kept: it is not read again (its reading is
# hers, `reading/store.py`), its open needs are proposed again.
Note = Literal["read_failed", "kept", "nothing_to_place", "flagged", "flagged_only", "recovered"]
NOTES: tuple[Note, ...] = get_args(Note)


def queue_of(
    facts: Sequence[FeedbackFacts],
    *,
    scope: Scope = "new",
    first: int | None = None,
    named: Sequence[int] = (),
) -> list[int]:
    """The session's queue (see the module's note): `named` alone, in order, when given; else the feedback in
    `scope`, by id, `first` ahead of them. Each id once."""
    known = {f.id: f for f in facts}

    def takeable(feedback_id: int | None) -> bool:
        found = known.get(feedback_id) if feedback_id is not None else None
        return found is not None and not found.excluded and found.readable

    if named:
        return [i for i in dict.fromkeys(named) if takeable(i)]
    ids = sorted(f.id for f in facts if takeable(f.id) and feedback_status(f) == scope)
    if first is not None and takeable(first):
        ids = [first, *(i for i in ids if i != first)]
    return ids


class Progress(BaseModel):
    total: int  # feedback queued when the session started
    taken: int  # of them, taken so far (the current one included)
    left: int  # not taken yet


def arrivals(facts: Sequence[FeedbackFacts], queue: Sequence[int]) -> list[int]:
    """The new feedback the queue does not hold yet (arrived, or turned new, since it was loaded), oldest
    first, each once."""
    held = set(queue)
    return [i for i in queue_of(facts) if i not in held]


def put_next(queue: Sequence[int], cursor: int, feedback_id: int) -> list[int]:
    """The queue with `feedback_id` taken next (at `cursor`): moved there when it waits further on, added when
    the queue does not hold it; a feedback already taken stays where it was (it is not taken twice)."""
    if feedback_id in queue[:cursor]:
        return list(queue)
    rest = [i for i in queue[cursor:] if i != feedback_id]
    return [*queue[:cursor], feedback_id, *rest]


def progress(queue: Sequence[int], cursor: int) -> Progress:
    taken = min(cursor, len(queue))
    return Progress(total=len(queue), taken=taken, left=len(queue) - taken)


def counted(tally: Mapping[str, int], outcome: Outcome, n: int = 1) -> dict[str, int]:
    """The tally with `n` more of `outcome`; every outcome present, zero or more."""
    return {o: tally.get(o, 0) + (n if o == outcome else 0) for o in OUTCOMES}


def notes_of(placement: Placement, *, read_failed: bool, proposals: int, kept: bool = False) -> list[Note]:
    """What the PO is told about a feedback besides its proposals, in a fixed order."""
    notes: list[Note] = []
    if read_failed:
        notes.append("read_failed")
    if kept:
        notes.append("kept")
    if any(n.suspicious for n in placement.needs):
        notes.append("flagged")
    if placement.writing.flagged_only:
        notes.append("flagged_only")
    if any(r.recovered for r in placement.writing.written):
        notes.append("recovered")
    if proposals == 0 and not read_failed and not placement.writing.flagged_only:
        notes.append("nothing_to_place")
    return notes
