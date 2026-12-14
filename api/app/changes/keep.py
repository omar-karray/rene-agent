"""What « Reset analysis » keeps of what the PO shaped (ADR-065), and what the reading leaves alone.

The PO's changes write six facts, one timestamp each, and nothing else does (`tests/changes/test_guard.py`):
`theme.po_kept_at`, `request.po_kept_at` (the PO renamed, merged into, moved or placed into it),
`feedback_need.excluded_at` (« Sans suite »), `feedback_need.later_at` (« Plus tard », rev 2),
`feedback.reading_frozen_at` (the reading is the PO's: every need operation sets it, so a need the PO worded,
split, merged or added survives) and `feedback.excluded_at` (« hors analyse », rev 2: the row is never
deleted by a reset, so only the reset that forgets the PO's decisions clears it).

One cascade, derived here rather than stored, so it always reads the rows as they are now:
- a kept theme keeps its requests;
- a kept request keeps its needs, and a need set aside, « sans suite » or « plus tard », is kept too (so it
  stays aside);
- a kept need freezes its feedback's reading: otherwise a reset of the readings would empty a kept request.

`kept` is the cascade in Python (the in-memory fakes and the tests read it); `kept_themes`, `kept_requests`,
`kept_need` and `frozen_feedback` are its SQL twins, read by the reset (`console/reset.py`) and the reading
(`analysis/reading/store.py`: reading again never replaces a frozen reading). `in_analysis` and
`need_in_analysis` keep a run off the feedback the PO took out (reading, grounding, requests stores). `clears`
says, for each name of `domain/reset.py`, which rows a reset that keeps the PO's work deletes or unlinks;
`forget` clears the six facts, for the reset that forgets them (the console's « Also forget the PO's
decisions »), after which the same statements clear everything, as before P6a.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, and_, false, not_, or_, select, true, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.db.models import (
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    Score,
    ScoreSource,
    Theme,
    feedback_theme,
)

# The six facts, by the name the reset dialog shows (`domain/reset.PO_DECISIONS`).
MARKS: dict[str, InstrumentedAttribute[object]] = {
    "PO-kept themes": Theme.po_kept_at,
    "PO-kept requests": CustomerRequest.po_kept_at,
    "not-a-request needs": FeedbackNeed.excluded_at,
    "later needs": FeedbackNeed.later_at,
    "frozen readings": Feedback.reading_frozen_at,
    "out-of-analysis feedback": Feedback.excluded_at,
}


# ── The cascade, pure ───────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Kept:
    themes: frozenset[int]
    requests: frozenset[int]
    needs: frozenset[int]
    feedback: frozenset[int]  # whose reading is frozen


@dataclass(frozen=True)
class NeedFacts:
    feedback_id: int
    request_id: int | None
    excluded: bool
    later: bool = False  # « plus tard » (rev 2)


def kept(
    kept_themes: Collection[int],
    requests: Mapping[int, tuple[bool, int | None]],
    needs: Mapping[int, NeedFacts],
    frozen: Collection[int] = (),
) -> Kept:
    """`requests`: id → (marked kept, its theme); `needs`: id → its facts; `frozen`: feedback whose reading
    the PO froze herself."""
    themes = frozenset(kept_themes)
    kept_requests = frozenset(
        i for i, (marked, theme) in requests.items() if marked or (theme is not None and theme in themes)
    )
    kept_needs = frozenset(
        i
        for i, n in needs.items()
        if n.excluded or n.later or (n.request_id is not None and n.request_id in kept_requests)
    )
    feedback = frozenset(frozen) | {needs[i].feedback_id for i in kept_needs}
    return Kept(themes, kept_requests, kept_needs, feedback)


# ── Its SQL twins ───────────────────────────────────────────────────────────────────────────────────


def kept_themes() -> Select[int]:
    return select(Theme.id).where(Theme.po_kept_at.is_not(None)).correlate(None)


def kept_requests() -> Select[int]:
    return (
        select(CustomerRequest.id)
        .where(or_(CustomerRequest.po_kept_at.is_not(None), CustomerRequest.theme_id.in_(kept_themes())))
        .correlate(None)
    )  # never the statement's own row: these subqueries read the whole table


def kept_need() -> ColumnElement[bool]:
    return or_(
        FeedbackNeed.excluded_at.is_not(None),
        FeedbackNeed.later_at.is_not(None),
        FeedbackNeed.request_id.in_(kept_requests()),
    )


def frozen_feedback() -> ColumnElement[bool]:
    """A feedback whose reading is the PO's: frozen by her, or holding a kept need."""
    return or_(
        Feedback.reading_frozen_at.is_not(None),
        Feedback.id.in_(select(FeedbackNeed.feedback_id).where(kept_need()).correlate(None)),
    )


