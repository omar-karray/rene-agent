"""Unthemed requests → saved themes and new groups, by code only (hard rule 1). Lane T, ADR-069.

No new maths (plan §13): `domain/clustering.assign` with each saved theme's request centroids as its
members (`attach`), then `domain/clustering.cluster(min_size=1)` over what is left (`new_groups`), so a theme
keeps its identity as requests arrive and the result is the same from zero or incrementally (ADR-041).
Requests of both kinds are grouped together: a bug and a feature of one subject may share a theme (owner
decision 1); they stay separate requests, so triage still lists the bug.

**Minimum support** (plan §13): a new theme needs at least `MIN_REQUESTS` requests or `MIN_FEEDBACK`
distinct feedback behind them; a smaller group is no theme, its requests keep `theme_id` NULL and are grouped
again by the next run, when new requests may join them (the residual of ADR-022). Joining a saved theme needs
no support: the theme already has it. A saved theme's label is never rewritten here: joining adds members,
nothing else.

The module the reading tagged on a need weighs nothing here (δ = 0, plan §13) until the eval says so.

Every function is deterministic: the same requests in any order give the same joins, groups and keys.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.analysis.themes.model import ThemeGroup, UnthemedRequest
from app.core.embeddings import Vector
from app.domain.clustering import MIN_SIZE, assign, cluster

# How far apart (mean cosine distance between request centroids, average linkage) two groups of requests may
# be and still be one theme. Measured by the sweep (plan §5.4, `make sweep-themes`) on the owner's first full
# analysis, 2026-12-07 (63 requests), against the gold's topic families (`seed/labels.json`): the plateau
# is 0.20 to 0.24 (family purity 86 to 90 %, 14 or 15 of 23 families, incremental agreement 96 % or more);
# at 0.25 purity falls to 73 %, and from 0.40 up every request chains into one theme (the provisional 0.45
# put 62 of 63 in one). 0.22 is the plateau's middle, with room on both sides as the data grows. ADR-069.
THEME_DISTANCE = 0.22

# An unthemed request joins a saved theme when its mean cosine similarity to that theme's request centroids is
# at least this (`clustering.assign` at distance 1 - THEME_ATTACH_SIMILARITY). Equal to 1 - THEME_DISTANCE: a
# join is the merge clustering would have made, so a re-run attaches what a run from zero would have grouped
# (ADR-041). Measured by the same sweep, replayed incrementally (the first half of the requests grouped, the
# second attached, compared with the from-zero grouping): raise it only if late requests pile into broad
# themes.
THEME_ATTACH_SIMILARITY = round(1 - THEME_DISTANCE, 3)

MIN_REQUESTS = 2  # a theme groups requests: two of them make one, whatever their size
MIN_FEEDBACK = MIN_SIZE  # or one request that enough feedback backs (the feedback themes' minimum, ADR-032)


@dataclass(frozen=True)
class Attachment:
    joins: dict[int, tuple[int, ...]]  # saved theme id → the request ids that join it, by id
    left: tuple[UnthemedRequest, ...]  # the requests that join no theme, by id


@dataclass(frozen=True)
class NewThemes:
    groups: tuple[ThemeGroup, ...]  # with enough support: one theme each, to name
    unsupported: tuple[int, ...]  # request ids in a group too small to be a theme: `theme_id` stays NULL


def _by_id(requests: Sequence[UnthemedRequest]) -> list[UnthemedRequest]:
    return sorted(requests, key=lambda r: r.id)


def supported(requests: Sequence[UnthemedRequest]) -> bool:
    """A group is a theme with at least `MIN_REQUESTS` requests or `MIN_FEEDBACK` distinct feedback."""
    return len(requests) >= MIN_REQUESTS or len({f for r in requests for f in r.feedback_ids}) >= MIN_FEEDBACK


def attach(
    requests: Sequence[UnthemedRequest],
    themes: Mapping[int, Sequence[Vector]],
    *,
    similarity: float = THEME_ATTACH_SIMILARITY,
) -> Attachment:
    """Which unthemed requests join which saved theme (`themes`: theme id → its requests' centroids; a theme
    with none is skipped), and the requests left. New requests close to each other are judged as a group of
    `MIN_REQUESTS` or more (join whole or stay together), as `clustering.assign` does for a would-be theme."""
    mine = _by_id(requests)
    members = {t: list(v) for t, v in themes.items() if v}
    if not mine or not members:
        return Attachment(joins={}, left=tuple(mine))
    assignment = assign(
        [str(r.id) for r in mine],
        [r.centroid for r in mine],
        members,
        threshold=1 - similarity,
        min_size=MIN_REQUESTS,
    )
    joins = {t: tuple(sorted(int(i) for i in ids)) for t, ids in assignment.joins.items()}
    taken = {i for ids in joins.values() for i in ids}
    return Attachment(joins=dict(sorted(joins.items())), left=tuple(r for r in mine if r.id not in taken))


def new_groups(requests: Sequence[UnthemedRequest], *, distance: float = THEME_DISTANCE) -> NewThemes:
    """The requests left after attaching, grouped (`clustering.cluster`, `min_size=1`, every kind together),
    then held to the minimum support. Groups: the most requests first, then by lowest request id; key
    `theme-<lowest request id>`."""
    by_id = {r.id: r for r in requests}
    if not by_id:
        return NewThemes(groups=(), unsupported=())
    ids = sorted(by_id)
    clustering = cluster(
        [str(i) for i in ids], [by_id[i].centroid for i in ids], threshold=distance, min_size=1
    )
    groups: list[ThemeGroup] = []
    unsupported: list[int] = []
    for found in clustering.clusters:
        members = tuple(by_id[i] for i in sorted(int(i) for i in found.ids))
        if not supported(members):
            unsupported += [r.id for r in members]
            continue
        groups.append(
            ThemeGroup(
                key=f"theme-{members[0].id}",
                requests=members,
                centroid=list(found.centroid),
            )
        )
    groups.sort(key=lambda g: (-len(g.requests), g.requests[0].id))
    return NewThemes(groups=tuple(groups), unsupported=tuple(sorted(unsupported)))
