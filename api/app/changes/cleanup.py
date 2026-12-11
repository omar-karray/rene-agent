"""The guided cleanup's candidates (LT 5c, owner 2026-12-10): code finds them, René proposes one card at a
time, the PO decides. Pure: the rows come in as plain facts, the candidates go out sorted, so the same backlog
always gives the same queue. No flow here (layer 4b's loop reads these).

- `duplicates`: two requests of one kind whose centroids are as close as a need that joins a request
  (`domain/requests.DUPLICATE_SIMILARITY`, the one threshold): the card proposes `merge`.
- `thin_requests`: a request left with a single need: `merge`, or `release` its need.
- `thin_themes`: a theme empty (`delete_theme`) or with a single request (`merge_theme`).
- `homeless_needs`: an open need close to no request: `create` a request of it, or set it aside.
- `waiting_needs`: a need « sans suite » or « plus tard » for `REVIEW_AFTER` or more: the PO reviews it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations

import numpy as np

from app.domain.clustering import unit
from app.domain.requests import DUPLICATE_SIMILARITY
from app.domain.vocabulary import NeedAside, NeedKind

# How long a need waits aside before the cleanup asks about it again (owner's « for a while »).
REVIEW_AFTER = timedelta(days=30)

type Vector = Sequence[float]


@dataclass(frozen=True)
class RequestFacts:
    id: int
    kind: NeedKind
    needs: int
    centroid: Vector | None  # None: no vector yet (its needs wait for the embedding pass)


@dataclass(frozen=True)
class ThemeFacts:
    id: int
    requests: int


@dataclass(frozen=True)
class OpenNeedFacts:
    id: int
    vector: Vector | None


@dataclass(frozen=True)
class AsideNeedFacts:
    id: int
    aside: NeedAside
    since: datetime


@dataclass(frozen=True)
class Duplicate:
    absorbed: int  # the later request (the higher id): the merge keeps the older one
    into: int
    similarity: float


def duplicates(requests: Sequence[RequestFacts], threshold: float = DUPLICATE_SIMILARITY) -> list[Duplicate]:
    """Pairs of requests of one kind at `threshold` or closer, the closest first (then by ids)."""
    found: list[Duplicate] = []
    vectored = sorted((r for r in requests if r.centroid is not None), key=lambda r: r.id)
    for a, b in combinations(vectored, 2):
        if a.kind != b.kind:
            continue
        score = _cosine(a.centroid, b.centroid)  # type: ignore[arg-type]
        if score >= threshold:
            found.append(Duplicate(absorbed=b.id, into=a.id, similarity=round(score, 4)))
    return sorted(found, key=lambda d: (-d.similarity, d.into, d.absorbed))


def thin_requests(requests: Sequence[RequestFacts]) -> list[int]:
    return sorted(r.id for r in requests if r.needs == 1)


def thin_themes(themes: Sequence[ThemeFacts]) -> list[int]:
    """Empty themes first (nothing to decide but the delete), then the single-request ones."""
    return [t.id for t in sorted((t for t in themes if t.requests <= 1), key=lambda t: (t.requests, t.id))]


def homeless_needs(
    needs: Sequence[OpenNeedFacts], requests: Sequence[RequestFacts], threshold: float = DUPLICATE_SIMILARITY
) -> list[int]:
    """Open needs with a vector whose closest request is below `threshold` (every one, when there is none)."""
    centroids = [r.centroid for r in requests if r.centroid is not None]
    homeless = []
    for need in needs:
        if need.vector is None:
            continue
        if not centroids or max(_cosine(need.vector, c) for c in centroids) < threshold:
            homeless.append(need.id)
    return sorted(homeless)


def waiting_needs(
    needs: Sequence[AsideNeedFacts], *, now: datetime, after: timedelta = REVIEW_AFTER
) -> list[int]:
    """Needs aside since `after` or longer, the oldest first. `now` is the caller's clock (`DEMO_NOW`)."""
    return [n.id for n in sorted((n for n in needs if now - n.since >= after), key=lambda n: (n.since, n.id))]


def _cosine(a: Vector, b: Vector) -> float:
    pair = unit(np.asarray([a, b], dtype=np.float64))
    return float(pair[0] @ pair[1])
