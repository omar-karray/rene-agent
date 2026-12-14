"""What the story graph tells the run's work log (R7, ADR-126), offline: the draft under its request's key
until its row exists, then each step on the story with what it found, a failed step a `fail`, and the model
call that served each (the stand-in chat model is one: its calls are numbered as in the call log)."""

import asyncio
from dataclasses import replace

from langchain_core.messages import AIMessage

from app.stories.graphs.runner import start_story
from tests.stories.support.estimation import estimate_answer
from tests.stories.support.graph import World, answer, passing
from tests.support.work import MemoryWorkSink

# The drafter's own title (`answer()`): the list types it in at `draft`'s end.
TITLE = "Exporter le Gantt complet en PDF"


def test_a_draft_tells_its_request_then_its_story() -> None:
    world, sink = World(*passing()), MemoryWorkSink()
    outcome = asyncio.run(start_story(replace(world.context(), works=sink), request_id=7))

    assert sink.told() == [
        ("draft", "story", (None, "request-7"), "start", {"request_id": 7}),
        ("draft", "story", (1, "request-7"), "end", {"request_id": 7, "title": TITLE, "draft": "request-7"}),
        ("invest_critic", "story", 1, "start", {"request_id": 7}),
        ("invest_critic", "story", 1, "end", {"passed": True, "request_id": 7}),
        ("estimate", "story", 1, "start", {"request_id": 7}),
        ("estimate", "story", 1, "end", {"points": 5, "request_id": 7}),
    ]
    assert [r.call_seq for r in sink.rows if r.phase == "end"] == [1, 2, 3]  # draft, critique, estimate
    assert {(r.run_id, r.graph) for r in sink.rows} == {(outcome.run_id, "stories")}


def test_a_critique_invalid_twice_is_a_fail_and_the_story_still_reaches_the_po() -> None:
    bad = AIMessage("pas du JSON")
    world, sink = World(answer(), bad, bad, estimate_answer(8)), MemoryWorkSink()
    outcome = asyncio.run(start_story(replace(world.context(), works=sink), request_id=7))

    assert outcome.waiting
    critic = sink.told("invest_critic")
    assert critic[0][3] == "start" and critic[1][3] == "fail"
    assert critic[1][4] == {"reason": "step_failed", "error": "LLMOutputError", "request_id": 7}
    assert sink.rows[[r.step for r in sink.rows].index("invest_critic") + 1].call_seq == 3  # the retry
    assert sink.told("estimate")[-1][4] == {"points": 8, "request_id": 7}
