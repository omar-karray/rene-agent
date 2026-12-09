"""`feedback_theme` derived from the needs (plan §4, §13): a feedback is in a theme when one of its needs sits
in a request of that theme; never written by hand. Pure. ADR-069.

Since v2 the table is a projection of `feedback_need.request_id` → `request.theme_id`, rewritten by
`save_themes` like `evidence` is by `save_requests`, so trends, counts, Flux and René read it as before. The
projection covers the themes that hold a v2 request (one with a centroid); a theme with none (v1's, until the
cutover) is left as it is. A feedback with two needs in two themes is in both.

The rewrite is a difference, not a delete-and-insert: only the rows that change are touched, and a theme whose
members changed is reported, so its centroid and `last_run_id` follow and a re-run with nothing new changes
nothing.
"""

from collections.abc import Collection
from dataclasses import dataclass

Member = tuple[int, int]  # (feedback id, theme id): one `feedback_theme` row


@dataclass(frozen=True)
class MemberChanges:
    added: tuple[Member, ...]  # rows to insert, sorted
    removed: tuple[Member, ...]  # rows to delete, sorted
    themes: tuple[int, ...]  # the themes whose members changed, sorted

    def __bool__(self) -> bool:
        return bool(self.added or self.removed)


def member_changes(
    current: Collection[Member], wanted: Collection[Member], scope: Collection[int]
) -> MemberChanges:
    """From the rows of the themes in `scope` today (`current`) to what the needs make (`wanted`): what to
    insert and delete. Rows of a theme outside `scope` are never touched."""
    inside = set(scope)
    now = {m for m in current if m[1] in inside}
    target = {m for m in wanted if m[1] in inside}
    added, removed = sorted(target - now), sorted(now - target)
    return MemberChanges(
        added=tuple(added),
        removed=tuple(removed),
        themes=tuple(sorted({t for _, t in added} | {t for _, t in removed})),
    )
