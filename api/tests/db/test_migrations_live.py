"""Rev 2's migration chain (layer 1's 0027 to 0029, layer 2's 0030 and 0031, the providers' 0032, layer 4a's
0033, the bench's 0034) on a real Postgres: up, down and up, the backfill, and the constraints refusing bad
rows (ADR-113, ADR-114, ADR-116 to ADR-119).

Skipped by `make test`, which stays offline: it runs only when `MIGRATION_TEST_DATABASE_URL` names a
throwaway database (its name must contain `test`: the chain is taken down and up again, and rows are written).
The database must be at 0026 or later: a copy of the beta before the deploy, or a scratch cluster brought to
0026. Its own rows are written at 0026 with ids far above any real one, and removed at the end.

    MIGRATION_TEST_DATABASE_URL=postgresql+psycopg://user@host/copilot_test \
        uv run pytest tests/db/test_migrations_live.py
"""

import asyncio
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from alembic import command
from alembic.runtime.migration import MigrationContext
from sqlalchemy import Connection, Engine, create_engine, make_url, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.changes.store import SqlChangeTx
from app.core.settings import get_settings
from app.db.migrate import alembic_config

URL = os.environ.get("MIGRATION_TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="needs MIGRATION_TEST_DATABASE_URL (a throwaway database)")

BASE = "0026"
HEAD = "0034"
N = 9_000_000  # the test's ids start here, far above any real row's
RUN, FEEDBACK, OTHER_FEEDBACK, FEATURE, BUG, NEED, OPEN_NEED, STORY = (N + i for i in range(8))
THREADS = {"attributed": "chat-rev2-test-a", "orphan": "chat-rev2-test-b", "local_only": "chat-rev2-test-c"}
OWNER = "owner-of-the-beta"
AT = datetime(2026, 12, 10, 9, 0, tzinfo=UTC)


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    assert "test" in (make_url(URL).database or ""), "the database's name must contain « test »"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DATABASE_URL", URL)
        patch.setenv("BACKFILL_THREAD_OWNER", OWNER)
        get_settings.cache_clear()
        created = create_engine(URL)
        try:
            yield created
        finally:
            with created.begin() as c:
                cleanup(c)
            created.dispose()
    get_settings.cache_clear()


def revision(engine: Engine) -> str | None:
    with engine.connect() as c:
        return MigrationContext.configure(c).get_current_revision()


def migrate(engine: Engine, target: str) -> None:
    current = revision(engine)
    assert current is not None and current >= BASE, f"the database is at {current}, below {BASE}"
    if current < target:
        command.upgrade(alembic_config(), target)
    elif current > target:
        command.downgrade(alembic_config(), target)


def cleanup(c: Connection) -> None:
    """The test's rows, in an order the foreign keys accept; whatever revision the database is at."""
    c.execute(text("DELETE FROM change_log WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM change_proposal WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM activity_event WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM chat_thread WHERE id LIKE 'chat-rev2-test-%'"))
    c.execute(text("DELETE FROM story WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM feedback_need WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM request WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM feedback WHERE id >= :n"), {"n": N})
    c.execute(text("DELETE FROM run WHERE id >= :n"), {"n": N})


def seed_at_0026(c: Connection) -> None:
    """A run, two feedback, a feature and a bug request, a placed need and one set aside, a draft story, three
    conversations and the events that attribute one of them."""
    cleanup(c)
    c.execute(text("INSERT INTO run (id, graph) VALUES (:id, 'analyze')"), {"id": RUN})
    for ident in (FEEDBACK, OTHER_FEEDBACK):
        c.execute(
            text(
                "INSERT INTO feedback (id, channel, source_ref, received_at, content_hash, raw_text) "
                "VALUES (:id, 'email', :ref, :at, 'h', 'Le PDF coupe le Gantt.')"
            ),
            {"id": ident, "ref": f"rev2-test-{ident}", "at": AT},
        )
    for ident, kind in ((FEATURE, "feature"), (BUG, "bug")):
        c.execute(
            text("INSERT INTO request (id, title, description, kind) VALUES (:id, 'Export PDF', 'd', :kind)"),
            {"id": ident, "kind": kind},
        )
    c.execute(
        text(
            "INSERT INTO feedback_need (id, feedback_id, position, kind, statement, quotes, request_id, "
            "read_run_id, excluded_at) VALUES "
            "(:placed, :fb, 0, 'feature', 'Exporter le Gantt', '[\"le PDF\"]', :req, :run, NULL), "
            "(:aside, :fb, 1, 'bug', 'Le PDF coupe', '[\"coupe\"]', NULL, :run, :at)"
        ),
        {"placed": NEED, "aside": OPEN_NEED, "fb": FEEDBACK, "req": FEATURE, "run": RUN, "at": AT},
    )
    c.execute(
        text(
            "INSERT INTO story (id, request_id, payload, thread_id) "
            "VALUES (:id, :req, '{}', 'story-rev2-test')"
        ),
        {"id": STORY, "req": FEATURE},
    )
    for thread in THREADS.values():
        c.execute(text("INSERT INTO chat_thread (id, title) VALUES (:id, 't')"), {"id": thread})
    events = [  # the first event naming a person wins; `system` and `local` name nobody
        (N, THREADS["attributed"], "system"),
        (N + 1, THREADS["attributed"], "alice"),
        (N + 2, THREADS["attributed"], "bob"),
        (N + 3, THREADS["local_only"], "local"),
    ]
    for ident, thread, username in events:
        c.execute(
            text(
                "INSERT INTO activity_event (id, type, actor, username, thread_id) "
                "VALUES (:id, 'change.applied', 'po', :user, :thread)"
            ),
            {"id": ident, "user": username, "thread": thread},
        )


def owners(c: Connection) -> dict[str, str]:
    rows = c.execute(text("SELECT id, username FROM chat_thread WHERE id LIKE 'chat-rev2-test-%'")).all()
    return {thread: username for thread, username in rows}


def refused(c: Connection, statement: str, **params: Any) -> bool:
    """True when the database refuses the statement (a savepoint keeps the outer transaction usable)."""
    savepoint = c.begin_nested()
    try:
        c.execute(text(statement), params)
    except IntegrityError:
        savepoint.rollback()
        return True
    savepoint.rollback()
    return False


def test_the_chain_goes_up_down_and_up_with_its_backfill_and_its_constraints(engine: Engine) -> None:
    migrate(engine, BASE)
    with engine.begin() as c:
        seed_at_0026(c)

    migrate(engine, HEAD)
    with engine.begin() as c:
        # ADR-116: attributed by the feed's first person, the rest to the owner named by the deploy
        assert owners(c) == {
            THREADS["attributed"]: "alice",
            THREADS["orphan"]: OWNER,
            THREADS["local_only"]: OWNER,
        }
        # the new facts read as before on every existing row
        assert c.execute(text("SELECT origin FROM feedback_need WHERE id = :id"), {"id": NEED}).scalar() == (
            "reading"
        )
        assert c.execute(text("SELECT kind, deleted_at FROM story WHERE id = :id"), {"id": STORY}).one() == (
            "story",
            None,
        )
    check_constraints(engine)
    check_a_deleted_story_frees_its_request(engine)

    # 0033's down refuses while a card is « remplacée » (0032 cannot hold it)
    card = (
        "INSERT INTO change_proposal (id, operation, targets, payload, expected, diff, status) "
        "VALUES (:id, 'place', '[]', '{}', '{}', '{}', 'replaced')"
    )
    with engine.begin() as c:
        c.execute(text(card), {"id": N})
    with pytest.raises(DBAPIError):
        command.downgrade(alembic_config(), "0032")
    assert revision(engine) == HEAD
    with engine.begin() as c:
        c.execute(text("DELETE FROM change_proposal WHERE id = :id"), {"id": N})

    # down refuses while a row holds what 0026 cannot (a story without its request, a rev 2 operation)
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO change_log (id, actor, via, operation, targets, before, after) "
                "VALUES (:id, 'po', 'chat', 'release', '[]', '{}', '{}')"
            ),
            {"id": N},
        )
    with pytest.raises(DBAPIError):
        command.downgrade(alembic_config(), BASE)
    assert revision(engine) == HEAD  # the failed step rolled back whole
    with engine.begin() as c:
        c.execute(text("DELETE FROM change_log WHERE id = :id"), {"id": N})
        c.execute(text("DELETE FROM story WHERE id = :id"), {"id": STORY})

    migrate(engine, BASE)
    with engine.begin() as c:
        columns = set(
            c.execute(
                text(
                    "SELECT table_name || '.' || column_name FROM information_schema.columns "
                    "WHERE table_name IN ('chat_thread', 'feedback', 'feedback_need', 'story', 'request')"
                )
            ).scalars()
        )
        gone = {"chat_thread.username", "feedback.excluded_at", "feedback_need.later_at", "story.deleted_at"}
        assert not columns & gone
        assert c.execute(text("SELECT to_regclass('feedback_claim')")).scalar() is None

    migrate(engine, HEAD)
    with engine.begin() as c:
        assert owners(c)[THREADS["attributed"]] == "alice"  # up again: the backfill again


