"""The shapes the requests stage passes between its steps (contract; lane Q fills the stubs).

The flow (plan §13, « Grouping and writing »): open needs (`OpenNeed`) join an existing request of their kind
family when clustering would have merged them into it (`clustering.assign`, a request's need vectors as its
members), the rest are clustered per kind family (`clustering.cluster`, `min_size=1`) into `NeedGroup`s. One
request per group, written by the model from **all** the group's distinct statements; only a low-cohesion
group (`Cluster.cohesion`) is partitioned by the model, over at most `MAX_BUCKETS` buckets of near-identical
statements (short keys, never raw ids), and code checks the partition (`partition_problems`).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from pydantic import BaseModel, Field

from app.core.embeddings import Vector
from app.domain.clustering import centroid
from app.domain.vocabulary import NeedAside, NeedKind, Resolution

MAX_BUCKETS = 15  # buckets shown to the model when it partitions one low-cohesion group
MAX_REQUESTS_PER_GROUP = 4


@dataclass(frozen=True)
class OpenNeed:
    """A need as grouping reads it: `feedback_need` with what its feedback adds (account, comment, flag)."""

    id: int
    feedback_id: int
    position: int
    kind: NeedKind
    statement: str
    quotes: tuple[str, ...]
    module: str | None
    vector: Vector
    suspicious: bool  # its feedback is flagged: placed by code, never shown to a model (rule 11)
    account_id: str | None  # its author's account; None: an author of no account (ADR-027)
    comment_ref: str | None = None  # a Plane comment: its id, for the backlog's parent hint
    request_id: int | None = None  # set once grouped
    # What grounding found (read with `include_answered`): an answered need (`exists`, `shipped`) is routed
    # « déjà possible » / « déjà livré », never written into a request by a model (ADR-127).
    resolution: Resolution | None = None


@dataclass(frozen=True)
class NeedInPlace:
    """One need of a feedback wherever it is now, as the panel's routes card reads it (ADR-127, owner
    2026-12-14): open, « plus tard », « sans suite », answered by the documentation, or in a request. Its
    vector is None when none is saved (code then routes it with no join and no nearest request); `alone`: it
    is the only need of its request, which no move may leave empty (`last_need`)."""

    id: int
    feedback_id: int
    position: int
    kind: NeedKind
    statement: str  # the PO's words, if theirs
    vector: Vector | None
    suspicious: bool
    request_id: int | None
    resolution: Resolution | None
    aside: NeedAside | None
    alone: bool = False


@dataclass(frozen=True)
class NeedGroup:
    """Needs of one kind family that clustering put together: one request, or a few if partitioned."""

    key: str  # stable for the same data: `<kind>-<lowest need id>`
    kind: NeedKind
    needs: tuple[OpenNeed, ...]  # sorted by need id
    centroid: Vector
    cohesion: float  # `Cluster.cohesion`: low means the model partitions the group


@dataclass(frozen=True)
class Bucket:
    """Near-identical statements of one group, shown to the model under a short key (`B1`, `B2`…)."""

    key: str
    statements: tuple[str, ...]
    need_ids: tuple[int, ...]


class PlannedRequest(BaseModel):
    title: str = Field(min_length=5, max_length=120, description="Le titre de la demande, en français.")
    description: str = Field(
        min_length=20, max_length=600, description="Ce que les clients demandent et pourquoi, sans chiffre."
    )
    buckets: list[str] = Field(
        min_length=1, description="Les clés des paquets de besoins que couvre la demande."
    )


class RequestPlan(BaseModel):
    """The model's answer for one group (prompt `write_requests` v3 and v4): its request(s)."""

    requests: list[PlannedRequest] = Field(min_length=1, max_length=MAX_REQUESTS_PER_GROUP)


def partition_problems(plan: RequestPlan, buckets: tuple[str, ...]) -> list[str]:
    """Every bucket key exactly once across the plan's requests, no unknown key; the problems in French
    (fed back in the retry), empty when the plan is a partition. Keys are compared trimmed; a key listed
    twice, in one request or in two, is doubled. Problems in a fixed order: missing, doubled, unknown."""
    if not buckets or len(set(buckets)) != len(buckets):
        raise ValueError(f"buckets must be distinct and at least one: {buckets}")
    given = [key.strip() for request in plan.requests for key in request.buckets]
    known = set(buckets)
    missing = [k for k in buckets if k not in given]
    doubled = [k for k in buckets if given.count(k) > 1]
    unknown = list(dict.fromkeys(k for k in given if k not in known))
    problems = []
    if missing:
        problems.append(
            f"paquets absents de toute demande : {', '.join(missing)} "
            "(chaque paquet doit être dans une demande)"
        )
    if doubled:
        problems.append(
            f"paquets dans plusieurs demandes : {', '.join(doubled)} (chaque paquet dans une seule demande)"
        )
    if unknown:
        problems.append(f"clés inconnues : {', '.join(unknown)} (les seules clés sont {', '.join(buckets)})")
    return problems


@dataclass(frozen=True)
class WrittenRequest:
    """A request ready to save: its text, its needs, and how it was made."""

    key: str  # the group's key, or `<group key>/<n>` when the group was partitioned
    kind: NeedKind
    title: str
    description: str
    need_ids: tuple[int, ...]
    centroid: Vector  # unit mean of its needs' vectors (`request.centroid`)
    recovered: bool = False  # a bucket the model left out, placed by code (the run records it)


def unit_mean(vectors: Sequence[Sequence[float]]) -> Vector:
    """The unit-length mean direction of some vectors: a request's centroid over its needs."""
    mean: Vector = centroid(np.asarray(vectors, dtype=np.float64)).tolist()
    return mean
