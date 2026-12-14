"""A bug's sheet is a `story` row of kind `bug` (ADR-123), never one of the PO's stories: every reader that
lists, counts or resolves stories keeps `kind = 'story'`, and the sheet's own store keeps `kind = 'bug'`.

The readers run on a session stand-in that records each statement, compiled for Postgres, and answers
nothing; `get_story` is answered a row of each kind.
"""

import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

from app.assistant.checks.oracles import story_facts
from app.assistant.tools.live import SqlAssistantData
from app.backlog.links import SqlLinkReader
from app.bugs.store import SqlSheetStore
from app.db.models import Story, StoryKind, StoryStatus
from app.prioritization.evidence.store import SqlEvidenceStore
from app.screens.home import SqlHomeReader
from app.stories.store import SqlStoriesStore
from tests.screens.support.feed import sql
from tests.stories.support.review import story

STORY_ONLY = "story.kind = 'story'"
SHEET_ONLY = "story.kind = 'bug'"


class Nothing:
    """A result with no rows, whichever way it is read."""

    def __iter__(self) -> Iterator[Any]:
        return iter(())

    def tuples(self) -> "Nothing":
        return self

    def scalars(self) -> "Nothing":
        return self

    def all(self) -> list[Any]:
        return []

    def one_or_none(self) -> None:
        return None


class Recording:
    """An `async_sessionmaker` stand-in: records every statement and answers nothing (`get` answers `row`)."""

    def __init__(self, row: Any = None) -> None:
        self.statements: list[str] = []
        self.row = row

    def __call__(self) -> "Recording":
        return self

    async def __aenter__(self) -> "Recording":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[None]:
        yield

    async def execute(self, statement: Any, *_: Any) -> Nothing:
        self.statements.append(sql(statement))
        return Nothing()

    async def scalar(self, statement: Any) -> None:
        self.statements.append(sql(statement))
        return None

    async def scalars(self, statement: Any) -> Nothing:
        self.statements.append(sql(statement))
        return Nothing()

    async def get(self, _model: Any, _id: Any) -> Any:
        return self.row

    def on_story(self) -> list[str]:
        """The statements that read or write the story table."""
        return [s for s in self.statements if "story." in s or "story " in s.split(" WHERE ")[0]]


def stories(session: Recording) -> SqlStoriesStore:
    return SqlStoriesStore(session)  # type: ignore[arg-type]


def row_of(kind: StoryKind) -> Story:
    return Story(
        id=7,
        request_id=3,
        kind=kind,
        thread_id="story-7",
        status=StoryStatus.DRAFT,
        payload=story().model_dump(mode="json"),
    )


def test_the_stories_store_lists_and_counts_stories_only() -> None:
    session = Recording()
    asyncio.run(stories(session).list_stories())
    asyncio.run(stories(session).list_stories("draft", request_id=3))
    asyncio.run(stories(session).set_aside_request_ids())
    assert len(session.statements) == 3
    assert all(STORY_ONLY in s for s in session.statements)


def test_the_stories_store_never_writes_a_sheet() -> None:
    session = Recording()
    store = stories(session)
    asyncio.run(store.update_story(7, status="approved"))
    asyncio.run(store.delete_story(7))
    asyncio.run(store.restore_story(7))
    assert len(session.statements) == 3
    assert all(STORY_ONLY in s for s in session.statements)


def test_a_sheet_s_id_is_no_story() -> None:
    assert asyncio.run(stories(Recording(row_of(StoryKind.BUG))).get_story(7)) is None
    record = asyncio.run(stories(Recording(row_of(StoryKind.STORY))).get_story(7))
    assert record is not None and record.story == story()


def test_the_home_counts_stories_only() -> None:
    session = Recording()
    last = asyncio.run(SqlHomeReader(session).last_runs())  # type: ignore[arg-type]
    [counted] = [s for s in session.statements if "story.status" in s]
    assert STORY_ONLY in counted and "story.deleted_at IS NULL" in counted
    assert last.stories == {"draft": 0, "approved": 0, "pushed": 0, "set_aside": 0}


def test_a_us_key_never_resolves_to_a_sheet() -> None:
    session = Recording()
    data = SimpleNamespace(sessions=session)
    assert asyncio.run(SqlAssistantData.exists(data, "story", 7)) is False  # type: ignore[arg-type]
    [resolved] = session.statements
    assert STORY_ONLY in resolved and "story.deleted_at IS NULL" in resolved


def test_the_oracles_story_facts_are_stories_only() -> None:
    assert STORY_ONLY in sql(story_facts())


def test_the_backlog_links_read_pushed_stories_and_sent_sheets_apart() -> None:
    session = Recording()
    asyncio.run(SqlLinkReader(session).link_rows())  # type: ignore[arg-type]
    on_story = [s for s in session.statements if "story.plane_issue_id" in s]
    # the requests a pushed story or a sent sheet ties to Plane, then the pushed stories, then the sent sheets
    assert len(on_story) == 3
    requests, stories, sheets = on_story
    assert STORY_ONLY in requests and SHEET_ONLY in requests
    assert STORY_ONLY in stories and SHEET_ONLY not in stories  # a sheet is never a « story » link
    assert SHEET_ONLY in sheets and STORY_ONLY not in sheets


def test_a_request_s_effort_reads_stories_points_only() -> None:
    session = Recording()
    asyncio.run(SqlEvidenceStore(session).sources())  # type: ignore[arg-type]
    [pointed] = [s for s in session.statements if "story.points" in s]
    assert STORY_ONLY in pointed


def test_the_sheet_store_reads_sheets_only() -> None:
    session = Recording(row_of(StoryKind.STORY))
    sheets = SqlSheetStore(session)  # type: ignore[arg-type]
    assert asyncio.run(sheets.get_sheet(7)) is None  # a story's id is no sheet
    asyncio.run(sheets.sheets_of(3))
    asyncio.run(sheets.sent())
    asyncio.run(sheets.take_back(7))  # « Reprendre » writes a sheet's row only
    assert session.statements and all(SHEET_ONLY in s for s in session.statements)
