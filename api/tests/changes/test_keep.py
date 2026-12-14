"""What a reset keeps of the PO's work (ADR-065, `app/changes/keep.py`): the cascade, pure, and its SQL twins
as the reset and the analysis stores send them (compiled for Postgres, no database).

The cascade: a kept theme keeps its requests, a kept request its needs, a need set aside is kept (so it stays
set aside), and a kept need freezes its feedback's reading."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.analysis.grounding.store import SqlGroundingStore
from app.analysis.reading.store import SqlReadingStore
from app.analysis.requests.store import STILL_OPEN, SqlRequestStore
from app.changes.keep import (
    MARKS,
    NeedFacts,
    clears,
    counted,
    detached,
    frozen_feedback,
    kept,
    kept_requests,
)
from app.db.models import FeedbackNeed
from app.domain.reset import CLEARED_ALWAYS, PO_DECISIONS, READING


def sql(statement: Any) -> str:
    return " ".join(str(statement.compile(dialect=postgresql.dialect())).split())


# ── The cascade ─────────────────────────────────────────────────────────────────────────────────────


def test_a_kept_theme_keeps_its_requests_their_needs_and_their_readings() -> None:
    held = kept(
        kept_themes={12},
        requests={34: (False, 12), 35: (False, 13), 36: (True, None), 37: (False, None)},
        needs={
            1: NeedFacts(101, 34, False),
            2: NeedFacts(102, 35, False),
            3: NeedFacts(103, 36, False),
            4: NeedFacts(104, None, True),  # « Pas une demande »
            5: NeedFacts(105, None, False),  # open
            6: NeedFacts(101, 37, False),  # a second need of feedback 101, in a request not kept
        },
    )
    assert held.themes == {12}
    assert held.requests == {34, 36}  # by its theme, by her mark
    assert held.needs == {1, 3, 4}
    assert held.feedback == {101, 103, 104}  # a kept need's feedback: its whole reading stays


def test_a_feedback_she_froze_is_kept_without_a_kept_need() -> None:
    held = kept(set(), {34: (False, None)}, {1: NeedFacts(101, 34, False)}, frozen={109})
    assert (held.requests, held.needs, held.feedback) == (frozenset(), frozenset(), {109})


def test_a_need_waiting_later_is_kept_with_its_feedbacks_reading() -> None:
    """« Plus tard » (L4.6): the need stays aside after a reset, so its feedback's reading stays too."""
    held = kept(set(), {}, {5: NeedFacts(105, None, False, later=True), 6: NeedFacts(106, None, False)})
    assert (held.needs, held.feedback) == ({5}, {105})


def test_nothing_marked_keeps_nothing() -> None:
    held = kept(set(), {34: (False, 12)}, {1: NeedFacts(101, 34, False)})
    assert not (held.themes or held.requests or held.needs or held.feedback)


# ── Its SQL twins ───────────────────────────────────────────────────────────────────────────────────


def test_the_six_marks_are_the_resets_po_decisions() -> None:
    assert list(MARKS) == list(PO_DECISIONS)
    assert {f"{c.class_.__tablename__}.{c.key}" for c in MARKS.values()} == {
        "theme.po_kept_at",
        "request.po_kept_at",
        "feedback_need.excluded_at",
        "feedback_need.later_at",
        "feedback.reading_frozen_at",
        "feedback.excluded_at",
    }


def test_a_kept_request_is_marked_or_in_a_kept_theme_read_over_the_whole_table() -> None:
    text = sql(kept_requests())
    assert "request.po_kept_at IS NOT NULL" in text and "theme.po_kept_at IS NOT NULL" in text
    # `correlate(None)`: inside a DELETE FROM request, the subquery still reads every row
    assert text.startswith("SELECT request.id FROM request WHERE")


@pytest.mark.parametrize("name", [*CLEARED_ALWAYS, *READING])
def test_a_reset_that_forgets_clears_every_row(name: str) -> None:
    assert sql(clears(name, keep=False)) == "true"


def test_a_reset_that_keeps_spares_the_pos_rows() -> None:
    assert "request.id NOT IN" in sql(clears("requests", keep=True))
    assert "theme.id NOT IN" in sql(clears("themes", keep=True))
    assert "feedback_theme.theme_id NOT IN" in sql(clears("theme links", keep=True))
    assert "feedback_need.request_id NOT IN" in sql(clears("need links", keep=True))
    assert "evidence.request_id NOT IN" in sql(clears("evidence", keep=True))
    scores = sql(clears("scores", keep=True))
    assert "score.source" in scores and "NOT" in scores  # the PO's priority on a kept request stays
    assert sql(clears("stories", keep=True)) == "true"  # René's drafts always go
    assert "feedback_need.excluded_at IS NOT NULL" in sql(clears("needs", keep=True))
    readings = sql(clears("readings", keep=True))
    assert "feedback.reading_frozen_at IS NOT NULL" in readings and "feedback_need.excluded_at" in readings
    assert sql(clears("an unknown name", keep=True)) == "false"


