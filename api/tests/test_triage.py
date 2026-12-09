"""Bug triage (TT.4, signal #9, ADR-042): a bug request's severity from its reports, in code (hard rule 1)."""

from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.prioritization.rules.triage import Report, TriageRules, sort_key, triage
from app.seed import load
from app.seed.scenario import default_seed_dir
from app.seed.world import load_world

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 12, 4, 9, 0, tzinfo=PARIS)  # DEMO_NOW
RULES = TriageRules(blocking_accounts=2, large_accounts=5)


def report(feedback: int, account: str | None, **fields: Any) -> Report:
    values: dict[str, Any] = {
        "feedback_id": feedback,
        "kind": "bug",
        "account_id": account,
        "segment": None if account is None else "smb",
        "urgency": 2,
        "received_at": NOW - timedelta(days=20),
        "suspicious": False,
    }
    return Report(**(values | fields))


def accounts(n: int, *, urgent: int = 0, start: int = 1) -> list[Report]:
    """One report from each of `n` accounts, the first `urgent` of them at urgency 3."""
    return [report(start + i, f"ACC-{start + i:02d}", urgency=3 if i < urgent else 2) for i in range(n)]


# ── Levels ──────────────────────────────────────────────────────────────────────────────────────────


def test_blocking_and_large_is_s1() -> None:
    t = triage(accounts(5, urgent=2), RULES, NOW)
    assert (t.severity, t.blocking, t.large) == ("S1", True, True)


def test_one_criterion_is_s2_and_none_is_s3() -> None:
    assert triage(accounts(3, urgent=2), RULES, NOW).severity == "S2"  # blocking, 3 accounts
    assert triage(accounts(5), RULES, NOW).severity == "S2"  # large, nothing urgent
    assert triage(accounts(4, urgent=1), RULES, NOW).severity == "S3"


def test_the_thresholds_are_inclusive() -> None:
    assert not triage(accounts(4, urgent=1), RULES, NOW).blocking
    assert triage(accounts(4, urgent=2), RULES, NOW).blocking
    assert not triage(accounts(4), RULES, NOW).large
    assert triage(accounts(5), RULES, NOW).large


def test_blocking_counts_accounts_not_reports() -> None:
    """One loud account is not a blocking bug: three urgent reports from ACC-01 count once."""
    loud = [report(n, "ACC-01", urgency=3) for n in range(1, 4)]
    t = triage(loud, RULES, NOW)
    assert (t.blocking, t.blocking_accounts, t.account_count) == (False, ("ACC-01",), 1)


def test_one_enterprise_account_makes_it_large() -> None:
    t = triage([report(1, "ACC-01", segment="enterprise"), report(2, "ACC-02")], RULES, NOW)
    assert t.large and t.accounts == {"enterprise": 1, "smb": 1}


def test_recency_never_changes_the_level() -> None:
    """Silence is not lower severity (ADR-042): an old bug keeps its level, its dates say how old it is."""
    old = accounts(3, urgent=2)
    older = [Report(**(vars(r) | {"received_at": NOW - timedelta(days=90)})) for r in old]
    assert triage(old, RULES, NOW).severity == triage(older, RULES, NOW).severity == "S2"


# ── What counts ─────────────────────────────────────────────────────────────────────────────────────


def test_only_unflagged_bug_reports_count() -> None:
    reports = [
        *accounts(1, urgent=1),
        report(2, "ACC-02", urgency=3, suspicious=True),  # signal #7: set aside, listed
        report(3, "ACC-03", urgency=3, kind="ux"),  # a bug request is a majority of bugs, not only bugs
        report(4, "ACC-04", urgency=3, kind=None),
    ]
    t = triage(reports, RULES, NOW)
    assert (t.counted, t.suspicious, t.blocking, t.account_count) == ((1,), (2,), False, 1)


def test_a_report_of_no_account_counts_as_a_report_not_an_account() -> None:
    t = triage([*accounts(1, urgent=1), report(2, None, urgency=3)], RULES, NOW)
    assert (t.counted, t.account_count, t.blocking, t.accounts) == ((1, 2), 1, False, {"smb": 1})


def test_a_missing_urgency_is_not_blocking() -> None:
    t = triage([report(1, "ACC-01", urgency=None), *accounts(1, urgent=1, start=2)], RULES, NOW)
    assert t.blocking_accounts == ("ACC-02",)


