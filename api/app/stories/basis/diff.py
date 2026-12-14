"""« N nouveaux retours depuis la rédaction » (S5; review §6, D12). Pure.

A waiting story compares what its draft read (`story.basis`) with the request's needs now: the needs the
request has gained since are counted by code and offered as a reason to regenerate. An approved or pushed
story does nothing (Plane is the record).

A « retour » is a feedback: a new need of a feedback the draft already read (a re-reading that found a second
need in it) is a new need, not a new retour. The PO reads the retours; the needs are kept for the regenerate
reason.
"""

from collections.abc import Collection
from typing import NamedTuple

from app.stories.model import NeedRef, StoryBasis


class Since(NamedTuple):
    new_needs: int  # needs of the request now, not read by the draft
    new_feedback: tuple[int, ...]  # the feedback they come from, not read by the draft, ascending

    @property
    def retours(self) -> int:
        """The count the PO reads: « 2 nouveaux retours »."""
        return len(self.new_feedback)


def since_draft(basis: StoryBasis, current: Collection[NeedRef]) -> Since:
    """What the request gained since the draft read it."""
    read = set(basis.needs)
    read_feedback = {ref.feedback_id for ref in basis.needs}
    new = {ref for ref in current if ref not in read}
    feedback = sorted({ref.feedback_id for ref in new} - read_feedback)
    return Since(new_needs=len(new), new_feedback=tuple(feedback))
