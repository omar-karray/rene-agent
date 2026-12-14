"""The batch's selection (S3; owner decision 12). Pure, deterministic.

The features of the current plan, in plan order, inside the horizon (not Won't), until N are chosen. Skipped,
each with its reason shown to the PO: a bug (`bug`, never reached through the feature lane but kept as a
guard), a request with a waiting, approved or pushed story (`has_story`), one matched to a backlog work item
(`in_backlog`), one whose latest story the PO set aside unless asked (`set_aside`), one with a draft in flight
(`in_flight`). A re-run after a crash drafts only what is missing: what the first run drafted waits for the
PO, so it is skipped as `has_story`.

One reason per skip, the first that holds in the order `bug`, `in_flight`, `has_story`, `in_backlog`,
`set_aside`: the most direct one for the PO (a draft running now says more than an older story; a story says
more than the backlog match it may have been pushed as).
"""

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from app.prioritization.rules.scoring import MoSCoW
from app.stories.views import SkipReason, StoryListItem


class BatchCandidate(BaseModel):
    """A request of the plan as the selection reads it."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    kind: str  # `feature` or `bug`
    title: str = ""  # the shown title, for the report (the selection does not read it)
    position: int
    category: MoSCoW
    story_id: int | None = None  # its latest story waiting, approved or pushed
    backlog_ref: str | None = None
    set_aside: bool = False  # its latest story the PO set aside (« Laisser de côté »)
    in_flight: bool = False


class Skip(BaseModel):
    model_config = ConfigDict(frozen=True)

    request_id: int
    reason: SkipReason


KEPT_STATUSES = frozenset({"approved", "pushed"})  # with a draft that waits for the PO


def kept_stories(rows: Sequence[StoryListItem]) -> dict[int, int]:
    """Request id → its newest story the PO still has to review or already approved (waiting, approved or
    pushed). `rows` newest first, as `runner.list_stories` answers. A draft whose run failed before the review
    is not kept (nothing waits), nor a set-aside one (`set_aside` says it)."""
    kept: dict[int, int] = {}
    for row in rows:
        if row.request_id not in kept and (row.status in KEPT_STATUSES or row.waiting):
            kept[row.request_id] = row.story_id
    return kept


def skip_reason(candidate: BatchCandidate, include_set_aside: bool) -> SkipReason | None:
    """Why the batch does not draft this request, or None (see the module doc for the order)."""
    if candidate.kind == "bug":
        return "bug"
    if candidate.in_flight:
        return "in_flight"
    if candidate.story_id is not None:
        return "has_story"
    if candidate.backlog_ref is not None:
        return "in_backlog"
    if candidate.set_aside and not include_set_aside:
        return "set_aside"
    return None


def select_batch(
    candidates: Sequence[BatchCandidate], n: int, *, include_set_aside: bool = False
) -> tuple[tuple[int, ...], tuple[Skip, ...]]:
    """The request ids to draft, in plan order (at most `n`), and the skips met before the n-th was chosen.
    Won't is outside the horizon: neither chosen nor skipped. `ValueError` on `n` < 1 or a request given
    twice."""
    if n < 1:
        raise ValueError(f"a batch drafts at least 1 request, not {n}")
    seen: set[int] = set()
    for c in candidates:
        if c.request_id in seen:
            raise ValueError(f"request {c.request_id} is in the plan twice")
        seen.add(c.request_id)
    chosen: list[int] = []
    skips: list[Skip] = []
    for c in sorted(candidates, key=lambda c: (c.position, c.request_id)):
        if len(chosen) == n:
            break
        if c.category == "wont":
            continue
        reason = skip_reason(c, include_set_aside)
        if reason is None:
            chosen.append(c.request_id)
        else:
            skips.append(Skip(request_id=c.request_id, reason=reason))
    return tuple(chosen), tuple(skips)
