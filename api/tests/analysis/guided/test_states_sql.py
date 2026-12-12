"""`facts.analysis_condition` is `states.analysis_state` in SQL: both run on the same rows and must agree.

Offline: an in-memory SQLite database holding only the columns the condition reads (`make test` has no
Postgres). The condition is plain SQL (IS NULL, IN, a subquery), the same on both engines.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Connection, create_engine, insert, select, text

from app.analysis.guided.facts import analysis_condition
from app.analysis.guided.states import FeedbackFacts, NeedFacts, analysis_state
from app.db.models import Feedback, FeedbackNeed
from app.domain.vocabulary import ANALYSIS_STATES, Resolution

AT = datetime(2026, 12, 4, tzinfo=UTC)


def need(
    *,
    placed: bool = False,
    later: bool = False,
    excluded: bool = False,
    resolution: Resolution | None = None,
) -> NeedFacts:
    return NeedFacts(1 if placed else None, later, excluded, resolution)


# Every row of the module's table in states.py, and its edges: flagged, answered by the documentation, mixed.
CASES: dict[str, tuple[FeedbackFacts, bool]] = {  # name → (facts, flagged)
    "never read": (FeedbackFacts(1, read=False), False),
    "never read, taken out": (FeedbackFacts(2, read=False, excluded=True), False),
    "read, a need undecided": (FeedbackFacts(3, read=True, needs=(need(), need(placed=True))), False),
    "read, one later": (FeedbackFacts(4, read=True, needs=(need(later=True), need(placed=True))), False),
    "read, one later one undecided": (FeedbackFacts(5, read=True, needs=(need(later=True), need())), False),
    "read, all decided": (FeedbackFacts(6, read=True, needs=(need(placed=True), need(excluded=True))), False),
    "read, all sans suite": (FeedbackFacts(7, read=True, needs=(need(excluded=True),)), False),
    "read, nothing to decide": (FeedbackFacts(8, read=True), False),
    "read, answered by the docs": (FeedbackFacts(9, read=True, needs=(need(resolution="exists"),)), False),
    "read, a defect undecided": (FeedbackFacts(10, read=True, needs=(need(resolution="defect"),)), False),
    "read, later and shipped": (
        FeedbackFacts(11, read=True, needs=(need(later=True, resolution="shipped"),)),
        False,
    ),
    "read, flagged, undecided": (FeedbackFacts(12, read=True, needs=(need(),)), True),
    "read, taken out, undecided": (FeedbackFacts(13, read=True, excluded=True, needs=(need(),)), False),
    "never read, flagged": (FeedbackFacts(14, read=False), True),
}


def flagged_facts(facts: FeedbackFacts, flagged: bool) -> FeedbackFacts:
    """A need carries its feedback's flag (`facts.need_facts_query` reads it from the feedback)."""
    needs = tuple(NeedFacts(n.request_id, n.later, n.excluded, n.resolution, flagged) for n in facts.needs)
    return FeedbackFacts(facts.id, read=facts.read, excluded=facts.excluded, needs=needs)


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE feedback (id INTEGER PRIMARY KEY, processed_at TIMESTAMP,"
                " excluded_at TIMESTAMP,"
                " suspicious_instruction BOOLEAN)"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE feedback_need (id INTEGER PRIMARY KEY, feedback_id INTEGER, request_id INTEGER,"
                " later_at TIMESTAMP, excluded_at TIMESTAMP, resolution VARCHAR(16))"
            )
        )
        for facts, flagged in CASES.values():
            connection.execute(
                insert(Feedback.__table__).values(  # type: ignore[arg-type]
                    id=facts.id,
                    processed_at=AT if facts.read else None,
                    excluded_at=AT if facts.excluded else None,
                    suspicious_instruction=flagged if facts.read else None,  # NULL while unread
                )
            )
            for n in facts.needs:
                connection.execute(
                    insert(FeedbackNeed.__table__).values(  # type: ignore[arg-type]
                        feedback_id=facts.id,
                        request_id=n.request_id,
                        later_at=AT if n.later else None,
                        excluded_at=AT if n.excluded else None,
                        resolution=n.resolution,
                    )
                )
        yield connection
    engine.dispose()


def test_the_sql_condition_selects_what_the_pure_function_says_row_for_row(db: Connection) -> None:
    by_python = {
        state: sorted(
            f.id for f, flagged in CASES.values() if analysis_state(flagged_facts(f, flagged)) == state
        )
        for state in ANALYSIS_STATES
    }
    by_sql = {
        state: sorted(db.execute(select(Feedback.id).where(analysis_condition(state))).scalars())
        for state in ANALYSIS_STATES
    }
    assert by_sql == by_python
    assert all(by_python.values())  # every state is reached by some row: the fixtures cover the table


def test_each_feedback_is_in_exactly_one_state(db: Connection) -> None:
    seen = [
        i
        for state in ANALYSIS_STATES
        for i in db.execute(select(Feedback.id).where(analysis_condition(state))).scalars()
    ]
    assert sorted(seen) == sorted(f.id for f, _ in CASES.values())


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("never read", "unread"),
        ("read, a need undecided", "pending"),
        (
            "read, one later one undecided",
            "pending",
        ),  # something was never decided: the next « analyse » takes it
        ("read, one later", "partial"),
        ("read, all sans suite", "analysed"),
        ("read, answered by the docs", "analysed"),
        ("read, flagged, undecided", "analysed"),  # a flagged need asks for no decision (rule 11)
        ("read, taken out, undecided", "excluded"),  # « hors analyse » wins
    ],
)
def test_the_inbox_states_split_new_in_unread_and_pending(name: str, expected: str) -> None:
    facts, flagged = CASES[name]
    assert analysis_state(flagged_facts(facts, flagged)) == expected
