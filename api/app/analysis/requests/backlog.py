"""A written request as backlog matching reads it: the adapter to `match.Need` (contract).

Matching is reused unchanged (plan §13, « Backlog »): code shortlists the work items by the request's centroid
against their titles, the parent hint counts the request's feedback that are comments under a work item, the
model judges (`match_to_backlog`), code decides. No fold: several requests may point at one work item. Lane Q
calls `match_needs` with these and re-measures the 0.60 floor on need centroids.
"""

from collections.abc import Sequence

from app.analysis.requests.match import Need
from app.analysis.requests.model import OpenNeed, WrittenRequest, unit_mean
from app.analysis.requests.store import SavedRequest, saved_key
from app.core.model_io import defuse
from app.domain.requests import SHORTLIST_FLOOR

# The similarity under which a work item is not shown to the judge (request centroid vs work-item title).
# Measured on feedback centroids (0.60, journal T4.4); a request's centroid is now a mean of need vectors
# (statement + quotes), closer to a title. Re-measured by the lead on the first live requests: for the gold
# `match:BL-xx` items, the expected work item's similarity to its request (all must stay above), and the
# `new_feature` items' best similarity (as many as possible below); the floor sits under the lowest expected
# one.
MATCH_FLOOR = SHORTLIST_FLOOR


def _brief(kind: str, title: str, description: str) -> str:
    label = "bug" if kind == "bug" else "demande de fonctionnalité"
    return (
        f"<besoin>\nType : {label}\nTitre : {defuse(title)}\nDescription : {defuse(description)}\n</besoin>"
    )


def brief_of(request: WrittenRequest) -> str:
    """What the judge reads of the request: its kind, title and description, as delimited data (model text
    written from customer words: defused like customer text)."""
    return _brief(request.kind, request.title, request.description)


def need_for_matching(request: WrittenRequest, needs: Sequence[OpenNeed]) -> Need:
    """`analysis.requests.match.Need` of a written request: one voice per unflagged feedback behind it, its
    comment id when it is a Plane comment (the parent hint), in feedback order."""
    mine = sorted(
        (n for n in needs if n.id in set(request.need_ids)), key=lambda n: (n.feedback_id, n.position)
    )
    voices = {n.feedback_id: n.comment_ref for n in mine if not n.suspicious}
    return Need(
        key=request.key,
        centroid=request.centroid,
        brief=brief_of(request),
        comment_refs=tuple(voices.values()),
    )


def saved_for_matching(request: SavedRequest) -> Need:
    """`analysis.requests.match.Need` of a saved request whose backlog check is still to make (Plane was
    unreachable when it was saved): its key `request-<id>`, its needs' centroid, its own text, its
    comment ids."""
    return Need(
        key=saved_key(request.id),
        centroid=unit_mean(request.need_vectors),
        brief=_brief(request.kind, request.title, request.description),
        comment_refs=request.comment_refs,
    )
