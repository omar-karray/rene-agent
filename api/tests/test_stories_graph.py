"""The `stories` graph (T6.2 to T6.4): draft, critique and revise (at most twice), estimate, pause for the
PO, then push to Plane once, offline (fake chat model, `FakeEmbedder`, in-memory checkpointer). Hard rule 4:
no write to Plane without the PO's decision."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.connectors.plane import NewWorkItem, PlaneConflict, Project, WorkItem
from app.core.embeddings import FakeEmbedder
from app.core.llm import LLMRouter
from app.domain.estimation import Estimate
from app.domain.invest import InvestVerdict
from app.domain.story import UserStory
from app.graphs import stories
from app.graphs.stories import (
    GRAPH,
    NotAStory,
    NotWaiting,
    ReviewDecision,
    StoriesContext,
    StoriesState,
    StoryNotFound,
    build_graph,
    list_stories,
    resume_story,
    start_story,
)
from app.graphs.stories_critic import StoryCritic
from app.graphs.stories_draft import StoryDrafter
from app.graphs.stories_estimate import StoryEstimator
from app.graphs.stories_store import (
    RequestForStory,
    Status,
    StepFailure,
    StoryRecord,
    StoryRow,
    invest_passed,
)
from app.provenance import RunRow, drafting_run
from app.seed.world import load_world
from tests.test_calls import ENV
from tests.test_stories_critic import critique
from tests.test_stories_draft import REQUEST, RecordingModel, answer
from tests.test_stories_estimate import estimate_answer

WORLD = load_world()
DRAFTER = StoryDrafter.from_world(WORLD)
CRITIC = StoryCritic.from_world(WORLD)
EMBEDDER = FakeEmbedder(dimension=256)
NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


class MemoryStore:
    def __init__(self, *, bugs: bool = False) -> None:
        self.bugs = bugs
        self.stories: dict[int, dict[str, Any]] = {}
        self.runs: dict[int, dict[str, Any]] = {}

    async def request(self, request_id: int) -> RequestForStory:
        return RequestForStory(request_id=request_id, request=REQUEST, bugs=self.bugs)

    async def create_story(self, request_id: int, thread_id: str, story: UserStory) -> int:
        story_id = len(self.stories) + 1
        self.stories[story_id] = {
            "request_id": request_id,
            "thread_id": thread_id,
            "status": "draft",
            "story": story,
            "plane_issue_id": None,
            "points": None,
            "invest": None,
            "estimate": None,
        }
        return story_id

    async def update_story(
        self,
        story_id: int,
        *,
        story: UserStory | None = None,
        status: Status | None = None,
        plane_issue_id: str | None = None,
        invest: InvestVerdict | StepFailure | None = None,
        estimate: Estimate | StepFailure | None = None,
        points: int | None = None,
        clear_assessment: bool = False,
    ) -> None:
        row = self.stories[story_id]
        if clear_assessment:
            row |= {"invest": None, "estimate": None, "points": None}
        changes = {
            "story": story,
            "status": status,
            "plane_issue_id": plane_issue_id,
            "invest": invest,
            "estimate": estimate,
            "points": points,
        }
        row |= {k: v for k, v in changes.items() if v is not None}

    async def get_story(self, story_id: int) -> StoryRecord | None:
        row = self.stories.get(story_id)
        return None if row is None else StoryRecord(id=story_id, **row)

    async def list_stories(
        self, status: Status | None = None, request_id: int | None = None
    ) -> list[StoryRow]:
        return [
            StoryRow(
                id=story_id,
                request_id=row["request_id"],
                thread_id=row["thread_id"],
                title=row["story"].title,
                status=row["status"],
                points=row["points"],
                invest_passed=invest_passed(
                    row["invest"].model_dump() if isinstance(row["invest"], InvestVerdict) else None
                ),
                plane_issue_id=row["plane_issue_id"],
            )
            for story_id, row in sorted(self.stories.items(), reverse=True)
            if (status is None or row["status"] == status)
            and (request_id is None or row["request_id"] == request_id)
        ]

    async def start_run(self, provider: str, model: str) -> int:
        self.runs[len(self.runs) + 1] = {"graph": "stories", "provider": provider, "model": model}
        return len(self.runs)

    async def finish_run(self, run_id: int, stats: dict[str, Any]) -> None:
        self.runs[run_id]["stats"] = stats

    async def drafting_run(self, story_id: int) -> RunRow | None:
        rows = [
            RunRow(
                id=run_id,
                graph=row["graph"],
                provider=row["provider"],
                model=row["model"],
                started_at=NOW,
                finished_at=NOW if "stats" in row else None,
                stats=row.get("stats", {}),
            )
            for run_id, row in self.runs.items()
        ]
        return drafting_run(rows, story_id)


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
        self.estimator = StoryEstimator.from_world(WORLD, lambda: EMBEDDER)

    def context(self) -> StoriesContext:
        """A fresh context, as after an API restart: only what is persisted carries over."""

        @asynccontextmanager
        async def plane() -> AsyncIterator[FakePlane]:
            yield self.plane

        return StoriesContext(
            router=LLMRouter(ENV, models={"local": cast(BaseChatModel, self.model)}),
            store=self.store,
            drafter=DRAFTER,
            critic=CRITIC,
            estimator=self.estimator,
            plane=plane,
            exports=self.exports,
            checkpointer=self.saver,
        )


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


APPROVE = ReviewDecision(action="approve")


def passing(**draft_changes: Any) -> tuple[AIMessage, ...]:
    """The model's answers for a draft whose first critique passes: draft, critique, estimate (3 calls)."""
    return answer(**draft_changes), critique(), estimate_answer(5)


