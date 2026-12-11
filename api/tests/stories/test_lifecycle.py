"""A story's life after its draft, rev 2 (ADR-114, plan L5.2 to L5.4), offline on the graph's fakes
(`tests/stories/support/`): several stories per request, the PO's `edit` at the review, the reject, and the
soft delete with its undo. Hard rule 4 throughout: nothing reaches Plane but through the PO's approval.

The plan's « done when » for layer 1: a second draft; an edit survives approval; reject; delete and undo. And
the checkpoint-safety test the ADR asks for: a story parked by the graph before `edit` existed resumes on
today's graph.
"""

import asyncio
from dataclasses import replace
from typing import Any

import pytest
from langgraph.graph import END, START, StateGraph

from app.stories.context import StoriesContext
from app.stories.graphs import story as story_graph
from app.stories.graphs.runner import (
    DraftInProgress,
    NotDeletable,
    NotRestorable,
    NotWaiting,
    StoryDeleted,
    StoryNotFound,
    delete_story,
    list_stories,
    restore_story,
    resume_story,
    start_story,
    waiting_story,
)
from app.stories.graphs.story import StoryState
from app.stories.model import UserStory
from app.stories.views import ReviewDecision
from tests.stories.support.graph import PROBLEMS, World, passing


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


APPROVE = ReviewDecision(action="approve")
REJECT = ReviewDecision(action="reject")


def edit(story: UserStory, **words: Any) -> ReviewDecision:
    return ReviewDecision(action="edit", story=story.model_copy(update=words))


# ── Several stories per request (L5.2) ──────────────────────────────────────────────────────────────


def test_another_story_is_drafted_beside_the_waiting_one() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    first = run(start_story(world.context(), 7))
    again = run(start_story(world.context(), 7))  # asked again, as before: the waiting draft comes back
    assert again.story_id == first.story_id and len(world.store.records) == 1

    second = run(start_story(world.context(), 7, another=True))

    assert (second.story_id, second.waiting) == (2, True)
    assert second.story.title == "Exporter le planning Gantt en A3"
    waiting = run(list_stories(world.context(), "draft", 7))
    assert [(s.story_id, s.waiting) for s in waiting] == [(2, True), (1, True)]  # both wait, newest first
    assert world.plane.items == []


def test_two_asks_for_another_at_once_still_make_one_draft() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    run(start_story(world.context(), 7))

    async def twice() -> list[Any]:
        ask = start_story(world.context(), 7, another=True)
        return list(await asyncio.gather(ask, start_story(world.context(), 7, another=True)))

    first, second = run(twice())
    assert first.story_id == second.story_id == 2 and len(world.store.records) == 2


# ── The PO's edit at the review (L5.3) ──────────────────────────────────────────────────────────────


def test_an_edit_waits_again_sends_nothing_and_survives_the_approval() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))

    edited = run(
        resume_story(world.context(), drafted.story_id, edit(drafted.story, title="Le Gantt en PDF A3"))
    )

    assert (edited.status, edited.waiting, edited.story.title) == ("draft", True, "Le Gantt en PDF A3")
    assert world.plane.items == [] and world.exports.files == {}  # hard rule 4: an edit is not a send
    assert world.store.records[1].story.title == "Le Gantt en PDF A3"
    assert edited.invest is not None and edited.invest.stale  # about René's text, not the PO's
    assert edited.estimate is not None and edited.estimate.stale
    assert world.store.events[-1] == ("story.edited", 1)

    pushed = run(resume_story(world.context(), drafted.story_id, APPROVE))  # approved as it stands

    assert (pushed.status, pushed.story.title) == ("pushed", "Le Gantt en PDF A3")
    assert world.plane.created[0].name == "Le Gantt en PDF A3"  # the edit lived in the thread's state


def test_an_edit_keeps_codes_evidence() -> None:
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    decision = edit(drafted.story, evidence_ids=("99",), evidence_needs=(), problem="Autre", module="api")

    edited = run(resume_story(world.context(), drafted.story_id, decision))

    assert edited.story.evidence_ids == drafted.story.evidence_ids
    assert edited.story.evidence_needs == drafted.story.evidence_needs
    assert (edited.story.problem, edited.story.module) == (PROBLEMS[0], "gantt")
    assert edited.story == drafted.story  # only code's fields were touched: the text is René's still
    assert edited.invest is not None and not edited.invest.stale