def in_analysis() -> ColumnElement[bool]:
    """A feedback the PO left in the analysis (not « hors analyse »): the only feedback a run reads or
    grounds."""
    return Feedback.excluded_at.is_(None)


def need_in_analysis() -> ColumnElement[bool]:
    """A need whose feedback is in the analysis: the only needs a run places (no join: a subquery of its
    own)."""
    return FeedbackNeed.feedback_id.not_in(
        select(Feedback.id).where(Feedback.excluded_at.is_not(None)).correlate(None)
    )


def clears(name: str, *, keep: bool) -> ColumnElement[bool]:
    """The rows a reset clears under `name` (a name of `domain/reset.py`), all of them when it forgets the
    PO's decisions (`keep` False). Unknown names clear nothing."""
    if not keep:
        return true()
    conditions: dict[str, ColumnElement[bool]] = {
        # The agent's scores go; the PO's priority stays on a request she kept (TV.1 decision 15).
        "scores": not_(and_(Score.source == ScoreSource.PO, Score.request_id.in_(kept_requests()))),
        "stories": true(),  # René's drafts and his Plane items always go (`console/reset.py`)
        "evidence": Evidence.request_id.not_in(kept_requests()),
        "need links": FeedbackNeed.request_id.not_in(kept_requests()),
        "requests": CustomerRequest.id.not_in(kept_requests()),
        "theme links": feedback_theme.c.theme_id.not_in(kept_themes()),
        "themes": Theme.id.not_in(kept_themes()),
        "needs": not_(
            FeedbackNeed.feedback_id.in_(select(Feedback.id).where(frozen_feedback()).correlate(None))
        ),
        "readings": not_(frozen_feedback()),
    }
    return conditions.get(name, false())


def detached() -> ColumnElement[bool]:
    """A kept request whose theme is not kept: it stays, unthemed, and the next run themes it again."""
    return and_(
        CustomerRequest.id.in_(kept_requests()),
        CustomerRequest.theme_id.is_not(None),
        CustomerRequest.theme_id.not_in(kept_themes()),
    )


async def forget(session: AsyncSession) -> dict[str, int]:
    """Clears the six facts; returns how many rows held each."""
    cleared: dict[str, int] = {}
    for name, column in MARKS.items():
        result = await session.execute(
            update(column.class_).where(column.is_not(None)).values({column.key: None})
        )
        cleared[name] = result.rowcount  # type: ignore[attr-defined]
    return cleared


def counted(name: str) -> ColumnElement[bool]:
    """The rows each fact keeps, for the reset's preview: the cascade's, not only the marked rows."""
    return {
        "PO-kept themes": Theme.po_kept_at.is_not(None),
        "PO-kept requests": CustomerRequest.id.in_(kept_requests()),
        "not-a-request needs": FeedbackNeed.excluded_at.is_not(None),
        "later needs": FeedbackNeed.later_at.is_not(None),
        "frozen readings": frozen_feedback(),
        "out-of-analysis feedback": Feedback.excluded_at.is_not(None),
    }[name]