def test_dates_and_trend_follow_the_counted_reports() -> None:
    reports = [
        report(1, "ACC-01", received_at=NOW - timedelta(days=14)),  # the window's first instant: recent
        report(2, "ACC-02", received_at=NOW - timedelta(days=14, seconds=1)),
        report(3, "ACC-03", received_at=NOW + timedelta(hours=2)),  # a live injection, after DEMO_NOW
        report(4, "ACC-04", received_at=NOW - timedelta(days=60), suspicious=True),
    ]
    t = triage(reports, RULES, NOW)
    assert (t.first, t.last) == (NOW - timedelta(days=14, seconds=1), NOW + timedelta(hours=2))
    assert (t.trend.recent, t.trend.previous) == (2, 1)


def test_nothing_to_count_is_s3_with_no_dates() -> None:
    t = triage([report(1, "ACC-01", urgency=3, suspicious=True)], RULES, NOW)
    assert (t.severity, t.counted, t.first, t.last) == ("S3", (), None, None)


def test_sorted_by_severity_then_accounts_then_id() -> None:
    s1 = triage(accounts(5, urgent=2), RULES, NOW)
    s2_wide = triage(accounts(4, urgent=2), RULES, NOW)
    s2_narrow = triage(accounts(3, urgent=2), RULES, NOW)
    s3 = triage(accounts(1), RULES, NOW)
    found = [(9, s3), (7, s2_narrow), (8, s2_narrow), (4, s2_wide), (5, s1)]
    assert [i for i, t in sorted(found, key=lambda p: sort_key(p[0], p[1]))] == [5, 4, 7, 8, 9]


def test_rules_need_positive_thresholds() -> None:
    with pytest.raises(ValidationError):
        TriageRules(blocking_accounts=0, large_accounts=5)
    with pytest.raises(ValidationError):
        TriageRules(blocking_accounts=2, large_accounts=5, bug_request_min_accounts=0)


def test_the_po_s_file_sets_when_a_theme_s_bug_reports_make_a_bug_request() -> None:
    """TU.8: `strategy.yaml` `triage.bug_request_min_accounts`, two accounts, also the code's default."""
    rules = load_world(default_seed_dir() / "world").strategy.triage
    assert (
        rules.bug_request_min_accounts
        == 2
        == TriageRules(blocking_accounts=2, large_accounts=5).bug_request_min_accounts
    )


# ── The dataset (seed labels, DEMO_NOW): what the planted bugs mean ─────────────────────────────────


def labelled_bugs() -> dict[str, list[Report]]:
    items = load.load_feedback(default_seed_dir())
    dates = load.dated(items, NOW, PARIS)
    bugs: dict[str, list[Report]] = defaultdict(list)
    for item in items:
        if item.kind == "bug":
            bugs[item.theme].append(
                Report(
                    feedback_id=int(item.id.removeprefix("FB-")),
                    kind="bug",
                    account_id=item.account_id,
                    segment=item.segment,
                    urgency=item.urgency,
                    received_at=dates[item.id],
                    suspicious="suspicious_instruction" in item.flags,
                )
            )
    return bugs


def test_the_strategy_file_carries_the_triage_rules() -> None:
    assert load_world(default_seed_dir() / "world").strategy.triage == RULES


def test_the_planted_bugs_get_the_severity_the_dataset_means() -> None:
    severity = {theme: triage(r, RULES, NOW).severity for theme, r in labelled_bugs().items()}
    assert severity == {
        "android_push": "S1",  # 6 blocking accounts, 6 accounts
        "webhooks_delivery": "S2",  # 3 blocking accounts, 3 accounts
        "ipad_photos": "S3",
        "invite_emails": "S3",
        "mcp_server": "S2",  # an enterprise account; no request carries it yet (ADR-037)
        # wave 3 (docs/DATASET.md §4): one S1 per subject, some by breadth (≥ 5 accounts)
        "spart_ai_wrong_answers": "S1",
        "spart_ai_slow": "S2",
        "spart_ai_language": "S2",
        "mcp_update_overwrites": "S1",
        "mcp_2fa_connection": "S2",
        "api_overage_billing": "S1",
        "api_pagination": "S1",
        "search_index_stale": "S1",
        "search_accents": "S2",
        "export_markdown_broken": "S1",  # breadth: 5 accounts, none enterprise
        "export_task_pdf_layout": "S2",
        "discord_silent": "S1",  # breadth: 6 accounts, none enterprise
        "discord_rendering": "S2",
        "automation_double_run": "S1",
        "portal_private_leak": "S1",
    }


def test_android_stays_s1_as_the_live_extraction_reads_it() -> None:
    """Live, ACC-05's four reports peak at urgency 2 (the ADR-030 lean): 5 blocking accounts, not 6."""
    android = labelled_bugs()["android_push"]
    live = [Report(**(vars(r) | {"urgency": 2})) if r.account_id == "ACC-05" else r for r in android]
    t = triage(live, RULES, NOW)
    assert (len(t.blocking_accounts), t.account_count, t.severity) == (5, 6, "S1")
