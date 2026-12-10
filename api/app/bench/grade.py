"""The PO's grade of an answer (ADR-120): 1 to 5, each with its emoji and its word, and the figures code
computes over them. Pure.

One scale, declared once here: the API serves it (`GET /console/bench/grades`) and the console draws its
picker from it, never declaring it again. The grade is the PO's meaning; code's checks are facts, beside it,
never merged (« code judges facts, the PO meaning »). A turn that was never answered (ADR-096: the provider
failed, a stop, the bench lost it) has nothing to grade: callers leave it out, so the figures are over the
answers the model really gave.
"""

from collections.abc import Iterable
from typing import Annotated

from pydantic import BaseModel, Field

GOOD = 4  # « OK » and above: the share the summary reports

GradeValue = Annotated[int, Field(ge=1, le=5, strict=True)]  # « 4 » or 4.0 is no grade


class Grade(BaseModel):
    value: int
    emoji: str
    label: str


GRADES: tuple[Grade, ...] = (
    Grade(value=1, emoji="😞", label="Wrong"),
    Grade(value=2, emoji="😕", label="Partial"),
    Grade(value=3, emoji="😐", label="OK, could do better"),
    Grade(value=4, emoji="🙂", label="OK"),
    Grade(value=5, emoji="🤩", label="Excellent"),
)


class GradeStats(BaseModel):
    """Grades over a group of answered turns: how many were graded, their mean, the count per grade (every
    grade listed, zeros included) and the share at `GOOD` or more. None where nothing was graded."""

    answered: int  # the turns the figures are over
    graded: int
    mean: float | None
    counts: dict[int, int]
    good_share: float | None


def grade_stats(grades: Iterable[int | None]) -> GradeStats:
    """`grades`: one per answered turn, None where the PO has not graded it yet."""
    seen = list(grades)
    given = [g for g in seen if g is not None]
    return GradeStats(
        answered=len(seen),
        graded=len(given),
        mean=round(sum(given) / len(given), 2) if given else None,
        counts={g.value: given.count(g.value) for g in GRADES},
        good_share=sum(g >= GOOD for g in given) / len(given) if given else None,
    )
