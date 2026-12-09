"""The guided analysis's queue and what it keeps of each feedback, pure (no I/O, no model).

- **The queue**: the feedback never read when the session starts, oldest first (by id: the order ingest saved
  them), except the one the session was started on (`first`: Flux's « Recevoir un retour client » starts it on
  the feedback that just arrived), which comes first when it is unread. A feedback that arrives meanwhile
  (Flux's « Recevoir un retour client » while a session runs) joins the end of the queue when the session
  reaches it (`arrivals`): nothing waits for a session to end. One already queued is never taken twice, so
  a reading that failed (it stays unread) does not come back. A feedback whose reading the PO froze is not
  unread (`reading/store.py`), so never queued.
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

from app.analysis.reading.select import UnreadFeedback
from app.analysis.requests.place import Placement

# What became of one proposal: applied as proposed, applied with the PO's own title, ignored, stale (the
# analysis changed under it, nothing applied), passed over with the rest of its feedback, or set aside for
# René to read its feedback again (« Réanalyser »).
Outcome = Literal["applied", "edited", "rejected", "stale", "skipped", "reread"]
OUTCOMES: tuple[Outcome, ...] = get_args(Outcome)

# `kept`: « Réanalyser » on a feedback that holds a need the PO kept: it is not read again (its reading is
# hers, `reading/store.py`), its open needs are proposed again.
Note = Literal["read_failed", "kept", "nothing_to_place", "flagged", "flagged_only", "recovered"]
NOTES: tuple[Note, ...] = get_args(Note)


def queue_of(unread: Sequence[UnreadFeedback], first: int | None = None) -> list[int]:
    """The session's queue: the unread feedback's ids, oldest first, each once; `first` ahead of them when it
    is one of them (a feedback already read is not queued again)."""
    ids = sorted({item.id for item in unread})
    if first in ids:
        ids.remove(first)
        ids.insert(0, first)
    return ids


class Progress(BaseModel):
    total: int  # feedback queued when the session started
    taken: int  # of them, taken so far (the current one included)
    left: int  # not taken yet


def arrivals(unread: Sequence[UnreadFeedback], queue: Sequence[int]) -> list[int]:
    """The unread feedback the queue does not hold yet (arrived since it was loaded), oldest first, each
    once."""
    held = set(queue)
    return [i for i in queue_of(unread) if i not in held]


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
