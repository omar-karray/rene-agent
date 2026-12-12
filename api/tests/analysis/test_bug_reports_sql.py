"""A bug request's reports come from one statement (`need_reader.bug_reports_query`), shared by
`GET /triage`, a run's outcome and the bug sheet's facts: run offline on an in-memory SQLite database with
the columns it reads.

The bug sheet's facts once built their own copy, starting from the feedback's columns: SQLAlchemy then took
`account` as the FROM and Postgres refused the statement (« missing FROM-clause entry for table
evidence »), so every bug sheet failed before René wrote a word. The fakes never ran SQL; this test does."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Connection, create_engine, insert, text

from app.analysis.need_reader import bug_reports_query
from app.db.models import Account, CustomerRequest, Evidence, Feedback, FeedbackKind, RequestKind, Segment

AT = datetime(2026, 12, 4, tzinfo=UTC)

TABLES = (
    "CREATE TABLE account (id VARCHAR(16) PRIMARY KEY, segment VARCHAR(16))",
    "CREATE TABLE feedback (id INTEGER PRIMARY KEY, account_id VARCHAR(16), received_at TIMESTAMP,"
    " kind VARCHAR(16), urgency SMALLINT, suspicious_instruction BOOLEAN)",
    "CREATE TABLE request (id INTEGER PRIMARY KEY, kind VARCHAR(8))",
    "CREATE TABLE evidence (request_id INTEGER, feedback_id INTEGER, quote TEXT,"
    " PRIMARY KEY (request_id, feedback_id))",
)


def _feedback(fid: int, account: str | None, **fields: object) -> dict[str, object]:
    values: dict[str, object] = {
        "id": fid,
        "account_id": account,
        "received_at": AT,
        "kind": FeedbackKind.BUG,
        "urgency": 2,
        "suspicious_instruction": False,
    }
    return values | fields


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.begin() as c:
        for ddl in TABLES:
            c.execute(text(ddl))
        c.execute(
            insert(Account.__table__),  # type: ignore[arg-type]
            [{"id": "ACC-01", "segment": Segment.ENTERPRISE}, {"id": "ACC-02", "segment": Segment.SMB}],
        )
        c.execute(
            insert(Feedback.__table__),  # type: ignore[arg-type]
            [
                _feedback(903, "ACC-01", urgency=3),
                _feedback(901, "ACC-02"),
                _feedback(902, None, suspicious_instruction=True),  # sender not matched: no account
                _feedback(904, "ACC-01", kind=FeedbackKind.FEATURE_REQUEST),
            ],
        )
        c.execute(
            insert(CustomerRequest.__table__),  # type: ignore[arg-type]
            [
                {"id": 276, "kind": RequestKind.BUG},
                {"id": 278, "kind": RequestKind.BUG},
                {"id": 272, "kind": RequestKind.FEATURE},
            ],
        )
        c.execute(
            insert(Evidence.__table__),  # type: ignore[arg-type]
            [
                {"request_id": 276, "feedback_id": 903, "quote": "q"},
                {"request_id": 276, "feedback_id": 901, "quote": "q"},
                {"request_id": 278, "feedback_id": 902, "quote": "q"},
                {"request_id": 272, "feedback_id": 904, "quote": "q"},  # a feature's evidence: not a report
            ],
        )
        yield c


def test_the_statement_reads_from_evidence_whatever_the_first_column() -> None:
    from_clause = str(bug_reports_query([276]).compile()).split("FROM", 1)[1]
    assert from_clause.lstrip().startswith("evidence JOIN request")


def test_every_bug_request_its_reports_by_request_then_feedback(db: Connection) -> None:
    rows = db.execute(bug_reports_query()).all()

    assert [(request, fid) for request, fid, *_ in rows] == [(276, 901), (276, 903), (278, 902)]
    by_feedback = {fid: rest for _, fid, *rest in rows}
    received = AT.replace(tzinfo=None)  # SQLite keeps no zone
    assert by_feedback[903] == [FeedbackKind.BUG, "ACC-01", Segment.ENTERPRISE, 3, received, False]
    assert by_feedback[902][1:3] == [None, None]  # no account: listed, no segment
    assert by_feedback[902][-1] is True


def test_one_request_as_the_bug_sheet_reads_it(db: Connection) -> None:
    rows = db.execute(bug_reports_query([278])).all()

    assert [(request, fid) for request, fid, *_ in rows] == [(278, 902)]
    assert db.execute(bug_reports_query([272])).all() == []  # a feature has no reports