def check_constraints(engine: Engine) -> None:
    """Each statement on the seeded rows, refused or accepted; nothing is committed (the connection closes on
    a rollback), so the rows stay as seeded."""
    with engine.connect() as c:
        p = {"need": NEED, "open": OPEN_NEED, "feature": FEATURE, "bug": BUG, "story": STORY, "at": AT}
        # L4 (ADR-113): set aside one way, and only while open
        assert refused(c, "UPDATE feedback_need SET later_at = :at WHERE id = :open", **p)  # already excluded
        assert refused(c, "UPDATE feedback_need SET later_at = :at WHERE id = :need", **p)  # in a request
        assert not refused(
            c, "UPDATE feedback_need SET excluded_at = NULL, later_at = :at WHERE id = :open", **p
        )
        # LN (ADR-118)
        assert refused(c, "UPDATE feedback_need SET origin = 'model' WHERE id = :need", **p)
        assert not refused(
            c, "UPDATE feedback_need SET origin = 'po', po_statement = 'x' WHERE id = :need", **p
        )
        # L5 (ADR-114): a live story keeps its request; never deleted once approved or sent
        assert refused(c, "UPDATE story SET request_id = NULL WHERE id = :story", **p)
        assert refused(c, "UPDATE story SET status = 'approved', deleted_at = :at WHERE id = :story", **p)
        assert refused(c, "UPDATE story SET kind = 'epic' WHERE id = :story", **p)
        # LB (ADR-119): a bug's facts on bugs only; a note needs its severity
        assert refused(c, "UPDATE request SET bug_status = 'to_fix' WHERE id = :feature", **p)
        assert refused(c, "UPDATE request SET po_severity = 'S1' WHERE id = :feature", **p)
        assert refused(c, "UPDATE request SET bug_status = 'fixed' WHERE id = :bug", **p)
        assert refused(c, "UPDATE request SET po_severity_note = 'grave' WHERE id = :bug", **p)
        assert not refused(
            c,
            "UPDATE request SET bug_status = 'to_fix', po_severity = 'S1', po_severity_note = 'grave' "
            "WHERE id = :bug",
            **p,
        )
        # LT (ADR-117) and L7 (ADR-115): the vocabularies widened, still closed
        log = "INSERT INTO change_log (id, actor, via, operation, targets, before, after) VALUES "
        assert not refused(c, log + "(:id, 'po', 'chat', 'merge_theme', '[]', '{}', '{}')", id=N + 1)
        assert refused(c, log + "(:id, 'po', 'chat', 'teleport', '[]', '{}', '{}')", id=N + 2)
        event = "INSERT INTO activity_event (id, type, actor) VALUES (:id, :type, 'po')"
        assert not refused(c, event, id=N + 10, type="story.push_failed")
        assert refused(c, event, id=N + 11, type="story.vanished")
        # L7 (0030): a story put back, a card the PO did on a page (« déjà fait par vous »)
        assert not refused(c, event, id=N + 12, type="story.restored")
        card = (
            "INSERT INTO change_proposal (id, operation, targets, payload, expected, diff, status) "
            "VALUES (:id, 'rename', '[]', '{}', '{}', '{}', :status)"
        )
        assert not refused(c, card, id=N + 20, status="done")
        assert refused(c, card, id=N + 21, status="lost")
        # L4.5 (0033): the guided card René's own replaced, « remplacée »
        assert not refused(c, card, id=N + 22, status="replaced")
        # LU (ADR-116): one claim per feedback, its times in order, gone with its feedback
        claim = "INSERT INTO feedback_claim (feedback_id, username, claimed_at, active_at) VALUES "
        later = AT + timedelta(minutes=5)
        c.execute(
            text(claim + "(:fb, 'alice', :at, :later)"), {"fb": OTHER_FEEDBACK, "at": AT, "later": later}
        )
        assert refused(c, claim + "(:fb, 'bob', :at, :at)", fb=OTHER_FEEDBACK, at=AT)
        assert refused(c, claim + "(:fb, 'bob', :later, :at)", fb=FEEDBACK, at=AT, later=later)
        c.execute(text("DELETE FROM feedback WHERE id = :fb"), {"fb": OTHER_FEEDBACK})
        claims = text("SELECT count(*) FROM feedback_claim WHERE feedback_id = :fb")
        assert c.execute(claims, {"fb": OTHER_FEEDBACK}).scalar() == 0
        c.rollback()


def check_a_deleted_story_frees_its_request(engine: Engine) -> None:
    """ADR-114: the change store counts live stories only, so `removable` lets the request go; deleting it
    keeps the story's row, with no request."""
    with engine.begin() as c:
        c.execute(text("UPDATE story SET deleted_at = :at WHERE id = :id"), {"at": AT, "id": STORY})

    async def read() -> tuple[int, tuple[int, ...]]:
        async_engine = create_async_engine(URL)
        try:
            async with async_sessionmaker(async_engine)() as session:
                state = await SqlChangeTx(session).request(FEATURE)
                assert state is not None
                return state.stories, state.deleted_stories
        finally:
            await async_engine.dispose()

    assert asyncio.run(read()) == (0, (STORY,))
    with engine.begin() as c:
        c.execute(text("UPDATE feedback_need SET request_id = NULL WHERE request_id = :id"), {"id": FEATURE})
        c.execute(text("DELETE FROM request WHERE id = :id"), {"id": FEATURE})
        story = c.execute(text("SELECT request_id, deleted_at FROM story WHERE id = :id"), {"id": STORY})
        assert story.one() == (None, AT)