def test_a_draft_waits_for_the_po_and_writes_nothing_to_plane() -> None:
    world = World(*passing())
    outcome = run(start_story(world.context(), request_id=7))

    assert (outcome.status, outcome.waiting, outcome.story_id) == ("draft", True, 1)
    assert outcome.story.evidence_ids == ("12", "11")
    assert world.store.stories[1]["thread_id"] == outcome.thread_id
    assert world.plane.items == [] and world.exports.files == {}  # hard rule 4
    stats = world.store.runs[outcome.run_id]["stats"]
    assert (stats["waiting"], stats["status"]) == (True, "draft")
    assert [s["node"] for s in stats["steps"]] == [
        "load_request",
        "draft",
        "invest_critic",
        "estimate",
        "review",
    ]


def test_approved_the_story_becomes_one_plane_work_item_and_an_export() -> None:
    world = World(*passing())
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
    world = World(*passing())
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
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    edited = drafted.story.model_copy(update={"persona_id": "pdg"})
    with pytest.raises(ValueError, match="unknown persona"):
        run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="approve", story=edited)))

    assert run(resume_story(world.context(), drafted.story_id, APPROVE)).status == "pushed"


def test_rejected_nothing_leaves_po_copilot() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    outcome = run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="reject")))

    assert (outcome.status, outcome.waiting) == ("rejected", False)
    assert world.plane.items == [] and world.exports.files == {}
    assert world.store.stories[1]["status"] == "rejected"


def test_regenerate_drafts_again_in_the_same_story_and_waits_again() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en PDF"))
    drafted = run(start_story(world.context(), 7))
    again = run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="regenerate")))

    assert (again.story_id, again.status, again.waiting) == (drafted.story_id, "draft", True)
    assert again.story.title == "Exporter le planning Gantt en PDF"
    assert len(world.store.stories) == 1 and world.plane.items == []
    assert run(resume_story(world.context(), drafted.story_id, APPROVE)).status == "pushed"


def test_a_story_is_decided_once() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    run(resume_story(world.context(), drafted.story_id, APPROVE))

    with pytest.raises(NotWaiting, match="pushed"):
        run(resume_story(world.context(), drafted.story_id, APPROVE))
    assert len(world.plane.created) == 1
    with pytest.raises(StoryNotFound):
        run(resume_story(world.context(), 404, APPROVE))


def test_a_push_that_meets_its_own_work_item_does_not_create_a_second() -> None:
    world = World(*passing(), race=True)  # the lookup misses, the create hits Plane's 409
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
    assert ("draft", "review") not in edges  # no review without the critic and the estimate


# ── INVEST critic, revise loop, estimate (T6.2, T6.3) ───────────────────────────────────────────────

