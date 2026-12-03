"""The `stories` graph (T6.4): draft, pause for the PO, then push to Plane once, offline (fakes, in-memory
checkpointer). Hard rule 4: no write to Plane without the PO's decision."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app.connectors.plane import NewWorkItem, PlaneConflict, Project, WorkItem
from app.core.llm import LLMRouter
from app.domain.story import UserStory
from app.graphs.stories import (
    GRAPH,
    NotAStory,
    NotWaiting,
    ReviewDecision,
    StoriesContext,
    StoryNotFound,
    resume_story,
    start_story,
)
from app.graphs.stories_draft import StoryDrafter
from app.graphs.stories_store import FeatureForStory, Status, StoryRecord
from app.seed.world import load_world
from tests.test_calls import ENV
from tests.test_stories_draft import REQUEST, RecordingModel, answer

DRAFTER = StoryDrafter.from_world(load_world())
NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


class MemoryStore:
    def __init__(self, *, bugs: bool = False) -> None:
        self.bugs = bugs
        self.stories: dict[int, dict[str, Any]] = {}
        self.runs: dict[int, dict[str, Any]] = {}

    async def request(self, feature_request_id: int) -> FeatureForStory:
        return FeatureForStory(feature_request_id=feature_request_id, request=REQUEST, bugs=self.bugs)

    async def create_story(self, feature_request_id: int, thread_id: str, story: UserStory) -> int:
        story_id = len(self.stories) + 1
        self.stories[story_id] = {
            "feature_request_id": feature_request_id,
            "thread_id": thread_id,
            "status": "draft",
            "story": story,
            "plane_issue_id": None,
        }
        return story_id

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
    ) -> None:
        row = self.stories[story_id]
        changes = {"story": story, "status": status, "plane_issue_id": plane_issue_id}
        row |= {k: v for k, v in changes.items() if v is not None}

    async def get_story(self, story_id: int) -> StoryRecord | None:
        row = self.stories.get(story_id)
        return None if row is None else StoryRecord(id=story_id, **row)

    async def start_run(self, at: datetime, provider: str, model: str) -> int:
        self.runs[len(self.runs) + 1] = {"graph": "stories"}
        return len(self.runs)

    async def finish_run(self, run_id: int, at: datetime, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats


PROJECT = Project(id="p-cad", identifier="CAD", name="Cadenza")


class FakePlane:
    """Plane's work items, with its 409 on a taken external id (the race a retried push can meet)."""

    def __init__(self, *, race: bool = False) -> None:
        self.items: list[WorkItem] = []
        self.created: list[NewWorkItem] = []
        self.race = race  # another push created the item between our lookup and our create

    def _item(self, new: NewWorkItem) -> WorkItem:
        return WorkItem(
            id=f"wi-{len(self.items) + 1}",
            project=PROJECT.id,
            sequence_id=30 + len(self.items) + 1,
            name=new.name,
            description_html=new.description_html,
            external_source=new.external_source,
            external_id=new.external_id,
            created_at=NOW,
        )

    async def projects(self) -> list[Project]:
        return [PROJECT]

    async def find_work_item(self, project_id: str, source: str, external_id: str) -> WorkItem | None:
        if self.race:
            return None
        return next(
            (i for i in self.items if (i.external_source, i.external_id) == (source, external_id)), None
        )

    async def create_work_item(self, project_id: str, item: NewWorkItem) -> WorkItem:
        taken = next((i for i in self.items if i.external_id == item.external_id), None)
        if taken is not None:
            raise PlaneConflict("external id taken", existing_id=taken.id)
        self.created.append(item)
        created = self._item(item)
        self.items.append(created)
        return created


class MemoryExports:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def put_best_effort(self, key: str, data: bytes, content_type: str = "") -> bool:
        self.files[key] = data
        return True


class World:
    """One test's world: the store, Plane, storage and the checkpointer outlive any one context."""

    def __init__(self, *answers: AIMessage, bugs: bool = False, race: bool = False) -> None:
        self.model = RecordingModel(messages=iter(answers))
        self.store = MemoryStore(bugs=bugs)
        self.plane = FakePlane(race=race)
        self.exports = MemoryExports()
        self.saver = InMemorySaver()

    def context(self) -> StoriesContext:
        """A fresh context, as after an API restart: only what is persisted carries over."""

        @asynccontextmanager
        async def plane() -> AsyncIterator[FakePlane]:
            yield self.plane

        return StoriesContext(
            router=LLMRouter(ENV, models={"local": cast(BaseChatModel, self.model)}),
            store=self.store,
            drafter=DRAFTER,
            plane=plane,
            exports=self.exports,
            checkpointer=self.saver,
            clock=lambda: NOW,
        )


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


APPROVE = ReviewDecision(action="approve")


