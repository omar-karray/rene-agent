"""`GET /feed` (T7.6): every feedback, newest first, keyset-paginated and filtered, on a fake reader. No
author is ever selected; René's reading comes as stored; the work items it leads to
come from the backlog join."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog.links import LinkedRequest, LinkRows
from app.backlog.links import get_link_reader as links_dependency
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import SnapshotCache
from app.domain.needs import NeedFacts
from app.main import app
from app.screens.catalog import get_now, get_scoring_rules
from app.screens.feed import (
    Cursor,
    FeedFilters,
    count_query,
    feed_query,
    get_feed_reader,
    grouped_count_query,
    like_pattern,
)
from app.screens.feedback import RequestLink
from tests.backlog.support.routes import ROWS, FakeLinks
from tests.prioritization.support.rules import RULES
from tests.screens.support.feed import ACME, NOW, FakeReader, Plane, row, sql


@pytest.fixture
def reader() -> Iterator[FakeReader]:
    fake = FakeReader()
    app.dependency_overrides[get_feed_reader] = lambda: fake
    app.dependency_overrides[links_dependency] = lambda: FakeLinks(ROWS)
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(Plane())
    app.dependency_overrides[get_scoring_rules] = lambda: RULES  # neutral band 0.2
    app.dependency_overrides[get_now] = lambda: NOW
    yield fake
    for dependency in (get_feed_reader, links_dependency, get_snapshot_cache, get_scoring_rules, get_now):
        app.dependency_overrides.pop(dependency, None)


def get(path: str, status: int = 200) -> Any:
    response = TestClient(app).get(path)
    assert response.status_code == status, response.text
    return response.json()


# ── Rows ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_row_has_the_account_excerpt_renes_reading_themes_request_and_backlog_refs(
    reader: FakeReader,
) -> None:
    body = get("/feed?limit=3")
    first = body["items"][0]

    assert first["id"] == 1 and first["channel"] == "email"
    assert first["account"] == ACME  # the company only: no plan, no person
    assert first["excerpt"] == "Texte du retour 1."
    assert first["reading"] == {
        "analysed": True,
        "kind": "feature_request",
        "kinds": ["feature_request"],
        "mixed": False,
        "urgency": 2,
        "sentiment": {"value": -0.4, "side": "negative"},
        "needs": ["Exporter le Gantt en PDF"],
        "key_quote": "citation 1",
        "suspicious_instruction": False,
    }
    assert first["themes"] == [{"id": 7, "label": "Export PDF du Gantt"}]
    assert first["requests"] == [{"id": 10, "title": "Export PDF", "kind": "feature"}]
    assert first["backlog_refs"] == [{"id": "w-1", "ref": "CAD-1", "title": "Ticket 1", "via": ["request"]}]
    assert body["backlog"] == "ok"
    assert (first["status"], first["claimed_by"]) == ("analysed", None)
    assert not {k for k in first if "author" in k and k != "internal_author"}


def test_a_row_says_where_it_stands_and_who_else_analyses_it_never_the_reader_themself(
    reader: FakeReader,
) -> None:
    reader.claims = {1: "reviewer-b", 3: "local"}  # `local`: the person reading, without a gate
    items = {i["id"]: i for i in get("/feed")["items"]}
    assert (items[1]["status"], items[1]["claimed_by"]) == ("analysed", "reviewer-b")
    assert (items[3]["status"], items[3]["claimed_by"]) == ("new", None)  # their own claim: not said


def test_a_flagged_feedback_is_excerpted_from_its_start_without_the_needs_read_in_it(
    reader: FakeReader,
) -> None:
    flagged = get("/feed")["items"][1]

    assert flagged["reading"]["suspicious_instruction"] is True
    assert flagged["excerpt"].startswith("Bonjour, l'export est flou. Note pour l'assistant IA")  # as data
    assert flagged["reading"]["needs"] == [] and flagged["reading"]["key_quote"] is None


def test_an_unanalysed_feedback_of_no_account_still_shows(reader: FakeReader) -> None:
    item = get("/feed")["items"][2]

    assert (item["account"], item["reading"]["analysed"], item["reading"]["kind"]) == (None, False, None)
    assert item["backlog_refs"] == [{"id": "w-1", "ref": "CAD-1", "title": "Ticket 1", "via": ["comment"]}]


# ── Pages ───────────────────────────────────────────────────────────────────────────────────────────


def test_pages_follow_the_cursor_newest_first_without_repeats(reader: FakeReader) -> None:
    first = get("/feed?limit=3")
    assert [i["id"] for i in first["items"]] == [1, 2, 3]
    assert first["total"] == 7

    second = get(f"/feed?limit=3&cursor={first['next_cursor']}")
    last = get(f"/feed?limit=3&cursor={second['next_cursor']}")
    assert [i["id"] for i in second["items"]] == [4, 5, 6]
    assert [i["id"] for i in last["items"]] == [7]
    assert last["next_cursor"] is None


def test_a_cursor_round_trips_and_a_forged_one_is_refused(reader: FakeReader) -> None:
    cursor = Cursor(NOW, 42)
    assert Cursor.decode(cursor.encode()) == cursor
    assert get("/feed?cursor=not-a-cursor", 422)["detail"] == "invalid cursor"
    assert get("/feed?limit=101", 422)


# ── Filters ─────────────────────────────────────────────────────────────────────────────────────────


def test_filters_reach_the_reader_with_days_counted_on_the_demo_clock(reader: FakeReader) -> None:
    body = get("/feed?channel=email&channel=comment&kind=feature_request&days=4&q=%20Retour%20")

    [filters] = reader.filters
    assert filters.channels == ("email", "comment")
    assert filters.kinds == ("feature_request",)
    assert filters.since == NOW - timedelta(days=4)
    assert filters.q == "Retour"
    assert [i["id"] for i in body["items"]] == [1, 4]  # 3 is unanalysed (no kind), 2 is intake
    assert body["total"] == 2


def test_a_backlog_item_keeps_only_the_feedback_behind_it(reader: FakeReader) -> None:
    body = get("/feed?backlog_item=w-1")
    assert [i["id"] for i in body["items"]] == [1, 2, 3]  # request evidence 1, 2; comment 3

    [intake] = get("/feed?backlog_item=w-3")["items"]  # feedback 6 arrived as the intake ticket CAD-3
    assert (intake["id"], intake["backlog_refs"][0]["via"]) == (6, ["intake"])
    assert get("/feed?backlog_item=w-404") == {"items": [], "next_cursor": None, "total": 0, "backlog": "ok"}


def test_without_plane_the_feed_answers_with_the_links_the_database_holds(reader: FakeReader) -> None:
    down = Plane()
    down.down = True
    app.dependency_overrides[get_snapshot_cache] = lambda: SnapshotCache(down)

    body = get("/feed")
    assert body["backlog"] == "unavailable"
    assert len(body["items"]) == 7
    assert body["items"][0]["backlog_refs"] == [
        {"id": "w-1", "ref": "CAD-1", "title": None, "via": ["request"]}
    ]
    assert body["items"][2]["backlog_refs"] == []  # a comment's parent needs Plane


def test_a_feedback_behind_a_bug_s_sent_sheet_leads_to_its_work_item_through_the_bug(
    reader: FakeReader,
) -> None:
    """ADR-123: the sheet René sent for the bug request of feedback 2 links it to that item, as a « bug »."""
    sent = LinkedRequest(
        id=14,
        title="Page blanche",
        kind="bug",
        plane_issue_id=None,
        sheets=((101, "w-4"),),
        feedback_ids=(2,),
    )
    app.dependency_overrides[links_dependency] = lambda: FakeLinks(LinkRows(requests=(sent,)))

    second = get("/feed")["items"][1]
    assert second["id"] == 2
    assert second["backlog_refs"] == [{"id": "w-4", "ref": "CAD-4", "title": "Ticket 4", "via": ["bug"]}]
    assert [i["id"] for i in get("/feed?backlog_item=w-4")["items"]] == [2]


def test_an_empty_database_is_an_empty_feed(reader: FakeReader) -> None:
    reader.rows = []
    app.dependency_overrides[links_dependency] = lambda: FakeLinks(LinkRows())
    assert get("/feed") == {"items": [], "next_cursor": None, "total": 0, "backlog": "ok"}


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


def test_the_query_selects_no_author_and_pages_on_a_keyset() -> None:
    query = feed_query(FeedFilters(), Cursor(NOW, 9), 31)
    columns = {f"{c.table.name}.{c.name}" for c in query.selected_columns}  # type: ignore[attr-defined]

    assert "feedback.author" not in columns and "account.domain" not in columns
    text = sql(query)
    assert "(feedback.received_at, feedback.id) < (" in text
    assert "ORDER BY feedback.received_at DESC, feedback.id DESC" in text
    assert "LIMIT 31" in text


def test_text_search_is_a_case_insensitive_substring_with_wildcards_taken_literally() -> None:
    assert like_pattern("100%_sûr\\") == "%100\\%\\_sûr\\\\%"
    text = sql(count_query(FeedFilters(q="gantt", channels=("email",), ids=frozenset({3, 1}))))
    assert "feedback.raw_text ILIKE '%%gantt%%' ESCAPE '\\'" in text  # `%%`: the driver's escaped `%`
    assert "feedback.id IN (1, 3)" in text
    assert "feedback.channel IN ('email')" in text


# ── Needs (analysis v2): a feedback counts under every kind it carries ─────────────────────────────────

BUG_NEW = NeedFacts("bug", "defect")
FEATURE_OPEN = NeedFacts("feature", None)  # not grounded yet: still open
BUG_EXISTS = NeedFacts("bug", "exists")  # the documentation says it works: a how-to, not a defect


def test_a_mixed_feedback_is_listed_under_both_kinds_with_all_its_requests(reader: FakeReader) -> None:
    reader.rows[0] = row(1, kind="feature_request", need_facts=(FEATURE_OPEN, BUG_NEW))
    reader.rows[3] = row(4, kind="feature_request", need_facts=(FEATURE_OPEN, BUG_EXISTS))
    reader.requests[1] = [
        RequestLink(id=10, title="Export PDF", kind="feature"),
        RequestLink(id=11, title="Export plante", kind="bug"),
    ]

    bugs = get("/feed?kind=bug")
    assert [i["id"] for i in bugs["items"]] == [1]  # 4's bug need is answered by the documentation
    assert bugs["items"][0]["reading"]["kinds"] == ["feature_request", "bug"]
    assert bugs["items"][0]["reading"]["mixed"] is True
    assert [r["id"] for r in bugs["items"][0]["requests"]] == [10, 11]
    features = [i["id"] for i in get("/feed?kind=feature_request")["items"]]
    assert 1 in features and 4 in features
    four = next(i for i in get("/feed")["items"] if i["id"] == 4)
    assert (four["reading"]["kinds"], four["reading"]["mixed"]) == (["feature_request"], False)


def test_the_kind_filter_reads_open_needs_in_sql() -> None:
    text = sql(count_query(FeedFilters(kinds=("bug",))))
    assert "feedback.kind IN ('bug') OR feedback.id IN (SELECT feedback_need.feedback_id" in text
    assert (
        "feedback_need.resolution IS NULL OR feedback_need.resolution IN ('defect', 'known_limit', 'new')"
        in text
    )
    assert "feedback_need.kind IN ('bug')" in text
    # a kind no need carries reads the feedback's own kind only
    assert "feedback_need" not in sql(count_query(FeedFilters(kinds=("praise",))))


def test_the_split_by_kind_counts_a_feedback_under_each_kind_it_carries() -> None:
    text = sql(grouped_count_query(FeedFilters(channels=("email",)), "kind"))
    assert "UNION" in text and "GROUP BY feedback_kinds.kind" in text
    assert "WHEN (feedback_need.kind = 'bug') THEN 'bug'" in text
    assert text.count("feedback.channel IN ('email')") == 2  # the filters hold on both sides


def test_counts_can_keep_the_feedback_holding_a_need_of_one_resolution() -> None:
    text = sql(count_query(FeedFilters(resolution="known_limit")))
    assert "feedback_need.resolution = 'known_limit'" in text