KO = {"level": "ko", "reason": "Un critère ne se vérifie pas.", "fix": None}  # refused: a ko needs a fix
REVISED = "Exporter le Gantt complet en PDF A3"


def node_runs(world: World, run_id: int) -> dict[str, int]:
    """How many times each node ran, as the run's recorded steps say (the loop shows here)."""
    return {step["node"]: step["runs"] for step in world.store.runs[run_id]["stats"]["steps"]}


def assert_row_matches(world: World, story_id: int, state: dict[str, Any]) -> None:
    """The story row holds what the thread holds: text, verdict (or its failure), estimate and points."""
    row = world.store.stories[story_id]
    assert row["story"].model_dump(mode="json") == state["story"]
    verdict, estimate = row["invest"], row["estimate"]
    if state.get("critique") is not None:
        assert verdict.model_dump(mode="json") == state["critique"]
    else:
        assert verdict is None or (isinstance(verdict, StepFailure) and state.get("invest_failure"))
    if state.get("estimate") is not None:
        assert estimate.model_dump(mode="json") == state["estimate"]
        assert row["points"] == state["estimate"]["points"]
    else:
        assert row["points"] is None
        assert estimate is None or (isinstance(estimate, StepFailure) and state.get("estimate_failure"))


def test_three_calls_when_the_first_critique_passes() -> None:
    world = World(*passing())
    outcome = run(start_story(world.context(), 7))

    assert len(world.model.sent) == 3
    assert outcome.invest is not None and outcome.estimate is not None
    assert (outcome.invest.passed, outcome.invest.revisions, outcome.invest.max_revisions) == (True, 0, 2)
    assert [c.key for c in outcome.invest.criteria] == [
        "independent",
        "negotiable",
        "valuable",
        "estimable",
        "small",
        "testable",
    ]
    assert (outcome.estimate.points, outcome.estimate.split_suggested) == (5, False)
    assert len(outcome.estimate.comparisons) == 5  # one per reference shown
    row = world.store.stories[1]
    assert (row["invest"], row["estimate"], row["points"]) == (outcome.invest, outcome.estimate, 5)
    stats = world.store.runs[outcome.run_id]["stats"]
    assert (stats["revisions"], stats["invest_passed"], stats["points"]) == (0, True, 5)
    assert stats["failures"] == {}


def test_the_review_shows_the_po_the_verdict_and_the_estimate() -> None:
    world = World(*passing())
    outcome = run(start_story(world.context(), 7))
    config: Any = {"configurable": {"thread_id": outcome.thread_id}}
    snapshot = run(build_graph().compile(checkpointer=world.saver).aget_state(config))

    [pause] = snapshot.interrupts
    assert set(pause.value) == {"story_id", "story", "invest", "estimate"}
    assert pause.value["invest"]["passed"] is True and pause.value["estimate"]["points"] == 5


def test_five_calls_when_a_ko_is_revised_then_passes() -> None:
    world = World(answer(), critique(testable="ko"), answer(title=REVISED), critique(), estimate_answer(5))
    outcome = run(start_story(world.context(), 7))

    assert len(world.model.sent) == 5
    assert node_runs(world, outcome.run_id) == {
        "load_request": 1,
        "draft": 1,
        "invest_critic": 2,
        "revise": 1,
        "estimate": 1,
        "review": 1,
    }
    assert outcome.story.title == REVISED and world.store.stories[1]["story"].title == REVISED
    assert outcome.invest is not None and (outcome.invest.passed, outcome.invest.revisions) == (True, 1)
    revise_prompt = str(world.model.sent[2][-1].content)
    assert "testable [ko]" in revise_prompt and "Correction : Corriger testable" in revise_prompt
    estimate_prompt = str(world.model.sent[4][-1].content)
    assert REVISED in estimate_prompt  # the revised text is what gets estimated


