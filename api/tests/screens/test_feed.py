"""`GET /feed` (T7.6): every feedback, newest first, keyset-paginated and filtered, on a fake reader. No
author is ever selected; René's reading comes as stored; the work items it leads to
come from the backlog join."""

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.backlog.links import LinkedRequest, LinkRows
from app.backlog.links import get_link_reader as links_dependency
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import SnapshotCache
from app.domain.needs import NeedFacts
from app.main import app
from app.prioritization.rules.triage import TriageRules
from app.screens.catalog import get_now, get_scoring_rules
from app.screens.feed import (
    Cursor,
    FeedFilters,
    Membership,
    count_query,
    feed_query,
    get_feed_reader,
    get_s1_feedback,
    grouped_count_query,
    like_pattern,
)
from app.screens.feedback import RequestLink
from app.screens.seen import get_seen_marks
from app.screens.triage import build_triage, feedback_behind
from tests.backlog.support.routes import ROWS, FakeLinks
from tests.prioritization.support.rules import RULES
from tests.screens.support.feed import (
    ACME,
    EXPORT_PDF,
    INJECTED,
    NOW,
    FakeReader,
    FakeSeenMarks,
    Plane,
    need,
    row,
    sql,
)
from tests.screens.support.triage import FakeReader as TriageFake


@pytest.fixture
def marks() -> FakeSeenMarks:
    return FakeSeenMarks()


async def behind_s1(at: datetime) -> frozenset[int]:
    """`/triage`'s reading on its fake: bug request 2 is S1 (reports 11 to 15), 4 is S2."""
    views = build_triage(
        await TRIAGE.bugs(), await TRIAGE.reports(), TriageRules(blocking_accounts=2, large_accounts=5), at
    )
    return feedback_behind(views, "S1")


TRIAGE = TriageFake()


@pytest.fixture
def reader(marks: FakeSeenMarks) -> Iterator[FakeReader]:
    fake = FakeReader()
    s1 = behind_s1
    overrides: dict[Any, Any] = {
        get_feed_reader: lambda: fake,
        links_dependency: lambda: FakeLinks(ROWS),
        get_snapshot_cache: lambda: SnapshotCache(Plane()),
        get_scoring_rules: lambda: RULES,  # neutral band 0.2
        get_now: lambda: NOW,
        get_seen_marks: lambda: marks,
        get_s1_feedback: lambda: s1,
    }
    app.dependency_overrides.update(overrides)
    yield fake
    for dependency in overrides:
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
        "needs": [
            {
                "position": 0,
                "statement": "Exporter le Gantt en PDF",
                "statement_by": None,  # the analysis's own sentence
                "state": "placed",
                "resolution": None,
                "request": {"id": 10, "title": "Export PDF", "kind": "feature"},
            }
        ],
        "key_quote": "citation 1",
        "suspicious_instruction": False,
    }
    assert first["themes"] == [{"id": 7, "label": "Export PDF du Gantt"}]
    assert first["requests"] == [{"id": 10, "title": "Export PDF", "kind": "feature"}]
    assert first["backlog_refs"] == [{"id": "w-1", "ref": "CAD-1", "title": "Ticket 1", "via": ["request"]}]
    assert body["backlog"] == "ok"
    assert (first["status"], first["claimed_by"], first["seen"]) == ("analysed", None, False)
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


def test_each_need_says_where_it_stands_in_reading_order_by_the_guided_analysis_rule(
    reader: FakeReader,
) -> None:
    gantt = RequestLink(id=12, title="Dépendances Gantt", kind="feature")
    reader.rows[0] = row(
        1,
        needs=(
            need(3, "Masquer les week-ends", resolution="exists"),  # the documentation answers it
            need(1, "Relancer par SMS", later=True),
            need(0, "Lier les tâches du Gantt", request=gantt),
            need(2, "Exporter en Excel"),
            need(4, "Changer le logo", excluded=True),
        ),
    )

    needs = get("/feed")["items"][0]["reading"]["needs"]

    assert [(n["position"], n["state"]) for n in needs] == [
        (0, "placed"),
        (1, "later"),
        (2, "open"),
        (3, "open"),
        (4, "excluded"),
    ]
    assert needs[0]["request"] == {"id": 12, "title": "Dépendances Gantt", "kind": "feature"}
    assert [n["request"] for n in needs[1:]] == [None] * 4
    assert (needs[3]["statement"], needs[3]["resolution"]) == ("Masquer les week-ends", "exists")


def test_a_flagged_feedback_holding_a_placed_need_still_shows_none(reader: FakeReader) -> None:
    reader.rows[1] = row(2, suspicious=True, text=INJECTED, needs=(need(0, "Export", request=EXPORT_PDF),))
    flagged = next(i for i in get("/feed")["items"] if i["id"] == 2)
    assert flagged["reading"]["needs"] == []  # rule 11: its words were kept out; its requests stay listed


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
    empty = {"items": [], "next_cursor": None, "total": 0, "backlog": "ok", "now": "2026-12-04T08:00:00Z"}
    assert get("/feed?backlog_item=w-404") == empty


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
    assert get("/feed") == {
        "items": [],
        "next_cursor": None,
        "total": 0,
        "backlog": "ok",
        "now": "2026-12-04T08:00:00Z",
    }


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


# ── Flux as the PO's inbox: the « ouvert » mark, the demo clock, the filters, the counts ──────────────


def put_seen(body: dict[str, Any], status: int = 204) -> None:
    response = TestClient(app).put("/feed/seen", json=body)
    assert response.status_code == status, response.text


