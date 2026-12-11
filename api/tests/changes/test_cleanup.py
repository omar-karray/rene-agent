"""LT 5c, the guided cleanup's candidate finders (`app/changes/cleanup.py`): pure, deterministic, one
threshold."""

from datetime import UTC, datetime, timedelta

from app.changes.cleanup import (
    REVIEW_AFTER,
    AsideNeedFacts,
    Duplicate,
    OpenNeedFacts,
    RequestFacts,
    ThemeFacts,
    duplicates,
    homeless_needs,
    thin_requests,
    thin_themes,
    waiting_needs,
)
from app.domain.requests import DUPLICATE_SIMILARITY

NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)
REQUESTS = [
    RequestFacts(34, "feature", 3, [1.0, 0.0, 0.0]),
    RequestFacts(35, "feature", 1, [0.95, 0.31, 0.0]),  # cosine 0.95 to REQ-34
    RequestFacts(36, "bug", 2, [1.0, 0.0, 0.0]),  # same direction, other kind: never a duplicate
    RequestFacts(37, "feature", 1, [0.0, 0.0, 1.0]),
    RequestFacts(38, "feature", 2, None),  # no vector yet
]


def test_duplicates_are_pairs_of_one_kind_at_the_threshold_closest_first() -> None:
    found = duplicates(REQUESTS)
    assert [(d.absorbed, d.into) for d in found] == [(35, 34)]
    assert found[0].similarity >= DUPLICATE_SIMILARITY
    assert duplicates(list(reversed(REQUESTS))) == found  # the order of the rows changes nothing
    assert duplicates(REQUESTS, threshold=0.99) == []


def test_duplicates_order_by_similarity_then_ids() -> None:
    rows = [
        RequestFacts(1, "feature", 1, [1.0, 0.0]),
        RequestFacts(2, "feature", 1, [0.9, 0.436]),
        RequestFacts(3, "feature", 1, [1.0, 0.01]),
    ]
    assert [(d.into, d.absorbed) for d in duplicates(rows)] == [(1, 3), (2, 3), (1, 2)]
    assert all(isinstance(d, Duplicate) for d in duplicates(rows))


def test_thin_requests_and_themes() -> None:
    assert thin_requests(REQUESTS) == [35, 37]
    assert thin_themes([ThemeFacts(12, 3), ThemeFacts(13, 1), ThemeFacts(14, 0)]) == [14, 13]


def test_homeless_needs_are_close_to_no_request() -> None:
    needs = [
        OpenNeedFacts(5, [0.99, 0.1, 0.0]),  # fits REQ-34
        OpenNeedFacts(6, [0.0, 1.0, 0.0]),  # fits nothing
        OpenNeedFacts(7, None),  # not embedded yet: not judged
    ]
    assert homeless_needs(needs, REQUESTS) == [6]
    assert homeless_needs(needs, []) == [5, 6]


def test_waiting_needs_since_a_while_the_oldest_first() -> None:
    needs = [
        AsideNeedFacts(1, "later", NOW - REVIEW_AFTER),
        AsideNeedFacts(2, "excluded", NOW - timedelta(days=90)),
        AsideNeedFacts(3, "later", NOW - timedelta(days=2)),
    ]
    assert waiting_needs(needs, now=NOW) == [2, 1]
    assert waiting_needs(needs, now=NOW, after=timedelta(days=1)) == [2, 1, 3]
