"""A guided session's queue and tally, pure (no I/O, no model): where it is in what it walks, and what the PO
decided, by outcome. Each workflow names its own outcomes; every one is present in a tally, zero or more, so a
tally checkpointed before an outcome was added keeps its keys."""

from collections.abc import Mapping, Sequence

from pydantic import BaseModel


class Progress(BaseModel):
    total: int  # items queued when the session started (or joined since)
    taken: int  # of them, taken so far (the current one included)
    left: int  # not taken yet


def progress(queue: Sequence[object], cursor: int) -> Progress:
    taken = min(cursor, len(queue))
    return Progress(total=len(queue), taken=taken, left=len(queue) - taken)


def tally_with(tally: Mapping[str, int], outcome: str, outcomes: Sequence[str], n: int = 1) -> dict[str, int]:
    """The tally with `n` more of `outcome`; every one of `outcomes` present, zero or more."""
    return {o: tally.get(o, 0) + (n if o == outcome else 0) for o in outcomes}
