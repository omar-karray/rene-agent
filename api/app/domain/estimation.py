"""Relative estimation (T6.3, ARCHITECTURE §4.4): what code decides around the model's Fibonacci estimate.

A story is estimated against the team's own reference stories (`seed/world/backlog.yaml`, `reference: true`:
five delivered stories at 2, 3, 5, 8 and 13 points), never in absolute days: points only mean something
relative to work the team has already sized. The model reads the story and every reference, ordered by
similarity, and says for each one whether the story is smaller, comparable or bigger
(`graphs/stories_estimate.py`). Code owns the rest:

- `FIBONACCI`: the scale, the canon's (`seed/world.py` imports it from here).
- `nearest`: the references ordered by cosine similarity to the story, ties broken by id. It orders the list
  the model reads; it does not filter it (every reference is shown, so the relations bracket the points).
- `consistent`: a relation must agree with the points. « plus grosse » than a reference needs at least its
  points, « plus petite » at most (the scale rounds), « comparable » the same Fibonacci step or the next one
  either way. An estimate whose
  comparisons contradict its own points is refused on the single retry: the comparisons are the explanation,
  so they must hold.
- `split_suggested`: above `SPLIT_ABOVE` (13) a story is too big for a sprint; the model must then propose
  sub-stories. Code decides that from the points, not the model.
- `Estimate`: what the story row keeps (`story.estimate`) and the API shows; `estimate_line` is the line the
  Plane work item and the Markdown export carry.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

FIBONACCI: tuple[int, ...] = (1, 2, 3, 5, 8, 13, 21)
Points = Literal[1, 2, 3, 5, 8, 13, 21]
SPLIT_ABOVE = 13
Relation = Literal["plus_petite", "comparable", "plus_grosse"]
Area = Literal["interface", "serveur", "donnees", "integration", "inconnues"]

type Vector = list[float]


@dataclass(frozen=True)
class Reference:
    """A reference story of the canon: its id (« BL-03 »), title, points, and the text that is embedded and
    shown to the model."""

    id: str
    title: str
    points: int
    text: str


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def nearest(
    vector: Sequence[float], references: Sequence[tuple[Reference, Vector]], k: int | None = None
) -> list[tuple[Reference, float]]:
    """The references with their similarity to `vector`, most similar first, ties by id; the first `k`
    (all by default)."""
    scored = [(ref, cosine(vector, v)) for ref, v in references]
    scored.sort(key=lambda pair: (-pair[1], pair[0].id))
    return scored if k is None else scored[:k]


def step(points: int) -> int:
    """The position of `points` on the scale; `ValueError` off the scale."""
    if points not in FIBONACCI:
        raise ValueError(f"{points} points is not on the Fibonacci scale {FIBONACCI}")
    return FIBONACCI.index(points)


def consistent(points: int, relation: Relation, reference_points: int) -> bool:
    """Whether « the story is `relation` than a reference of `reference_points` » agrees with `points`.

    The scale rounds: a story a little bigger than an 8 but far from a 13 is an 8, so « plus grosse » needs at
    least the reference's points and « plus petite » at most (strict, two neighbouring references such as 8
    and 13 left no point for a story between them: a live draft was refused twice). Only the order is
    checked: « plus petite » than a 2 with 3 points is still a contradiction."""
    if relation == "plus_grosse":
        return step(points) >= step(reference_points)
    if relation == "plus_petite":
        return step(points) <= step(reference_points)
    return abs(step(points) - step(reference_points)) <= 1


def split_suggested(points: int) -> bool:
    return points > SPLIT_ABOVE


# ── What is stored and served ───────────────────────────────────────────────────────────────────────


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ReferenceShown(_Frozen):
    """A reference as the model saw it, with the similarity code ordered it by (2 decimals)."""

    reference_id: str
    title: str
    points: int
    similarity: float


class Comparison(_Frozen):
    reference_id: str
    title: str
    points: int
    relation: Relation
    why: str


class Driver(_Frozen):
    """What makes the story cost what it costs: an area (interface, serveur, données, intégration,
    inconnues) and why."""

    area: Area
    why: str


class Estimate(_Frozen):
    """The agent's relative estimate of a story.

    - `stale`: the PO edited the story after it was estimated; the estimate describes the drafted text.
    - `split`: the model's sub-story titles, only when `split_suggested` (points above `split_threshold`).
    """

    points: Points
    scale: tuple[int, ...] = FIBONACCI
    rationale: str
    stale: bool = False
    prompt: str
    references_shown: tuple[ReferenceShown, ...]
    comparisons: tuple[Comparison, ...]
    drivers: tuple[Driver, ...]
    split_suggested: bool
    split_threshold: int = SPLIT_ABOVE
    split: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _split_follows_the_points(self) -> "Estimate":
        if self.split_suggested != split_suggested(self.points):
            raise ValueError(f"split_suggested is code's: points above {SPLIT_ABOVE}")
        if self.split and not self.split_suggested:
            raise ValueError("sub-stories only when a split is suggested")
        return self


_RELATION_TEXT: dict[Relation, str] = {
    "comparable": "comparable à",
    "plus_grosse": "plus grosse que",
    "plus_petite": "plus petite que",
}


def estimate_line(estimate: Estimate) -> str:
    """The estimate in one French sentence, for the Plane description and the Markdown export:
    « Estimation : 5 points, relative aux stories de référence (comparable à BL-03 ; plus grosse que BL-01,
    BL-02 ; plus petite que BL-04, BL-05). »"""
    groups = []
    for relation in ("comparable", "plus_grosse", "plus_petite"):
        ids = sorted(c.reference_id for c in estimate.comparisons if c.relation == relation)
        if ids:
            groups.append(f"{_RELATION_TEXT[relation]} {', '.join(ids)}")
    line = f"Estimation : {estimate.points} points, relative aux stories de référence ({' ; '.join(groups)})."
    if estimate.split:
        line += f" Découpage suggéré : {' ; '.join(estimate.split)}."
    if estimate.stale:
        line += " Estimée avant les modifications de la PO."
    return line
