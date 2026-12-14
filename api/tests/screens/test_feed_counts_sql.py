"""`/feed/counts` counts what `/feed` totals: the view and facet counts (`tally_query`) against the page's own
`count_query`, run on the same rows. Offline: an in-memory SQLite database with the columns the conditions
read.
"""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Connection, create_engine, insert, text

from app.db.models import Account, Evidence, Feedback, FeedbackNeed, FeedbackSeen
from app.domain.vocabulary import ANALYSIS_STATES
from app.screens.feed import (
    FEED_VIEWS,
    FeedFilters,
    count_query,
    facet_cases,
    tally_query,
    view_cases,
    without,
)

AT = datetime(2026, 12, 4, tzinfo=UTC)
ME = "local"

TABLES = (
    "CREATE TABLE account (id VARCHAR(16) PRIMARY KEY, segment VARCHAR(16))",
    "CREATE TABLE feedback (id INTEGER PRIMARY KEY, channel VARCHAR(16), kind VARCHAR(16),"
    " account_id VARCHAR(16),"
    " received_at TIMESTAMP, suspicious_instruction BOOLEAN, processed_at TIMESTAMP, excluded_at TIMESTAMP)",
    "CREATE TABLE feedback_need (id INTEGER PRIMARY KEY, feedback_id INTEGER, kind VARCHAR(16),"
    " request_id INTEGER, later_at TIMESTAMP, excluded_at TIMESTAMP, resolution VARCHAR(16))",
    "CREATE TABLE feedback_seen (person VARCHAR(64), feedback_id INTEGER, seen_at TIMESTAMP)",
    "CREATE TABLE evidence (request_id INTEGER, feedback_id INTEGER, quote TEXT)",
)


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.begin() as c:
        for ddl in TABLES:
            c.execute(text(ddl))
        c.execute(
            insert(Account.__table__),
            [{"id": "ACC-01", "segment": "smb"}, {"id": "ACC-02", "segment": "mid"}],
        )  # type: ignore[arg-type]
        feedback = [
            # id, channel, kind, account, flagged, read, out
            (1, "email", None, "ACC-01", None, False, False),  # never read
            (2, "email", "bug", "ACC-01", False, True, False),  # a need to decide
            (3, "intake", "feature_request", "ACC-02", False, True, False),  # a need « plus tard »
            (4, "comment", "feature_request", None, False, True, False),  # placed: analysed, linked
            (5, "inapp", "bug", "ACC-02", True, True, False),  # flagged: analysed
            (6, "email", "question", "ACC-01", False, True, True),  # « hors analyse »
            (7, "intake", "bug", "ACC-02", False, True, False),  # mixed: a bug and a feature, both open
        ]
        c.execute(
            insert(Feedback.__table__),  # type: ignore[arg-type]
            [
                {
                    "id": i,
                    "channel": channel,
                    "kind": kind,
                    "account_id": account,
                    "received_at": AT,
                    "suspicious_instruction": flagged,
                    "processed_at": AT if read else None,
                    "excluded_at": AT if out else None,
                }
                for i, channel, kind, account, flagged, read, out in feedback
            ],
        )
        needs = [
            {"feedback_id": 2, "kind": "bug", "request_id": None, "later_at": None},
            {"feedback_id": 3, "kind": "feature", "request_id": None, "later_at": AT},
            {"feedback_id": 4, "kind": "feature", "request_id": 9, "later_at": None},
            {"feedback_id": 5, "kind": "bug", "request_id": None, "later_at": None},
            {"feedback_id": 7, "kind": "bug", "request_id": None, "later_at": None},
            {"feedback_id": 7, "kind": "feature", "request_id": None, "later_at": None},
        ]
        c.execute(insert(FeedbackNeed.__table__), needs)  # type: ignore[arg-type]
        c.execute(insert(Evidence.__table__), [{"request_id": 9, "feedback_id": 4, "quote": "q"}])  # type: ignore[arg-type]
        seen = [{"person": ME, "feedback_id": i, "seen_at": AT} for i in (2, 4)] + [
            {"person": "reviewer-b", "feedback_id": 1, "seen_at": AT}
        ]
        c.execute(insert(FeedbackSeen.__table__), seen)  # type: ignore[arg-type]
        yield c
    engine.dispose()


def total(db: Connection, filters: FeedFilters) -> int:
    return int(db.execute(count_query(filters)).scalar_one())


def tally(db: Connection, filters: FeedFilters, cases: dict[str, object]) -> dict[str, int]:
    row = db.execute(tally_query(filters, cases)).one()  # type: ignore[arg-type]
    return dict(zip(cases, (int(n) for n in row), strict=True))


@pytest.mark.parametrize("base", [FeedFilters(), FeedFilters(channels=("email", "intake"))])
def test_each_view_counts_what_the_page_totals_under_that_view(db: Connection, base: FeedFilters) -> None:
    counts = tally(db, base, view_cases(ME))
    for view in FEED_VIEWS:
        assert counts[view] == total(db, FeedFilters(**{**base.__dict__, "view": view, "reader": ME})), view


def test_the_views_on_known_rows(db: Connection) -> None:
    assert tally(db, FeedFilters(), view_cases(ME)) == {
        "to_read": 5,  # 2 and 4 opened by me; 1 by someone else only
        "unanalysed": 4,  # 1 never read, 2 and 7 to decide, 3 partial; 6 is « hors analyse »
        "analysed": 2,  # 4 placed, 5 flagged
        "flagged": 1,
        "all": 7,
    }


def test_facets_agree_with_their_filters_and_the_states_add_up(db: Connection) -> None:
    analysis = tally(
        db,
        without(FeedFilters(analysis=("pending",)), "analysis"),
        facet_cases("analysis", frozenset(), frozenset()),
    )
    assert analysis == {"unread": 1, "pending": 2, "partial": 1, "analysed": 2, "excluded": 1}
    assert sum(analysis.values()) == 7
    for state in ANALYSIS_STATES:
        assert analysis[state] == total(db, FeedFilters(analysis=(state,)))
    kinds = tally(db, FeedFilters(), facet_cases("kind", frozenset(), frozenset()))
    assert (kinds["bug"], kinds["feature_request"], kinds["mixed"]) == (3, 3, 1)  # 7 under both kinds
    assert kinds["mixed"] == total(db, FeedFilters(mixed=True))
    linked = tally(db, FeedFilters(), facet_cases("linked", frozenset(), frozenset()))
    assert linked == {"true": 1, "false": 6} and total(db, FeedFilters(linked=True)) == 1
    segments = tally(db, FeedFilters(), facet_cases("segment", frozenset(), frozenset()))
    assert segments == {"smb": 3, "mid": 3, "enterprise": 0}  # 4 has no account: in no segment
    assert total(db, FeedFilters(segments=("smb", "mid"))) == 6
    assert total(db, FeedFilters(seen=False, reader=ME)) == 5
