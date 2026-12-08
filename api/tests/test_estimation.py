"""Relative estimation rules code owns (T6.3): the scale, the order of the references, which relations are
consistent with the points, and when a split is required."""

import math
from typing import get_args

import pytest

from app.seed.world import FIBONACCI_POINTS
from app.stories.estimation.scale import (
    FIBONACCI,
    SPLIT_ABOVE,
    Points,
    Reference,
    consistent,
    cosine,
    nearest,
    split_suggested,
)


def ref(rid: str, points: int) -> Reference:
    return Reference(id=rid, title=f"Story {rid}", points=points, text=f"texte {rid}")


def test_the_scale_is_the_canons() -> None:
    assert FIBONACCI == (1, 2, 3, 5, 8, 13, 21)
    assert set(FIBONACCI) == FIBONACCI_POINTS  # one scale: the world imports it from here
    assert get_args(Points) == FIBONACCI  # the schema the model answers in


def test_cosine() -> None:
    assert cosine([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    assert cosine([1.0, 0.0], [0.0, 2.0]) == pytest.approx(0.0)
    assert cosine([1.0, 1.0], [1.0, 0.0]) == pytest.approx(1 / math.sqrt(2))


def test_nearest_orders_every_reference_by_similarity_then_id() -> None:
    refs = [
        (ref("BL-03", 5), [0.0, 1.0]),
        (ref("BL-01", 2), [1.0, 0.0]),
        (ref("BL-02", 3), [1.0, 0.0]),  # ties BL-01: the id breaks it
        (ref("BL-04", 8), [1.0, 1.0]),
    ]
    ordered = nearest([1.0, 0.0], refs)

    assert [r.id for r, _ in ordered] == ["BL-01", "BL-02", "BL-04", "BL-03"]  # none filtered out
    assert ordered[0][1] == pytest.approx(1.0) and ordered[-1][1] == pytest.approx(0.0)


def test_nearest_with_k() -> None:
    refs = [(ref("BL-01", 2), [1.0, 0.0]), (ref("BL-02", 3), [0.0, 1.0])]
    assert [r.id for r, _ in nearest([0.0, 1.0], refs, k=1)] == ["BL-02"]
    assert len(nearest([0.0, 1.0], refs, k=10)) == 2  # k larger than the set


@pytest.mark.parametrize(
    ("points", "relation", "ref_points", "ok"),
    [
        (5, "plus_grosse", 2, True),
        (5, "plus_grosse", 5, True),  # the scale rounds: a little bigger than a 5 can be a 5
        (5, "plus_grosse", 8, False),  # bigger than an 8 is at least 8
        (5, "plus_petite", 8, True),
        (5, "plus_petite", 5, True),
        (5, "plus_petite", 3, False),  # smaller than a 3 is at most 3
        (5, "comparable", 5, True),
        (5, "comparable", 3, True),  # one Fibonacci step
        (5, "comparable", 8, True),
        (5, "comparable", 2, False),  # two steps: not comparable
        (5, "comparable", 13, False),
        (21, "plus_grosse", 13, True),
        (1, "plus_petite", 2, True),
    ],
)
def test_consistent(points: int, relation: str, ref_points: int, ok: bool) -> None:
    assert consistent(points, relation, ref_points) is ok  # type: ignore[arg-type]


def test_off_scale_points_are_refused() -> None:
    with pytest.raises(ValueError, match="Fibonacci"):
        consistent(4, "comparable", 5)


def test_a_split_is_suggested_above_13_only() -> None:
    assert SPLIT_ABOVE == 13
    assert [p for p in FIBONACCI if split_suggested(p)] == [21]