def test_seven_calls_when_the_story_stays_ko_then_it_reaches_the_po_not_passed() -> None:
    ko = critique(small="ko")
    world = World(
        *(answer(), ko, answer(title=REVISED), ko, answer(title="Exporter le Gantt en PDF"), ko),
        estimate_answer(5),
    )
    outcome = run(start_story(world.context(), 7))

    assert len(world.model.sent) == 7 and outcome.waiting
    runs = node_runs(world, outcome.run_id)
    assert (runs["invest_critic"], runs["revise"], runs["estimate"]) == (3, 2, 1)  # the loop is bounded
    assert outcome.invest is not None and (outcome.invest.passed, outcome.invest.revisions) == (False, 2)
    assert outcome.estimate is not None and outcome.estimate.points == 5
    assert world.store.runs[outcome.run_id]["stats"]["revisions"] == 2


def test_each_node_leaves_the_row_matching_the_state() -> None:
    world = World(answer(), critique(testable="ko"), answer(title=REVISED), critique(), estimate_answer(5))
    ctx = world.context()
    graph = build_graph().compile(checkpointer=world.saver)
    config: Any = {"configurable": {"thread_id": "story-t"}}

    async def walk() -> int:
        seen = 0
        start: Any = {"request_id": 7, "thread_id": "story-t"}
        async for state in graph.astream(start, config, context=ctx, stream_mode="values"):
            if "story_id" in state:
                assert_row_matches(world, state["story_id"], state)
                seen += 1
        return seen

    assert run(walk()) >= 5  # after draft, critic, revise, critic, estimate


def test_a_critique_that_fails_never_orphans_the_story() -> None:
    bad = critique(testable=KO)
    world = World(answer(), bad, bad, estimate_answer(5))
    outcome = run(start_story(world.context(), 7))

    assert (outcome.status, outcome.waiting) == ("draft", True)
    assert outcome.invest is None and outcome.invest_failure is not None
    assert outcome.invest_failure.startswith("LLMOutputError") and "correction" in outcome.invest_failure
    assert outcome.estimate is not None  # estimated anyway: there is no verdict to revise against
    assert isinstance(world.store.stories[1]["invest"], StepFailure)
    assert world.store.runs[outcome.run_id]["stats"]["failures"].keys() == {"invest_critic"}


def test_a_revision_that_fails_keeps_the_text_and_goes_on_to_the_estimate() -> None:
    refused = answer(persona="x"), answer(persona="y")
    world = World(answer(), critique(small="ko"), *refused, estimate_answer(5))
    outcome = run(start_story(world.context(), 7))

    assert outcome.waiting and outcome.story.title == "Exporter le Gantt complet en PDF"  # the drafted text
    assert outcome.invest is not None and outcome.invest.revise_failure is not None
    assert (outcome.invest.passed, outcome.invest.revisions) == (False, 0)
    assert node_runs(world, outcome.run_id)["invest_critic"] == 1  # no second critique of the same text
    assert world.store.stories[1]["invest"] == outcome.invest


def test_an_estimate_lost_on_the_last_call_still_reaches_the_po() -> None:
    world = World(answer(), critique())  # no answer left: the provider is gone at the estimate
    outcome = run(start_story(world.context(), 7))

    assert (outcome.status, outcome.waiting) == ("draft", True)
    assert outcome.estimate is None and (outcome.estimate_failure or "").startswith("LLMUnavailable")
    row = world.store.stories[1]
    assert isinstance(row["estimate"], StepFailure) and row["points"] is None
    approved = run(resume_story(world.context(), outcome.story_id, APPROVE))
    assert approved.status == "pushed" and "Estimation" not in world.plane.created[0].description_html


def test_a_resume_makes_no_model_call() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    run(resume_story(world.context(), drafted.story_id, APPROVE))
    assert len(world.model.sent) == 3


def test_regenerate_starts_the_loop_again_and_clears_the_previous_assessment() -> None:
    bad = critique(testable=KO)
    world = World(
        answer(),
        critique(testable="ko"),
        answer(title=REVISED),
        critique(),
        estimate_answer(5),  # first draft: one revision, 5 points
        answer(title="Exporter le planning Gantt en PDF"),
        bad,
        bad,  # the new text's critique fails
        # and the provider is gone at its estimate
    )
    drafted = run(start_story(world.context(), 7))
    assert drafted.invest is not None and drafted.invest.revisions == 1
    again = run(resume_story(world.context(), drafted.story_id, ReviewDecision(action="regenerate")))

    assert again.waiting and again.story.title == "Exporter le planning Gantt en PDF"
    assert again.invest is None and again.estimate is None  # nothing carried over from the old text
    row = world.store.stories[1]
    assert row["points"] is None and isinstance(row["invest"], StepFailure)
    assert world.store.runs[again.run_id]["stats"]["revisions"] == 0