def test_two_edits_then_a_regenerate_drafts_anew() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    drafted = run(start_story(world.context(), 7))
    run(resume_story(world.context(), 1, edit(drafted.story, title="Premier titre de la PO")))
    run(resume_story(world.context(), 1, edit(drafted.story, title="Second titre de la PO")))

    again = run(resume_story(world.context(), 1, ReviewDecision(action="regenerate")))

    assert (again.story_id, again.waiting, again.story.title) == (1, True, "Exporter le planning Gantt en A3")
    assert again.invest is not None and not again.invest.stale


def test_an_edit_comes_with_the_story_and_an_unknown_persona_is_refused() -> None:
    with pytest.raises(ValueError, match="edited story"):
        ReviewDecision(action="edit")
    world = World(*passing())
    drafted = run(start_story(world.context(), 7))
    with pytest.raises(ValueError, match="unknown persona"):
        run(resume_story(world.context(), 1, edit(drafted.story, persona_id="pdg")))
    assert run(waiting_story(world.context(), 1))[1]  # still waiting


def test_a_story_parked_before_edit_existed_resumes_on_todays_graph() -> None:
    """Checkpoint safety (ADR-114): a thread the beta parked at `review` with the graph of before rev 2 is
    edited, then approved, on today's graph."""
    world = World(*passing())

    def graph_before_rev2() -> StateGraph[StoryState, StoriesContext, StoryState, StoryState]:
        g = StateGraph(StoryState, context_schema=StoriesContext)
        for name in ("load_request", "draft", "invest_critic", "revise", "estimate", "review", "approve"):
            g.add_node(name, getattr(story_graph, name))
        for name in ("push_to_plane", "export", "reject"):
            g.add_node(name, getattr(story_graph, name))
        g.add_edge(START, "load_request")
        g.add_edge("load_request", "draft")
        g.add_edge("draft", "invest_critic")
        g.add_conditional_edges("invest_critic", story_graph.after_critic, ["revise", "estimate"])
        g.add_conditional_edges("revise", story_graph.after_revise, ["invest_critic", "estimate"])
        g.add_edge("estimate", "review")
        old_routes = {"approve": "approve", "reject": "reject", "regenerate": "draft"}
        g.add_conditional_edges(
            "review", lambda s: old_routes[s["decision"]["action"]], list(old_routes.values())
        )
        g.add_edge("approve", "push_to_plane")
        g.add_edge("push_to_plane", "export")
        g.add_edge("export", END)
        g.add_edge("reject", END)
        return g

    async def park() -> None:
        ctx = world.context()
        llm = await ctx.router.for_graph("stories")
        old = graph_before_rev2().compile(checkpointer=world.saver)
        config: Any = {"configurable": {"thread_id": "story-parked"}}
        state: StoryState = {"request_id": 7, "thread_id": "story-parked", "batch_run_id": None}
        await old.ainvoke(state, config, context=replace(ctx, router=llm, run_id=1))

    run(park())
    drafted = world.store.records[1]
    assert run(waiting_story(world.context(), 1))[1]

    run(resume_story(world.context(), 1, edit(drafted.story, title="Titre posé par la PO")))
    pushed = run(resume_story(world.context(), 1, APPROVE))
    assert (pushed.status, world.plane.created[0].name) == ("pushed", "Titre posé par la PO")


# ── Reject (L5.4) ───────────────────────────────────────────────────────────────────────────────────


def test_a_rejected_story_is_decided_and_a_new_one_can_follow_beside_it() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    run(start_story(world.context(), 7))
    rejected = run(resume_story(world.context(), 1, REJECT))
    assert (rejected.status, rejected.waiting) == ("rejected", False)
    with pytest.raises(NotWaiting):
        run(resume_story(world.context(), 1, edit(rejected.story, title="Trop tard pour ça")))

    assert run(start_story(world.context(), 7)).story_id == 2
    assert world.plane.items == []


# ── Delete and undo (L5.4) ──────────────────────────────────────────────────────────────────────────


def test_a_deleted_draft_leaves_every_list_and_is_refused_a_decision() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    run(start_story(world.context(), 7))

    deleted = run(delete_story(world.context(), 1))

    assert deleted.deleted_at is not None and deleted.status == "draft"
    assert world.store.events[-1] == ("story.deleted", 1)
    assert run(list_stories(world.context())) == []
    assert run(world.store.rejected_request_ids()) == set()
    assert run(waiting_story(world.context(), 1))[1] is False  # its thread parked, waiting for nothing
    with pytest.raises(StoryDeleted):
        run(resume_story(world.context(), 1, APPROVE))
    assert world.plane.items == []
    assert run(start_story(world.context(), 7)).story_id == 2  # the request has no waiting draft left