def test_a_draft_waits_for_the_po_and_writes_nothing_to_plane() -> None:
    world = World(answer())
    outcome = run(start_story(world.context(), feature_request_id=7))

    assert (outcome.status, outcome.waiting, outcome.story_id) == ("draft", True, 1)
    assert outcome.story.evidence_ids == ("12", "11")
    assert world.store.stories[1]["thread_id"] == outcome.thread_id
    assert world.plane.items == [] and world.exports.files == {}  # hard rule 4
    stats = world.store.runs[outcome.run_id]["stats"]
    assert (stats["waiting"], stats["status"]) == (True, "draft")
    assert [s["node"] for s in stats["steps"]] == ["load_request", "draft", "review"]


def test_approved_the_story_becomes_one_plane_work_item_and_an_export() -> None:
    world = World(answer())
    drafted = run(start_story(world.context(), 7))
    outcome = run(resume_story(world.context(), drafted.story_id, APPROVE))  # a new context: a restart

    assert (outcome.status, outcome.waiting) == ("pushed", False)
    assert (outcome.plane_issue_id, outcome.plane_ref) == ("wi-1", "CAD-31")
    [created] = world.plane.created
    assert (created.external_source, created.external_id) == ("po-copilot", "story-1")
    assert created.name == "Exporter le Gantt complet en PDF"
    assert "afin que je puisse" in created.description_html and "#12, #11" in created.description_html
    export = world.exports.files["exports/stories/story-1.md"].decode()
    assert export.startswith("# Exporter le Gantt complet en PDF") and "Plane : CAD-31" in export
    assert world.store.stories[1]["status"] == "pushed"
    assert world.store.stories[1]["plane_issue_id"] == "wi-1"


def test_the_po_edits_words_not_the_evidence() -> None:
    world = World(answer())
    drafted = run(start_story(world.context(), 7))
    edited = drafted.story.model_copy(
        update={"title": "Exporter tout le Gantt en PDF A3", "evidence_ids": ("99",)}
    )
    outcome = run(
        resume_story(world.context(), drafted.story_id, ReviewDecision(action="approve", story=edited))
    )

    assert outcome.story.title == "Exporter tout le Gantt en PDF A3"
    assert outcome.story.evidence_ids == ("12", "11")  # kept as code set them
    assert world.plane.created[0].name == "Exporter tout le Gantt en PDF A3"


def test_an_edit_with_an_unknown_persona_is_refused_and_the_story_still_waits() -> None:
    world = World(answer())
    drafted = run(start_story(world.context(), 7))
    edited = drafted.story.model_copy(update={"persona_id": "pdg"})
    with pytest.raises(ValueError, match="unknown persona"):
        run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="approve", story=edited)))

    assert run(resume_story(world.context(), drafted.story_id, APPROVE)).status == "pushed"


def test_rejected_nothing_leaves_po_copilot() -> None:
    world = World(answer())
    drafted = run(start_story(world.context(), 7))
    outcome = run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="reject")))

    assert (outcome.status, outcome.waiting) == ("rejected", False)
    assert world.plane.items == [] and world.exports.files == {}
    assert world.store.stories[1]["status"] == "rejected"


def test_regenerate_drafts_again_in_the_same_story_and_waits_again() -> None:
    world = World(answer(), answer(title="Exporter le planning Gantt en PDF"))
    drafted = run(start_story(world.context(), 7))
    again = run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="regenerate")))

    assert (again.story_id, again.status, again.waiting) == (drafted.story_id, "draft", True)
    assert again.story.title == "Exporter le planning Gantt en PDF"
    assert len(world.store.stories) == 1 and world.plane.items == []
    assert run(resume_story(world.context(), drafted.story_id, APPROVE)).status == "pushed"


def test_a_story_is_decided_once() -> None:
    world = World(answer())
    drafted = run(start_story(world.context(), 7))
    run(resume_story(world.context(), drafted.story_id, APPROVE))

    with pytest.raises(NotWaiting, match="pushed"):
        run(resume_story(world.context(), drafted.story_id, APPROVE))
    assert len(world.plane.created) == 1
    with pytest.raises(StoryNotFound):
        run(resume_story(world.context(), 404, APPROVE))


def test_a_push_that_meets_its_own_work_item_does_not_create_a_second() -> None:
    world = World(answer(), race=True)  # the lookup misses, the create hits Plane's 409
    drafted = run(start_story(world.context(), 7))
    world.plane.items.append(
        world.plane._item(NewWorkItem(name="x", external_source="po-copilot", external_id="story-1"))
    )
    outcome = run(resume_story(world.context(), drafted.story_id, APPROVE))

    assert world.plane.created == [] and outcome.plane_issue_id == "wi-1"
    assert outcome.status == "pushed"


def test_a_bug_cluster_never_becomes_a_story() -> None:
    world = World(bugs=True)
    with pytest.raises(NotAStory, match="triage"):
        run(start_story(world.context(), 2))
    assert world.model.sent == [] and world.store.stories == {}
    [run_row] = world.store.runs.values()
    assert run_row["stats"]["error"].startswith("NotAStory")


def test_the_review_branches_are_drawn() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert {("review", "approve"), ("review", "reject"), ("review", "draft")} <= edges
    assert ("draft", "push_to_plane") not in edges  # no path to Plane but through the review
