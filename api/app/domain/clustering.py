"""Theme clustering (T4.2, ARCHITECTURE §4.2): feedback vectors → groups, by code only (hard rule 1).

Average-linkage agglomerative clustering on cosine distance, stopped at a distance threshold, then a minimum
size. Why this algorithm (measured in T4.2 on the 273 dataset items, numbers in the journal and ADR-032):
- the number of themes is not known in advance, so k-means is out; a threshold on the average distance
  between two groups is one number a PO can read ("items in a theme are this close on average");
- average linkage, not single (chains two themes through one bridging item) nor complete (splits a theme at
  its single most distant pair);
- complete linkage and Ward were measured too: neither recovered more themes, and Ward let how-to questions
  into themes; HDBSCAN would add scikit-learn and two density parameters for a few hundred items, where
  agglomerative clustering is ~40 lines of numpy whose result the merge distances fully explain.

Deterministic, whatever the input order: points are sorted by id first, a tie between two merges goes to the
lowest pair of indices, clusters come out ordered by size then first id, members by id. No randomness, so no
seed. Groups below `min_size` are the residual: they are not themes (no theme inflation from one-off
messages) and stay available for the next run, where new feedback may join them (ADR-022).

Joining existing themes (T4.3, ADR-022, ADR-041): before the residual is clustered, `assign` adds to an
existing theme what clustering would have merged into it, by the same rule (average cosine distance to the
theme's members at most `DISTANCE_THRESHOLD`), so themes keep their identity as feedback arrives. The new
items are grouped first: a group of at least `min_size` is judged as a whole and either joins one theme
whole or stays together to become a new theme (a live injection is never absorbed item by item); smaller
groups and single items are judged one by one. Every decision of a pass is taken against the themes as
they were when the pass started, and passes repeat until nothing joins, so the input order never matters
and a re-run with nothing new joins nothing.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Vectors = NDArray[np.float64]

# Chosen in T4.2 on the 273 first items (journal, ADR-032): the 11 themes were recovered whole (recall >= 0.8)
# and pure (>= 0.8) for any threshold in [0.400, 0.425], and 0.41 was taken. G1 (2026-12-04) clustered all 316
# items from zero and found the plateau had moved: at 0.41 the Gantt PDF export and Gantt dependencies themes
# merge (76 % pure, twice in a row); in [0.385, 0.405] all 11 labelled themes stay whole and the five planted
# ones pure; below 0.38 Slack duplicates splits. 0.395 sits in the middle of that plateau. A minimum of 4
# drops a 3-item fragment of the Gantt export theme; the smallest real theme has 9 items, the injection 12.
DISTANCE_THRESHOLD = 0.395
MIN_SIZE = 4
REPRESENTATIVES = 8  # items shown to the naming model per theme (ARCHITECTURE §4.2: "~8 representative")


@dataclass(frozen=True)
class Cluster:
    ids: tuple[str, ...]  # members, sorted
    centroid: tuple[float, ...]  # unit-length mean of the members' vectors
    cohesion: float  # mean cosine similarity of the members to the centroid (1 = identical texts)


@dataclass(frozen=True)
class Clustering:
    clusters: tuple[Cluster, ...]  # largest first, then by first id
    residual: tuple[str, ...]  # in no cluster of at least `min_size`, sorted


def unit(vectors: Vectors) -> Vectors:
    """Rows scaled to unit length (cosine similarity is then a dot product); a zero row stays zero."""
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, norms, out=np.zeros_like(vectors), where=norms > 0)


def centroid(vectors: Vectors) -> Vectors:
    """The unit-length mean direction of unit vectors: what a theme is compared against."""
    mean: Vectors = unit(unit(vectors).mean(axis=0, keepdims=True))[0]
    return mean


def similarity(vectors: Vectors, to: Vectors) -> NDArray[np.float64]:
    """Cosine similarity of each row of `vectors` to the single vector `to`."""
    result: NDArray[np.float64] = unit(vectors) @ unit(to[np.newaxis, :])[0]
    return result


def _average_linkage(points: Vectors, threshold: float) -> list[list[int]]:
    """Merge the two closest groups (mean pairwise cosine distance) until the closest pair is farther than
    `threshold`. Lance-Williams update, O(n³) on a few hundred points: well under a second."""
    n = len(points)
    distance = 1.0 - points @ points.T
    np.fill_diagonal(distance, np.inf)
    members: list[list[int]] = [[i] for i in range(n)]
    alive = np.ones(n, dtype=bool)
    while alive.sum() > 1:
        flat = int(np.argmin(distance))  # row-major: ties go to the lowest (i, j), so runs repeat exactly
        i, j = divmod(flat, n)
        if distance[i, j] > threshold:
            break
        a, b = (i, j) if i < j else (j, i)  # the merged group keeps the lower index
        size_a, size_b = len(members[a]), len(members[b])
        merged = (size_a * distance[a] + size_b * distance[b]) / (size_a + size_b)
        distance[a, :] = merged
        distance[:, a] = merged
        distance[a, a] = np.inf
        distance[b, :] = np.inf
        distance[:, b] = np.inf
        members[a] = sorted(members[a] + members[b])
        members[b] = []
        alive[b] = False
    return [m for m in members if m]


def cluster(
    ids: Sequence[str],
    vectors: Vectors | Sequence[Sequence[float]],
    *,
    threshold: float = DISTANCE_THRESHOLD,
    min_size: int = MIN_SIZE,
) -> Clustering:
    """Group `ids` by their `vectors` (one row per id). Same ids and vectors in any order → same result."""
    _checked(ids, vectors, threshold, min_size)
    if not ids:
        return Clustering(clusters=(), residual=())
    order = sorted(range(len(ids)), key=lambda k: ids[k])
    sorted_ids = [ids[k] for k in order]
    points = unit(np.asarray(vectors, dtype=np.float64)[order])
    clusters: list[Cluster] = []
    residual: list[str] = []
    for group in _average_linkage(points, threshold):
        group_ids = tuple(sorted_ids[k] for k in group)
        if len(group) < min_size:
            residual.extend(group_ids)
            continue
        center = centroid(points[group])
        cohesion = float(similarity(points[group], center).mean())
        clusters.append(Cluster(ids=group_ids, centroid=tuple(center.tolist()), cohesion=round(cohesion, 4)))
    clusters.sort(key=lambda c: (-len(c.ids), c.ids[0]))
    return Clustering(clusters=tuple(clusters), residual=tuple(sorted(residual)))


@dataclass(frozen=True)
class Assignment:
    joins: dict[int, tuple[str, ...]]  # theme id → the items that join it, sorted
    centroids: dict[int, tuple[float, ...]]  # each joined theme's new centroid, over all its members
    passes: int  # rounds until nothing joined (0: nothing to decide)


def _closest(points: Vectors, themes: Mapping[int, Vectors], threshold: float) -> int | None:
    """The theme whose members are, on average, closest to `points` (all pairs), if within `threshold`;
    a tie goes to the lower theme id."""
    distance, theme = min((float(1.0 - (points @ members.T).mean()), t) for t, members in themes.items())
    return theme if distance <= threshold else None


def _checked(
    ids: Sequence[str], vectors: Vectors | Sequence[Sequence[float]], threshold: float, min_size: int
) -> None:
    if len(ids) != len(vectors):
        raise ValueError(f"{len(ids)} ids for {len(vectors)} vectors")
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate ids")
    if not 0 < threshold < 2:
        raise ValueError("threshold is a cosine distance, between 0 and 2")
    if min_size < 1:
        raise ValueError("min_size must be at least 1")


def assign(
    ids: Sequence[str],
    vectors: Vectors | Sequence[Sequence[float]],
    themes: Mapping[int, Vectors | Sequence[Sequence[float]]],
    *,
    threshold: float = DISTANCE_THRESHOLD,
    min_size: int = MIN_SIZE,
) -> Assignment:
    """Which of `ids` join which existing theme (`themes`: theme id → its members' vectors). Same input in any
    order → same result."""
    _checked(ids, vectors, threshold, min_size)
    members = {t: unit(np.asarray(v, dtype=np.float64)) for t, v in themes.items() if len(v)}
    if not ids or not members:
        return Assignment(joins={}, centroids={}, passes=0)
    order = sorted(range(len(ids)), key=lambda k: ids[k])
    sorted_ids = [ids[k] for k in order]
    points = unit(np.asarray(vectors, dtype=np.float64)[order])
    free = list(range(len(ids)))
    joined: dict[int, list[int]] = defaultdict(list)
    passes = 0
    while free:
        passes += 1
        decided: list[tuple[int, list[int]]] = []
        for group in _average_linkage(points[free], threshold):
            items = [free[k] for k in group]
            whole = len(items) >= min_size  # a would-be theme: joins whole or stays whole
            for chosen in [items] if whole else [[i] for i in items]:
                theme = _closest(points[chosen], members, threshold)
                if theme is not None:
                    decided.append((theme, chosen))
        if not decided:
            break
        for theme, chosen in decided:  # applied once the pass is decided: a snapshot, order-independent
            joined[theme].extend(chosen)
            members[theme] = np.vstack([members[theme], points[chosen]])
        taken = {i for _, chosen in decided for i in chosen}
        free = [i for i in free if i not in taken]
    return Assignment(
        joins={t: tuple(sorted(sorted_ids[i] for i in joined[t])) for t in sorted(joined)},
        centroids={t: tuple(centroid(members[t]).tolist()) for t in sorted(joined)},
        passes=passes,
    )


def representatives(
    ids: Sequence[str], vectors: Vectors | Sequence[Sequence[float]], center: Sequence[float], k: int
) -> list[str]:
    """The `k` members closest to the centroid (ties: id), the ones the naming model reads."""
    if not ids:
        return []
    scores = similarity(np.asarray(vectors, dtype=np.float64), np.asarray(center, dtype=np.float64))
    ranked = sorted(zip(ids, scores.tolist(), strict=True), key=lambda pair: (-pair[1], pair[0]))
    return [id_ for id_, _ in ranked[:k]]
