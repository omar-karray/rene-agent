"""`evidence` derived from the needs (plan §13): one row per (request, feedback), never written by hand. Pure.

Since v2 the evidence table is a projection of `feedback_need.request_id`, rewritten by `save_requests` like
`feedback_theme` is by `save_themes`: a feedback backs a request when one of its needs does; the quote shown
to the PO is the first quote of that feedback's need of lowest `position` in the request. Reach still counts a
request's accounts once per feedback (the primary key `(request_id, feedback_id)`).
"""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class PlacedNeed:
    """What the projection reads of a need: where it sits and its first quote."""

    request_id: int
    feedback_id: int
    position: int
    quote: str


@dataclass(frozen=True)
class EvidenceRow:
    request_id: int
    feedback_id: int
    quote: str


def derived_evidence(needs: Iterable[PlacedNeed]) -> list[EvidenceRow]:
    """One row per (request, feedback), the quote of its need of lowest position; sorted by request,
    feedback."""
    first: dict[tuple[int, int], PlacedNeed] = {}
    for need in needs:
        key = (need.request_id, need.feedback_id)
        if key not in first or need.position < first[key].position:
            first[key] = need
    return [EvidenceRow(r, f, first[(r, f)].quote) for r, f in sorted(first)]