def test_undo_gives_the_draft_back_waiting_where_it_stood() -> None:
    world = World(*passing())
    run(start_story(world.context(), 7))
    run(delete_story(world.context(), 1))
    assert run(delete_story(world.context(), 1)).deleted_at is not None  # again: nothing more happens
    assert world.store.events.count(("story.deleted", 1)) == 1

    restored = run(restore_story(world.context(), 1))

    assert restored.deleted_at is None
    assert world.store.events[-1] == ("story.restored", 1)  # heard by René (rev 2 layer 2, L7.1)
    assert [(s.story_id, s.waiting) for s in run(list_stories(world.context()))] == [(1, True)]
    assert run(resume_story(world.context(), 1, APPROVE)).status == "pushed"


def test_a_rejected_story_can_be_deleted_and_no_longer_counts_as_the_requests_rejection() -> None:
    world = World(*passing())
    run(start_story(world.context(), 7))
    run(resume_story(world.context(), 1, REJECT))
    assert run(world.store.rejected_request_ids()) == {7}

    run(delete_story(world.context(), 1))

    assert run(world.store.rejected_request_ids()) == set()


def test_a_story_approved_or_sent_is_never_deleted() -> None:
    world = World(*passing(), fail_next=1)
    run(start_story(world.context(), 7))
    approved = run(resume_story(world.context(), 1, APPROVE))  # the push failed: approved, to send again
    assert (approved.status, approved.push_error is not None) == ("approved", True)
    assert world.store.events[-1] == ("story.push_failed", 1)
    with pytest.raises(NotDeletable, match="approved"):
        run(delete_story(world.context(), 1))

    world2 = World(*passing())
    run(start_story(world2.context(), 7))
    run(resume_story(world2.context(), 1, APPROVE))
    with pytest.raises(NotDeletable, match="sent to Plane as wi-1"):
        run(delete_story(world2.context(), 1))
    assert world2.store.records[1].deleted_at is None


def test_a_story_whose_request_was_deleted_stays_deleted_sans_demande() -> None:
    world = World(*passing())
    run(start_story(world.context(), 7))
    run(delete_story(world.context(), 1))
    world.store.request_gone(7)  # the request merged or deleted after it (`ON DELETE SET NULL`)

    record, waiting = run(waiting_story(world.context(), 1))  # still read by id, without a crash
    assert (record.request_id, waiting) == (None, False)
    with pytest.raises(NotRestorable):
        run(restore_story(world.context(), 1))
    assert run(list_stories(world.context())) == []


def test_a_story_still_being_drafted_is_refused_deletion_until_it_waits() -> None:
    world = World(*passing(), *passing(title="Exporter le planning Gantt en A3"))
    run(start_story(world.context(), 7))  # an older draft of the request, waiting: deletable throughout
    saved = world.store.update_story

    async def scenario() -> None:
        gate, written = asyncio.Event(), asyncio.Event()

        async def held(story_id: int, **values: Any) -> None:
            if story_id == 2 and values.get("invest") is not None:  # the second draft's row exists
                written.set()
                await gate.wait()
            await saved(story_id, **values)

        world.store.update_story = held  # type: ignore[method-assign]
        drafting = asyncio.create_task(start_story(world.context(), 7, another=True))
        await written.wait()
        with pytest.raises(DraftInProgress, match="still being drafted"):
            await delete_story(world.context(), 2)
        assert world.store.records[2].deleted_at is None
        assert (await delete_story(world.context(), 1)).deleted_at is not None  # the waiting one: deleted
        gate.set()
        landed = await drafting
        assert (landed.story_id, landed.waiting) == (2, True)
        assert (await delete_story(world.context(), 2)).deleted_at is not None  # it waits now: deletable

    run(scenario())


def test_an_unknown_story_is_not_found() -> None:
    world = World()
    with pytest.raises(StoryNotFound):
        run(delete_story(world.context(), 99))
    with pytest.raises(StoryNotFound):
        run(restore_story(world.context(), 99))


def test_the_graph_draws_its_edit_loop() -> None:
    drawn = story_graph.GRAPH.get_graph()
    assert "apply_edit" in drawn.nodes
    edges = {(e.source, e.target) for e in drawn.edges}
    assert {("review", "apply_edit"), ("apply_edit", "review")} <= edges
    assert ("apply_edit", "push_to_plane") not in edges and ("apply_edit", "approve") not in edges
