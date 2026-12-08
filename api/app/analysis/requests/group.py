"""Open needs → saved requests and new groups, by code only (hard rule 1). Lane Q.

No new maths (plan §13): `domain/clustering.assign` with each saved request's need vectors as its members
(`attach`), then `domain/clustering.cluster(min_size=1)` over what is left (`new_groups`), **per kind family**
(a bug never shares a request with a feature), so a request keeps its identity as needs arrive and the result
is the same from zero or incrementally (ADR-041). A group may be a single need: one customer's ask is still a
request. The module is stored but weighs nothing here until the eval says so (δ = 0, plan §13).

A group is written as one request; only a low-cohesion group (`Cluster.cohesion` below `PARTITION_COHESION`)
is shown to the model in buckets of near-identical needs (`buckets_of`), for it to say which buckets are one
capability and which are several (`write.py`, checked by `model.partition_problems`).

Every function here is deterministic: the same needs in any order give the same groups, keys and buckets.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from app.analysis.reading.check import statement_key
from app.analysis.requests.model import MAX_BUCKETS, Bucket, NeedGroup, OpenNeed
from app.analysis.requests.store import SavedRequest
from app.domain.clustering import assign, cluster
from app.domain.vocabulary import NEED_KINDS

# How far apart (mean cosine distance, average linkage) two groups of needs may be and still be one request.
# Measured by the lead after the first live reading, with no model call: `new_groups` swept over the stored
# need vectors (0.25 → 0.50 by 0.01) against the gold topics of `seed/data/feedback.json` (`theme`): each
# topic recovered as one group at ≥ 0.8 recall and purity, no bug topic inside a feature group, needs per
# feedback near 1.3. The ADR records the plateau, not a point (as ADR-032 did). Start: the feedback-space
# value (0.395, ADR-032), not yet measured on need vectors (statement + quotes, narrower than a feedback).
NEED_DISTANCE = 0.395

# An open need joins a saved request when its mean cosine similarity to that request's needs is at least this
# (`clustering.assign` at distance 1 - ATTACH_SIMILARITY). Equal to 1 - NEED_DISTANCE: a join is the merge
# clustering would have made, so a re-run attaches what a run from zero would have grouped (ADR-041). Measured
# by the same sweep, replayed incrementally: the gold's needs grouped in two halves by `received_at` (first
# half grouped, second half attached), compared with the from-zero grouping; raise it only if late needs pile
# into broad requests.
ATTACH_SIMILARITY = round(1 - NEED_DISTANCE, 3)

# Below this cohesion (mean cosine of a group's needs to its centroid, 1 = identical texts) a group is shown
# to the model in buckets to partition; at or above it, it is one request. A pair of needs at NEED_DISTANCE
# has a cohesion near 0.90, a large group at the threshold near 0.78. Measured with the same sweep: the share
# of gold groups holding two gold topics, by cohesion, gives the line under which partitioning pays (the
# notification digest's SMS and type filters, the Asana import's gaps). 1.0 partitions every group of two
# buckets or more; 0 partitions none.
PARTITION_COHESION = 0.85

# Needs this close (cosine distance, average linkage) are near-identical: one bucket, one line for the model.
# Widened by BUCKET_STEP until a group has at most MAX_BUCKETS buckets. Checked by reading the buckets of the
# partitioned groups of a live run (console, run trace): two buckets saying the same thing → raise it.
BUCKET_DISTANCE = 0.15
BUCKET_STEP = 0.05


@dataclass(frozen=True)
class Attachment:
    joins: dict[int, tuple[int, ...]]  # saved request id → the open need ids that join it, by id
    left: tuple[OpenNeed, ...]  # the needs that join no request, by id


def _by_id(needs: Sequence[OpenNeed]) -> list[OpenNeed]:
    return sorted(needs, key=lambda n: n.id)


def attach(
    needs: Sequence[OpenNeed], requests: Sequence[SavedRequest], *, similarity: float = ATTACH_SIMILARITY
) -> Attachment:
    """Which open needs join which saved request of their kind (`clustering.assign`, a request's need
    vectors as its members; a request with none is skipped), and the needs left. Same input in any order →
    same result."""
    joins: dict[int, tuple[int, ...]] = {}
    taken: set[int] = set()
    for kind in NEED_KINDS:
        mine = _by_id([n for n in needs if n.kind == kind])
        members = {r.id: r.need_vectors for r in requests if r.kind == kind and r.need_vectors}
        if not mine or not members:
            continue
        assignment = assign(
            [str(n.id) for n in mine], [n.vector for n in mine], members, threshold=1 - similarity, min_size=1
        )
        for request_id, need_ids in assignment.joins.items():
            joins[request_id] = tuple(sorted(int(i) for i in need_ids))
            taken |= set(joins[request_id])
    return Attachment(
        joins=dict(sorted(joins.items())), left=tuple(n for n in _by_id(needs) if n.id not in taken)
    )


def new_groups(needs: Sequence[OpenNeed], *, distance: float = NEED_DISTANCE) -> tuple[NeedGroup, ...]:
    """The needs left after attaching, grouped per kind (`clustering.cluster`, `min_size=1`): features
    first, then bugs; within a kind the largest group first, then by lowest need id. Key
    `<kind>-<lowest need id>`."""
    groups: list[NeedGroup] = []
    for kind in NEED_KINDS:
        mine = {n.id: n for n in needs if n.kind == kind}
        if not mine:
            continue
        ids = sorted(mine)
        clustering = cluster(
            [str(i) for i in ids], [mine[i].vector for i in ids], threshold=distance, min_size=1
        )
        found = [
            NeedGroup(
                key=f"{kind}-{min(int(i) for i in c.ids)}",
                kind=kind,
                needs=tuple(mine[i] for i in sorted(int(i) for i in c.ids)),
                centroid=list(c.centroid),
                cohesion=c.cohesion,
            )
            for c in clustering.clusters
        ]
        groups += sorted(found, key=lambda g: (-len(g.needs), g.needs[0].id))
    return tuple(groups)


def distinct_statements(needs: Sequence[OpenNeed]) -> tuple[str, ...]:
    """The needs' statements, each once (case, accents and punctuation ignored), the most frequent first,
    then by need id; the first wording seen is kept."""
    counts: Counter[str] = Counter()
    first: dict[str, str] = {}
    for n in _by_id(needs):
        key = statement_key(n.statement)
        counts[key] += 1
        first.setdefault(key, n.statement.strip())
    order = {key: k for k, key in enumerate(first)}
    return tuple(first[k] for k in sorted(first, key=lambda k: (-counts[k], order[k])))


def _parts(shown: list[OpenNeed], distance: float, limit: int) -> list[list[OpenNeed]]:
    """Near-identical needs together, the distance widened until there are at most `limit` parts."""
    by_id = {n.id: n for n in shown}
    ids = [str(n.id) for n in shown]
    vectors = [n.vector for n in shown]
    while True:
        clusters = cluster(ids, vectors, threshold=distance, min_size=1).clusters
        if len(clusters) <= limit or distance + BUCKET_STEP >= 2:
            break
        distance += BUCKET_STEP
    if len(clusters) > limit:  # unreachable for real vectors (all merge below distance 2): one bucket
        return [shown]
    return [[by_id[int(i)] for i in c.ids] for c in clusters]


def buckets_of(
    group: NeedGroup,
    *,
    cohesion: float = PARTITION_COHESION,
    distance: float = BUCKET_DISTANCE,
    limit: int = MAX_BUCKETS,
) -> tuple[Bucket, ...]:
    """What the model is shown of a group: its unflagged needs (rule 11) in buckets `B1`, `B2`… of
    near-identical needs, ordered by lowest need id. A cohesive group is one bucket (one request); a group of
    flagged needs only has none (no request)."""
    shown = _by_id([n for n in group.needs if not n.suspicious])
    if not shown:
        return ()
    parts = [shown] if group.cohesion >= cohesion or len(shown) == 1 else _parts(shown, distance, limit)
    ordered = sorted((_by_id(p) for p in parts), key=lambda p: p[0].id)
    return tuple(
        Bucket(key=f"B{k}", statements=distinct_statements(p), need_ids=tuple(n.id for n in p))
        for k, p in enumerate(ordered, start=1)
    )
