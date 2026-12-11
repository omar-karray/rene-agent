"""A bug's life once sent (LB.4, ADR-119), read from the Plane backlog mirror, never stored. Pure.

`sent`: its work item exists; `fixed`: the item is in Plane's `completed` state group; `reopened`: fixed, and
a customer reported it again after the fix (« REQ-m semble revenu : {k} nouveaux signalements depuis la
correction. »). A bug never sent has no life yet (None): its status before sending is the PO's
(`request.bug_status`). A cancelled item reads as `sent`: the team closed it without a fix, the PO decides
what that means (« ne sera pas corrigé » is hers, never inferred).

The caller passes the item's facts from the mirror (`backlog/snapshot.PlaneItem`: `group`, `completed_at`)
and the dates the bug's evidence was received; nothing here calls Plane.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from app.domain.vocabulary import BugLife

DONE_GROUP = "completed"  # Plane's state group of a finished work item


@dataclass(frozen=True)
class SentItem:
    """What the mirror says of the bug's work item."""

    group: str  # backlog | unstarted | started | completed | cancelled ("" if unknown)
    completed_at: datetime | None


@dataclass(frozen=True)
class Life:
    stage: BugLife
    fixed_at: datetime | None = None
    new_reports: int = 0  # reports received after the fix (`reopened` when one or more)


def bug_life(item: SentItem | None, reports: Sequence[datetime]) -> Life | None:
    """The bug's life from its work item and the dates of its reports; None when it was never sent."""
    if item is None:
        return None
    if item.group != DONE_GROUP:
        return Life("sent")
    if item.completed_at is None:  # done in Plane, the date not given: fixed, no report can be dated after
        return Life("fixed")
    after = sum(1 for at in reports if at > item.completed_at)
    return Life("reopened" if after else "fixed", fixed_at=item.completed_at, new_reports=after)