def test_a_row_says_whether_the_acting_person_opened_it_and_the_page_says_the_demo_clock(
    reader: FakeReader, marks: FakeSeenMarks
) -> None:
    put_seen({"ids": [1, 3, 404], "seen": True})  # 404: no such feedback, ignored
    assert marks.rows == {("local", 1): NOW, ("local", 3): NOW}  # the project's clock (rule 13)
    marks.rows[("reviewer-b", 2)] = NOW  # another person's mark is theirs alone

    body = get("/feed")
    assert body["now"] == "2026-12-04T08:00:00Z"
    assert {i["id"]: i["seen"] for i in body["items"]} == {
        1: True,
        2: False,
        3: True,
        4: False,
        5: False,
        6: False,
        7: False,
    }

    put_seen({"ids": [3], "seen": False})  # « Marquer comme non lu »
    put_seen({"ids": [3], "seen": False})  # twice: still nothing
    assert [i["id"] for i in get("/feed")["items"] if i["seen"]] == [1]


@pytest.mark.parametrize(
    "body",
    [
        {"ids": [], "seen": True},
        {"ids": list(range(1, 102)), "seen": True},
        {"ids": [0], "seen": True},
        {"ids": [1]},
    ],
)
def test_the_seen_mark_takes_one_to_a_hundred_feedback_ids_and_a_flag(
    reader: FakeReader, body: dict[str, Any]
) -> None:
    put_seen(body, 422)


def test_the_inbox_filters_reach_the_reader_with_code_s_id_sets(reader: FakeReader) -> None:
    get(
        "/feed?view=to_read&analysis=pending&analysis=partial&kind=bug&kind=mixed&segment=smb&segment=mid"
        "&theme=3&account=ACC-01&flagged=true&seen=false&linked=true&in_plane=false&s1=true"
    )
    [f] = reader.filters
    assert (f.view, f.reader, f.seen) == ("to_read", "local", False)
    assert (f.analysis, f.kinds, f.mixed, f.segments) == (
        ("pending", "partial"),
        ("bug",),
        True,
        ("smb", "mid"),
    )
    assert (f.theme_id, f.account_id, f.flagged, f.linked) == (3, "ACC-01", True, True)
    assert f.in_plane == Membership(frozenset({1, 2, 3, 4, 6}), member=False)  # those ROWS lead to items
    assert f.s1 == Membership(frozenset({11, 12, 13, 14, 15}), member=True)  # bug request 2's reports


def test_without_the_s1_filter_no_triage_is_read(reader: FakeReader) -> None:
    async def never(at: datetime) -> frozenset[int]:
        raise AssertionError("the triage was read")

    app.dependency_overrides[get_s1_feedback] = lambda: never
    get("/feed?in_plane=true")
    [f] = reader.filters
    assert f.s1 is None and f.in_plane is not None and f.in_plane.member


def test_an_unknown_view_or_state_is_refused(reader: FakeReader) -> None:
    get("/feed?view=unread", 422)
    get("/feed?analysis=new", 422)  # the inbox splits `new`: `unread` or `pending`
    get("/feed?kind=other", 422)


def test_counts_leave_the_view_out_and_count_each_facet_without_its_own_filter(reader: FakeReader) -> None:
    body = get(
        "/feed/counts?view=analysed&channel=email&kind=bug&analysis=unread&linked=true&in_plane=true&s1=true"
    )

    filters = {keys[0]: f for f, keys in reader.tallies}  # each tally by its first case's key
    assert set(body["views"]) == {"to_read", "unanalysed", "analysed", "flagged", "all"}
    views = filters["to_read"]
    assert views.view is None and views.channels == ("email",) and views.analysis == ("unread",)
    assert filters["email"].channels == () and filters["email"].kinds == ("bug",)  # the channel facet
    assert filters["bug"].kinds == () and filters["bug"].channels == ("email",)  # the kind facet
    assert filters["unread"].analysis == () and filters["unread"].linked is True  # the analysis facet

    facets = body["facets"]
    assert list(facets["channel"]) == ["email", "intake", "comment", "inapp"]
    assert list(facets["kind"]) == [
        "bug",
        "feature_request",
        "ux",
        "question",
        "praise",
        "churn_risk",
        "mixed",
    ]
    assert list(facets["segment"]) == ["smb", "mid", "enterprise"]
    assert list(facets["analysis"]) == ["unread", "pending", "partial", "analysed", "excluded"]
    assert set(facets["linked"]) == set(facets["in_plane"]) == {"true", "false"}
    assert isinstance(facets["s1"], int)
    assert len(reader.tallies) == 1 + 7  # the views, then one statement per facet


def test_the_inbox_conditions_in_sql() -> None:
    text = sql(count_query(FeedFilters(view="to_read", reader="local", flagged=True, linked=False)))
    assert "feedback.id NOT IN (SELECT feedback_seen.feedback_id" in text
    assert "feedback_seen.person = 'local'" in text
    assert "feedback.suspicious_instruction IS true" in text
    assert "feedback.id NOT IN (SELECT evidence.feedback_id" in text
    mixed = sql(count_query(FeedFilters(kinds=("bug",), mixed=True)))
    assert "feedback.kind IN ('bug') OR feedback.id IN" in mixed and "feedback_need.kind = 'feature'" in mixed
    segments = sql(count_query(FeedFilters(segments=("smb", "mid"))))
    assert "account.segment IN ('smb', 'mid')" in segments
    plane = sql(count_query(FeedFilters(in_plane=Membership(frozenset({2, 1}), member=True))))
    assert "feedback.id IN (1, 2)" in plane