def test_a_kept_request_in_a_theme_not_kept_is_detached() -> None:
    text = sql(detached())
    assert "request.theme_id IS NOT NULL" in text and "request.theme_id NOT IN" in text


def test_the_preview_counts_the_cascade_not_only_the_marks() -> None:
    assert "theme.po_kept_at" in sql(counted("PO-kept requests"))
    assert "feedback_need" in sql(counted("frozen readings"))


# ── The analysis honours them ───────────────────────────────────────────────────────────────────────


class Result:
    """No row, whichever way the store reads it."""

    def tuples(self) -> "Result":
        return self

    def all(self) -> list[Any]:
        return []

    def __iter__(self) -> Any:
        return iter([])


class Session:
    def __init__(self) -> None:
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> Result:
        self.statements.append(sql(statement))
        return Result()


def sessions(session: Session) -> Any:
    @asynccontextmanager
    async def open_session() -> AsyncIterator[Session]:
        yield session

    return open_session


def test_open_needs_skip_the_needs_set_aside() -> None:
    session = Session()
    asyncio.run(SqlRequestStore(sessions(session)).open_needs())
    assert "feedback_need.excluded_at IS NULL" in session.statements[0]


@pytest.mark.parametrize("again", [False, True])
def test_reading_never_returns_a_frozen_feedback(again: bool) -> None:
    session = Session()
    asyncio.run(SqlReadingStore(sessions(session)).unread([101], again=again))
    assert "feedback.reading_frozen_at IS NOT NULL" in session.statements[0]
    assert "NOT (" in session.statements[0]


def test_grounding_again_never_touches_a_frozen_feedback() -> None:
    session = Session()
    asyncio.run(SqlGroundingStore(sessions(session)).ungrounded([101], again=True))
    assert "feedback.reading_frozen_at IS NOT NULL" in session.statements[0]
    first = Session()
    asyncio.run(SqlGroundingStore(sessions(first)).ungrounded([101]))
    assert "reading_frozen_at" not in first.statements[0]  # a first grounding has nothing of hers to spare


OUT = "feedback.excluded_at IS NULL"  # « hors analyse »: the batch never picks the feedback nor its needs


@pytest.mark.parametrize("again", [False, True])
def test_reading_never_returns_a_feedback_out_of_the_analysis(again: bool) -> None:
    session = Session()
    asyncio.run(SqlReadingStore(sessions(session)).unread([101], again=again))
    asyncio.run(SqlReadingStore(sessions(session)).unread())
    assert all(OUT in statement for statement in session.statements)


@pytest.mark.parametrize(("ids", "again"), [((), False), ([101], False), ([101], True)])
def test_grounding_never_touches_a_feedback_out_of_the_analysis(ids: list[int], again: bool) -> None:
    session = Session()
    asyncio.run(SqlGroundingStore(sessions(session)).ungrounded(ids, again=again))
    assert OUT in session.statements[0]


@pytest.mark.parametrize("include_later", [False, True])
def test_open_needs_skip_the_needs_of_a_feedback_out_of_the_analysis(include_later: bool) -> None:
    session = Session()
    asyncio.run(SqlRequestStore(sessions(session)).open_needs(include_later=include_later))
    assert "feedback.excluded_at IS NOT NULL" in session.statements[0]
    assert ("feedback_need.later_at IS NULL" in session.statements[0]) is not include_later


def test_a_need_whose_feedback_went_out_mid_run_is_not_placed() -> None:
    """The save re-checks the needs it was given (`STILL_OPEN`): the PO may take the feedback out
    meanwhile."""
    text = sql(select(FeedbackNeed.id).where(*STILL_OPEN))
    assert "feedback_need.feedback_id NOT IN (SELECT feedback.id" in text
    assert "feedback.excluded_at IS NOT NULL" in text


def test_frozen_feedback_reads_her_freeze_and_her_kept_needs() -> None:
    text = sql(frozen_feedback())
    assert "feedback.reading_frozen_at IS NOT NULL" in text and "feedback_need.request_id IN" in text
