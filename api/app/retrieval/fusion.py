"""Reciprocal Rank Fusion (TU.4 lane B1, ADR-052): several rankings of the same ids made into one. Pure.

Each ranking lists ids best first. An id scores `Σ 1 / (k + rank)` over the rankings it appears in (rank from
1). Only ranks count, never the raw scores: a cosine distance and a full-text rank live on scales that cannot
be added, and RRF needs no tuning to combine them. `k = 60` is the value of the original paper (Cormack,
Clarke and Büttcher, SIGIR 2009) and of most hybrid search engines: it damps the gap between the first ranks,
so an id found by both halves beats one found first by a single half.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

K = 60


@dataclass(frozen=True)
class Fused:
    id: int
    score: float
    ranks: Mapping[str, int]  # the id's rank (from 1) in each ranking that holds it


def rrf(rankings: Mapping[str, Sequence[int]], k: int = K) -> list[Fused]:
    """Every id of every ranking, best first. Ties: the better best rank, then the smaller id (stable)."""
    ranks: dict[int, dict[str, int]] = {}
    for name, ids in rankings.items():
        for rank, id_ in enumerate(dict.fromkeys(ids), start=1):  # a repeated id keeps its first rank
            ranks.setdefault(id_, {})[name] = rank
    fused = [Fused(id_, sum(1 / (k + r) for r in held.values()), held) for id_, held in ranks.items()]
    return sorted(fused, key=lambda f: (-f.score, min(f.ranks.values()), f.id))
