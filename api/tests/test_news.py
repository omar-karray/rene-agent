"""`domain/news.py` (TT.7): what changed since the last visit, on a fixed demo clock. Pure code, no reader."""

from datetime import UTC, datetime, timedelta

import pytest

from app.domain.news import (
    Arrival,
    BugFacts,
    LastRuns,
    RunStamp,
    ThemeFacts,
    arrivals,
    build_news,
    last_visit,
)

AT = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)
SINCE = AT - timedelta(days=7)
NO_RUNS = LastRuns(
    analysis=None,
    themes=0,
    requests=0,
    bugs=0,
    prioritize=None,
    ranked=0,
    stories={"draft": 0, "approved": 0, "pushed": 0, "rejected": 0},
)


def arrival(feedback: int, received_at: datetime, **fields: object) -> Arrival:
    values: dict[str, object] = {
        "feedback_id": feedback,
        "channel": "email",
        "account_id": f"ACC-{feedback % 3:02d}",
        "account_name": f"Compte {feedback % 3}",
        "segment": "mid",
        "received_at": received_at,
        "suspicious": False,
    } | fields
    return Arrival(**values)  # type: ignore[arg-type]


def test_the_last_visit_is_seven_days_before_the_demo_clock() -> None:
    assert last_visit(AT) == datetime(2026, 11, 27, 8, 0, tzinfo=UTC)


def test_the_window_is_half_open_from_the_last_visit_and_counts_later_items() -> None:
    items = [
        arrival(1, SINCE - timedelta(seconds=1)),  # before the visit: old
        arrival(2, SINCE),  # at the visit: new (the window starts there, included)
        arrival(3, AT - timedelta(hours=1)),
        arrival(4, AT + timedelta(days=2)),  # stamped after the demo clock (a live injection): new
    ]

    counted = arrivals(items, SINCE)

    assert counted.total == 3
    assert counted.feedback_ids == [4, 3, 2]  # newest first


def test_arrivals_count_every_channel_accounts_once_and_unattributed_apart() -> None:
    items = [
        arrival(1, AT, channel="intake", account_id="ACC-07", account_name="Atelier Sept"),
        arrival(2, AT, channel="intake", account_id="ACC-07", account_name="Atelier Sept"),
        arrival(3, AT, channel="comment", account_id="ACC-02", account_name="Deux"),
        arrival(4, AT, channel="email", account_id=None, account_name=None, segment=None),
        arrival(5, AT, channel="email", account_id="ACC-02", account_name="Deux", suspicious=True),
    ]

    counted = arrivals(items, SINCE)

    assert counted.by_channel == {"email": 2, "intake": 2, "comment": 1, "inapp": 0}
    assert counted.accounts == 2
    assert counted.unattributed == 1
    assert counted.flagged == 1
    # most feedback first, then the account id: ACC-02 and ACC-07 both have 2
    assert [(a.account_id, a.feedback) for a in counted.top_accounts] == [("ACC-02", 2), ("ACC-07", 2)]


def test_top_accounts_are_capped() -> None:
    items = [arrival(n, AT, account_id=f"ACC-{n:02d}", account_name=f"C{n}") for n in range(1, 9)]

    assert len(arrivals(items, SINCE).top_accounts) == 5


def theme(theme_id: int, dates: list[datetime], **fields: object) -> ThemeFacts:
    values: dict[str, object] = {
        "theme_id": theme_id,
        "label": f"Thème {theme_id}",
        "feature_request_id": None,
        "dates": tuple(dates),
        "recent": 0,
        "previous": 0,
        "spike": False,
    } | fields
    return ThemeFacts(**values)  # type: ignore[arg-type]


def bug(request: int, severity: str, dates: list[datetime], **fields: object) -> BugFacts:
    values: dict[str, object] = {
        "feature_request_id": request,
        "title": f"Bug {request}",
        "theme_id": None,
        "severity": severity,
        "accounts": 3,
        "report_dates": tuple(dates),
    } | fields
    return BugFacts(**values)  # type: ignore[arg-type]


def test_a_theme_is_new_when_its_first_feedback_falls_after_the_visit() -> None:
    themes = [
        theme(1, [SINCE + timedelta(days=1), AT]),  # born this week
        theme(2, [SINCE - timedelta(days=20), AT]),  # older theme, with one new feedback
        theme(3, [SINCE, SINCE + timedelta(hours=2), AT]),  # born exactly at the visit: new
    ]

    news = build_news([], themes, [], NO_RUNS, since=SINCE, at=AT)

    assert [(t.theme_id, t.size, t.new_feedback) for t in news.new_themes] == [(3, 3, 3), (1, 2, 2)]
    assert news.new_themes[0].first_feedback_at == SINCE


def test_spikes_are_the_rising_themes_on_the_demo_clock_largest_rise_first() -> None:
    themes = [
        theme(1, [AT], recent=9, previous=2, spike=True),
        theme(2, [AT], recent=12, previous=0, spike=True),
        theme(3, [AT], recent=1, previous=0, spike=False),
    ]

    news = build_news([], themes, [], NO_RUNS, since=SINCE, at=AT)

    assert [(s.theme_id, s.recent, s.previous) for s in news.spikes] == [(2, 12, 0), (1, 9, 2)]


def test_only_s1_and_s2_bugs_are_listed_in_triage_order_with_their_first_report() -> None:
    first = SINCE - timedelta(days=10)
    bugs = [
        bug(4, "S1", [first, SINCE + timedelta(days=1), AT]),
        bug(5, "S2", [SINCE + timedelta(days=2)]),  # first reported this week
        bug(6, "S3", [AT]),
    ]

    news = build_news([], [], bugs, NO_RUNS, since=SINCE, at=AT)

    assert [(b.feature_request_id, b.severity, b.new, b.new_reports) for b in news.bugs] == [
        (4, "S1", False, 2),
        (5, "S2", True, 1),
    ]
    assert news.bugs[0].first_report == first


def test_last_runs_are_passed_through_whole_never_windowed() -> None:
    """Run rows carry the database's real clock: a run finished long after the demo clock still counts."""
    runs = NO_RUNS.model_copy(
        update={
            "prioritize": RunStamp(run_id=46, finished_at=AT + timedelta(days=90)),
            "ranked": 20,
            "stories": {"draft": 1, "approved": 0, "pushed": 1, "rejected": 0},
        }
    )

    news = build_news([], [], [], runs, since=SINCE, at=AT)

    assert news.last_runs == runs
    assert (news.since, news.until) == (SINCE, AT)


def test_naive_datetimes_are_refused() -> None:
    with pytest.raises(ValueError, match="offset"):
        build_news([], [], [], NO_RUNS, since=datetime(2026, 11, 27), at=AT)
