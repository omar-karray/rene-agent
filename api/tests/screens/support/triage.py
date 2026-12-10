"""Helpers other test files import, moved out of `tests/test_triage_routes.py` (TQ pass)."""

from datetime import UTC, datetime, timedelta
from typing import Any

from app.screens.triage import BugRow, ReportRow

NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


def report(request: int, feedback: int, account: str | None, **fields: Any) -> ReportRow:
    values: dict[str, Any] = {
        "request_id": request,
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