def test_edits_make_the_verdict_and_the_estimate_stale() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    edited = drafted.story.model_copy(update={"title": "Exporter tout le Gantt en PDF A3"})
    outcome = run(
        resume_story(world.context(), drafted.story_id, ReviewDecision(action="approve", story=edited))
    )

    assert outcome.invest is not None and outcome.invest.stale
    assert outcome.estimate is not None and outcome.estimate.stale
    row = world.store.stories[1]
    assert row["invest"].stale and row["estimate"].stale and row["points"] == 5
    assert "Estimée avant les modifications de la PO." in world.plane.created[0].description_html


def test_approving_the_text_as_reviewed_keeps_them_current() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    same = ReviewDecision(action="approve", story=drafted.story)
    outcome = run(resume_story(world.context(), drafted.story_id, same))
    assert outcome.invest is not None and not outcome.invest.stale
    assert outcome.estimate is not None and not outcome.estimate.stale


def test_the_plane_description_and_the_export_carry_the_estimate() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    run(resume_story(world.context(), drafted.story_id, APPROVE))

    line = (
        "Estimation : 5 points, relative aux stories de référence (comparable à BL-03 ; plus grosse que "
        "BL-01, BL-02 ; plus petite que BL-04, BL-05)."
    )
    assert f"<p>{line}</p>" in world.plane.created[0].description_html
    assert line in world.exports.files["exports/stories/story-1.md"].decode()


def test_a_thread_paused_before_t6_still_resumes_to_plane() -> None:
    """A thread checkpointed by the T6.4 graph (draft → review, no critique or estimate keys) resumes in this
    graph: `review` exists in both, and every node after it reads the new keys with `.get()`."""
    world = World(answer())

    async def old_draft(state: StoriesState, runtime: Any) -> StoriesState:
        drafted = await DRAFTER.draft(runtime.context.router, REQUEST)
        story_id = await world.store.create_story(7, state["thread_id"], drafted.story)
        return {"story_id": story_id, "story": drafted.story.model_dump(mode="json"), "status": "draft"}

    old = StateGraph(StoriesState, context_schema=StoriesContext)
    old.add_node("load_request", stories.load_request)
    old.add_node("draft", old_draft)
    old.add_node("review", stories.review)
    old.add_edge(START, "load_request")
    old.add_edge("load_request", "draft")
    old.add_edge("draft", "review")
    old.add_edge("review", END)
    start: Any = {"request_id": 7, "thread_id": "story-old"}
    config: Any = {"configurable": {"thread_id": "story-old"}}
    run(old.compile(checkpointer=world.saver).ainvoke(start, config, context=world.context()))

    outcome = run(resume_story(world.context(), 1, APPROVE))
    assert (outcome.status, outcome.plane_ref) == ("pushed", "CAD-31")
    assert outcome.invest is None and outcome.estimate is None
    assert "Estimation" not in world.plane.created[0].description_html


def test_the_critic_loop_is_drawn() -> None:
    edges = {(e.source, e.target) for e in GRAPH.get_graph().edges}
    assert {
        ("draft", "invest_critic"),
        ("invest_critic", "revise"),
        ("invest_critic", "estimate"),
        ("revise", "invest_critic"),
        ("revise", "estimate"),
        ("estimate", "review"),
    } <= edges


def test_the_story_list_is_newest_first_and_says_which_wait() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en PDF"))
    first = run(start_story(world.context(), 7))
    run(start_story(world.context(), 8))
    run(resume_story(world.context(), first.story_id, ReviewDecision(action="reject")))

    rows = run(list_stories(world.context()))
    assert [(r.story_id, r.status, r.waiting, r.points, r.invest_passed) for r in rows] == [
        (2, "draft", True, 5, True),
        (1, "rejected", False, 5, True),
    ]
    assert [r.story_id for r in run(list_stories(world.context(), "draft"))] == [2]
