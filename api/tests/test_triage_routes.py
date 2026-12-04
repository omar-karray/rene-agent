"""`GET /triage` (TT.4): every bug request with its severity and the inputs behind it, on a fake reader."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.catalog_routes import get_now
from app.domain.triage import TriageRules
from app.main import app
from app.triage_routes import BugRow, ReportRow, get_triage_reader, get_triage_rules

NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


def report(request: int, feedback: int, account: str | None, **fields: Any) -> ReportRow:
    values: dict[str, Any] = {
        "feature_request_id": request,
        "feedback_id": feedback,
        "kind": "bug",
        "account_id": account,
        "segment": "smb",
        "urgency": 3,
        "received_at": NOW - timedelta(days=20),
        "suspicious": False,
    }
    return ReportRow.model_validate(values | fields)


class FakeReader:
    def __init__(self) -> None:
        self.bug_rows = [
            BugRow(id=4, title="Photos iPad", theme_id=9),
            BugRow(id=2, title="Push Android", theme_id=3),
            BugRow(id=7, title="Bug sans preuve", theme_id=None),
        ]
        self.report_rows = [
            *(report(2, 10 + n, f"ACC-{n:02d}", received_at=NOW - timedelta(days=n)) for n in range(1, 6)),
            report(2, 20, "ACC-01", suspicious=True),
            report(4, 30, "ACC-09", urgency=2, segment="enterprise"),
            report(4, 31, None, urgency=2),
        ]

    async def bugs(self) -> list[BugRow]:
        return self.bug_rows

    async def reports(self) -> list[ReportRow]:
        return self.report_rows


@pytest.fixture
def reader() -> Iterator[FakeReader]:
    fake = FakeReader()
    app.dependency_overrides[get_triage_reader] = lambda: fake
    app.dependency_overrides[get_triage_rules] = lambda: TriageRules(blocking_accounts=2, large_accounts=5)
    app.dependency_overrides[get_now] = lambda: NOW
    yield fake
    for dependency in (get_triage_reader, get_triage_rules, get_now):
        app.dependency_overrides.pop(dependency, None)


def triaged() -> list[dict[str, Any]]:
    response = TestClient(app).get("/triage")
    assert response.status_code == 200
    body: list[dict[str, Any]] = response.json()
    return body


def test_bugs_come_most_severe_first_with_their_inputs(reader: FakeReader) -> None:
    body = triaged()

    assert [(b["feature_request_id"], b["severity"]) for b in body] == [(2, "S1"), (4, "S2"), (7, "S3")]
    android = body[0]
    assert android["blocking"] == {"met": True, "accounts": 5, "threshold": 2}
    assert android["large"] == {"met": True, "accounts": 5, "enterprise": 0, "threshold": 5}
    assert android["accounts"] == {"smb": 5}
    assert android["reports"] == [11, 12, 13, 14, 15]  # rule 5: the evidence the severity reads
    assert android["suspicious_excluded"] == [20]
    assert android["first_report"] == (NOW - timedelta(days=5)).isoformat().replace("+00:00", "Z")
    assert android["trend"] == {"recent": 5, "previous": 0}
    assert (android["title"], android["theme_id"]) == ("Push Android", 3)


def test_an_enterprise_account_makes_a_quiet_bug_large(reader: FakeReader) -> None:
    ipad = triaged()[1]
    assert ipad["large"] == {"met": True, "accounts": 1, "enterprise": 1, "threshold": 5}
    assert ipad["blocking"]["met"] is False
    assert ipad["reports"] == [30, 31]  # a report of no account is a report


def test_a_bug_with_nothing_to_count_is_listed_with_no_dates(reader: FakeReader) -> None:
    empty = triaged()[2]
    assert (empty["severity"], empty["reports"], empty["first_report"], empty["last_report"]) == (
        "S3",
        [],
        None,
        None,
    )


def test_no_bug_is_an_empty_list(reader: FakeReader) -> None:
    reader.bug_rows, reader.report_rows = [], []
    assert triaged() == []


def test_nothing_about_the_author_or_the_text_is_returned(reader: FakeReader) -> None:
    keys = set().union(*(set(b) for b in triaged()))
    assert not keys & {"author", "email", "text", "raw_text", "blocking_accounts"}
