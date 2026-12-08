"""« N nouveaux retours depuis la rédaction » (S5; review §6, D12). Pure.

A waiting story compares what its draft read (`story.basis`) with the request's open needs now: the needs the
request has gained since are counted by code and offered as a reason to regenerate. An approved or pushed
story does nothing (Plane is the record).
"""

from collections.abc import Collection
from typing import NamedTuple

from app.stories.model import NeedRef, StoryBasis


class Since(NamedTuple):
    new_needs: int  # needs of the request now, not read by the draft
    new_feedback: int  # their distinct feedback (the count the PO reads)


def since_draft(basis: StoryBasis, current: Collection[NeedRef]) -> Since:
    """What the request gained since the draft read it."""
    raise NotImplementedError("S5 · the basis diff (« nouveaux retours »)")
