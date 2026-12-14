"""Who wrote a story's title (lead's note, 2026-12-14): the PO's edit at the review records which parts of
the story it changed in `story.edited`'s data (`fields`: title, description, criteria), and a story's
`title_by` is « po » while the title shown is one the PO edited after the story's current text was drafted;
None otherwise (René's draft). Stories have no change log: the activity feed is their trace
(`app/stories/written_by.py`).

The statements run on the Postgres compiler (`literal_binds`); the edit runs on a session stand-in that
answers the stored text, then the update; the events it stages are kept."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import select

from app.db.models import Story, StoryKind, StoryStatus
from app.domain.activity import NewEvent
from app.stories.model import Criterion
from app.stories.store import SqlStoriesStore, StoryRow, story_event
from app.stories.views import StoryListItem, StoryView
from app.stories.written_by import edited_fields, title_by, title_by_po
from tests.screens.support.feed import sql
from tests.stories.support.review import story

# ── Which parts an edit changed ──────────────────────────────────────────────────────────────────────


def test_an_edit_of_the_title_alone_names_the_title() -> None:
    assert edited_fields(story(), story(title="Exporter le diagramme en PDF")) == ["title"]


def test_the_sentence_and_the_lists_are_the_description() -> None:
    assert edited_fields(story(), story(i_want="imprimer le Gantt")) == ["description"]
    assert edited_fields(story(), story(open_questions=("Quel format de page ?",))) == ["description"]


def test_the_acceptance_criteria_are_the_criteria() -> None:
    criteria = [Criterion(given="un projet", when="j'exporte", then="un PDF lisible")] * 2
    assert edited_fields(story(), story(acceptance_criteria=criteria)) == ["criteria"]


def test_several_parts_in_their_fixed_order_and_none_when_nothing_changed() -> None:
    both = story(title="Exporter le diagramme en PDF", so_that="je puisse l'imprimer")
    assert edited_fields(story(), both) == ["title", "description"]
    assert edited_fields(story(), story()) == []


def test_the_event_carries_the_fields_and_only_when_given() -> None:
    assert story_event("edited", 8, 35, fields=["title"]).data == {"fields": ["title"]}
    assert story_event("edited", 8, 35).data == {}


# ── Who wrote the title ──────────────────────────────────────────────────────────────────────────────


def test_title_by_is_the_po_s_only_when_their_title_edit_stands() -> None:
    assert title_by(True) == "po"
    assert title_by(False) is None


def test_the_statement_reads_title_edits_made_after_the_current_draft() -> None:
    text = sql(select(title_by_po(Story.id, Story.drafted_run_id)))
    assert "activity_event.type = 'story.edited'" in text
    assert "activity_event.refs @> " in text and "'US-'" in text  # the story by its key
    assert "activity_event.data['fields'] @> " in text and "'[\"title\"]'" in text
    assert "run.started_at" in text  # after the run that drafted the text shown


# ── The store ────────────────────────────────────────────────────────────────────────────────────────


class Answers:
    """A result: `one_or_none` gives the answer."""

    def __init__(self, answer: Any) -> None:
        self.answer = answer

    def one_or_none(self) -> Any:
        return self.answer


class EditSession:
    """An `async_sessionmaker` stand-in for `edit_story`: the stored text (None: no such story), then the
    update's request id."""

    def __init__(self, stored: dict[str, Any] | None) -> None:
        self.stored = stored
        self.calls = 0

    def __call__(self) -> "EditSession":
        return self

    async def __aenter__(self) -> "EditSession":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    @asynccontextmanager
    async def begin(self) -> AsyncIterator[None]:
        yield

    async def execute(self, _statement: Any, *_: Any) -> Answers:
        self.calls += 1
        if self.calls == 1:
            return Answers(None if self.stored is None else SimpleNamespace(payload=self.stored, points=None))
        return Answers(SimpleNamespace(request_id=35))


def staging(monkeypatch: pytest.MonkeyPatch) -> list[NewEvent]:
    """The events `edit_story` stages, kept instead of inserted."""
    staged: list[NewEvent] = []

    async def keep(_session: Any, *events: NewEvent) -> None:
        staged.extend(events)

    monkeypatch.setattr("app.stories.store.stage", keep)
    return staged


def test_the_po_s_edit_stages_the_fields_it_changed(monkeypatch: pytest.MonkeyPatch) -> None:
    staged = staging(monkeypatch)
    session = EditSession(story().model_dump(mode="json"))
    asyncio.run(SqlStoriesStore(session).edit_story(8, story(title="Exporter le diagramme en PDF")))  # type: ignore[arg-type]
    [event] = staged
    assert event.type == "story.edited" and event.data == {"fields": ["title"]}
    assert event.refs == ("US-8", "REQ-35")


def test_an_edit_of_a_story_gone_stages_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    staged = staging(monkeypatch)
    asyncio.run(SqlStoriesStore(EditSession(None)).edit_story(8, story()))  # type: ignore[arg-type]
    assert staged == []


# ── Served: the list and the detail ──────────────────────────────────────────────────────────────────


class Reading:
    """An `async_sessionmaker` stand-in for the readers: records each statement; `get` answers `row`,
    `scalar` answers `edited`, a list answers no row."""

    def __init__(self, row: Any = None, edited: bool | None = None) -> None:
        self.row, self.edited = row, edited
        self.statements: list[str] = []

    def __call__(self) -> "Reading":
        return self

    async def __aenter__(self) -> "Reading":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def execute(self, statement: Any, *_: Any) -> Any:
        self.statements.append(sql(statement))
        return SimpleNamespace(tuples=lambda: SimpleNamespace(all=list))

    async def scalar(self, statement: Any) -> bool | None:
        self.statements.append(sql(statement))
        return self.edited

    async def get(self, _model: Any, _id: Any) -> Any:
        return self.row


def stored(**values: Any) -> Story:
    return Story(
        id=8,
        request_id=35,
        kind=StoryKind.STORY,
        thread_id="story-8",
        status=StoryStatus.DRAFT,
        payload=story().model_dump(mode="json"),
        drafted_run_id=412,
        **values,
    )


def test_the_list_reads_who_wrote_each_title_in_its_one_statement() -> None:
    session = Reading()
    asyncio.run(SqlStoriesStore(session).list_stories())  # type: ignore[arg-type]
    [listed] = session.statements
    assert "activity_event.type = 'story.edited'" in listed and "story.kind = 'story'" in listed


def test_the_detail_says_the_po_wrote_the_title_when_their_edit_stands() -> None:
    session = Reading(stored(), edited=True)
    record = asyncio.run(SqlStoriesStore(session).get_story(8))  # type: ignore[arg-type]
    assert record is not None and record.title_by == "po"
    [asked] = session.statements
    assert "activity_event.type = 'story.edited'" in asked and "run.id = 412" in asked


def test_rené_s_title_is_none() -> None:
    record = asyncio.run(SqlStoriesStore(Reading(stored(), edited=False)).get_story(8))  # type: ignore[arg-type]
    assert record is not None and record.title_by is None


def test_the_list_item_and_the_view_carry_title_by() -> None:
    assert StoryListItem.model_fields["title_by"].default is None
    assert StoryView.model_fields["title_by"].default is None
    assert StoryRow.model_fields["title_by"].default is None
