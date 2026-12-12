"""The Flux row's needs come from one statement for the whole page (`feed_needs_query`), never one per
row: run offline on an in-memory SQLite database with the columns it reads, then read back by `need_rows`."""

from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Connection, create_engine, insert, text

from app.changes.written_by import Written
from app.db.models import CustomerRequest, FeedbackNeed
from app.domain.changes import need_key
from app.screens.feed import FeedNeed, feed_need, feed_needs_query, need_rows

AT = datetime(2026, 12, 4, tzinfo=UTC)

TABLES = (
    "CREATE TABLE request (id INTEGER PRIMARY KEY, title VARCHAR(300), po_title VARCHAR(300),"
    " kind VARCHAR(8))",
    "CREATE TABLE feedback_need (id INTEGER PRIMARY KEY, feedback_id INTEGER, position SMALLINT,"
    " kind VARCHAR(8), statement TEXT, po_statement TEXT, resolution VARCHAR(16), request_id INTEGER,"
    " later_at TIMESTAMP, excluded_at TIMESTAMP)",
)


def _need(fid: int, position: int, statement: str, **fields: object) -> dict[str, object]:
    values: dict[str, object] = {
        "feedback_id": fid,
        "position": position,
        "kind": "feature",
        "statement": statement,
        "po_statement": None,
        "resolution": None,
        "request_id": None,
        "later_at": None,
        "excluded_at": None,
    }
    return values | fields


@pytest.fixture
def db() -> Iterator[Connection]:
    engine = create_engine("sqlite://")
    with engine.begin() as c:
        for ddl in TABLES:
            c.execute(text(ddl))
        c.execute(
            insert(CustomerRequest.__table__),  # type: ignore[arg-type]
            [
                {"id": 272, "title": "Option de réception", "po_title": None, "kind": "feature"},
                {"id": 9, "title": "Export plante", "po_title": "Export PDF en échec", "kind": "bug"},
            ],
        )
        c.execute(
            insert(FeedbackNeed.__table__),  # type: ignore[arg-type]
            [
                _need(1, 1, "Relancer par SMS", later_at=AT),  # saved out of order: read back by position
                _need(1, 0, "Recevoir par option", request_id=272),
                _need(2, 0, "L'export plante", kind="bug", request_id=9, po_statement="Export PDF vide"),
                _need(2, 1, "Masquer les week-ends", resolution="exists"),
                _need(2, 2, "Changer le logo", excluded_at=AT),
                _need(3, 0, "Hors de la page"),
            ],
        )
        yield c


def test_one_statement_reads_the_needs_of_every_row_of_the_page_in_reading_order(db: Connection) -> None:
    found = need_rows(db.execute(feed_needs_query([2, 1])).all())

    assert sorted(found) == [1, 2]  # feedback 3 is not on the page
    assert [n.statement for n in found[1]] == ["Recevoir par option", "Relancer par SMS"]
    assert [n.position for n in found[2]] == [0, 1, 2]


def test_a_need_carries_its_facts_the_pos_words_and_its_requests_title_as_shown(db: Connection) -> None:
    found = need_rows(db.execute(feed_needs_query([1, 2])).all())
    shown: list[FeedNeed] = [feed_need(n) for n in (*found[1], *found[2])]

    assert [(n.statement, n.state) for n in shown] == [
        ("Recevoir par option", "placed"),
        ("Relancer par SMS", "later"),
        ("Export PDF vide", "placed"),  # the PO corrected René's sentence
        ("Masquer les week-ends", "open"),
        ("Changer le logo", "excluded"),
    ]
    assert shown[0].request is not None and shown[0].request.model_dump() == {
        "id": 272,
        "title": "Option de réception",
        "kind": "feature",
    }
    assert shown[2].request is not None and shown[2].request.title == "Export PDF en échec"  # the PO's title
    assert found[2][0].kind == "bug"
    assert (shown[3].resolution, shown[3].request) == ("exists", None)


def test_a_need_says_who_wrote_its_sentence_from_the_log_read_once_for_the_page(db: Connection) -> None:
    """The PO's corrected sentence carries « po »; René's accepted rewording would carry « rene »; the
    analysis's own sentence, None (`changes/written_by.py` derives it; here the log's entries are given)."""
    ids = [
        row.id
        for row in db.execute(text("SELECT id FROM feedback_need WHERE feedback_id = 2 ORDER BY position"))
    ]
    renes = Written(need_key(ids[1]), "rene", "Masquer les week-ends", "Masquer les week-ends", True)
    found = need_rows(db.execute(feed_needs_query([2])).all(), {need_key(ids[1]): [renes]})

    assert [feed_need(n).statement_by for n in found[2]] == ["po", "rene", None]
