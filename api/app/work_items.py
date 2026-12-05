"""A Plane work item as an object page links it (TU.3): Plane's id, the reference the PO reads (`CAD-12`) and
its page in Plane. Two places hold the reference, and both end here in one shape:

- a request's backlog match keeps it as the backlog check stored it (`request.backlog_match`, read by
  `domain.requests.matched_ref`): no Plane call;
- a pushed story keeps only Plane's id (`story.plane_issue_id`, T6.4): its reference comes from the backlog
  snapshot Flux reads (`app/backlog_snapshot.py`, cached a minute), as `/feed` finds it. Plane unreachable, or
  an item pushed after the cached snapshot was read: the reference is unknown for now (`ref` and `url` null,
  the id kept), and the next snapshot brings it.

The URL is built from the reference by `core.links.work_item_url`, the one place its shape lives (rule 8).
"""

from collections.abc import Collection, Mapping

from pydantic import BaseModel

from app.backlog_snapshot import PLANE_WAIT_S, SnapshotCache
from app.core.links import work_item_url
from app.core.settings import Settings
from app.domain.requests import matched_ref


class WorkItemLink(BaseModel):
    id: str  # Plane's id: what `request.plane_issue_id` and `story.plane_issue_id` store
    ref: str | None  # CAD-12; None: not known yet (Plane unreachable, or not in the cached snapshot)
    url: str | None  # its page in Plane; None without a reference


def work_item_link(item_id: str, ref: str | None, settings: Settings) -> WorkItemLink:
    return WorkItemLink(id=item_id, ref=ref, url=None if ref is None else work_item_url(ref, settings))


def matched_work_item(backlog_match: Mapping[str, object] | None, settings: Settings) -> WorkItemLink | None:
    """The work item a request's backlog check matched; None for a new need or an unchecked request. A match
    stored without its reference keeps its id and no link (`matched_ref` then answers the id itself)."""
    item_id = (backlog_match or {}).get("work_item_id")
    if not item_id:
        return None
    ref = matched_ref(backlog_match)
    return work_item_link(str(item_id), None if ref == str(item_id) else ref, settings)


async def snapshot_refs(cache: SnapshotCache, item_ids: Collection[str]) -> dict[str, str]:
    """The references of these work items, by id, from the backlog snapshot waited on at most `PLANE_WAIT_S`.
    No id asked: Plane is not read at all (a page with no pushed story never waits on it)."""
    if not item_ids:
        return {}
    snapshot = await cache.within(PLANE_WAIT_S)
    if snapshot is None:
        return {}
    return {item.id: item.ref for item in snapshot.items if item.id in item_ids}
