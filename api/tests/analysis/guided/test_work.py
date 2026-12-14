"""What a step of the guided session tells the work log (R7, ADR-126), offline: under the step's own run
(graph `guided_analysis`), the same steps as the automated run on its feedback, then each need placed and
the request René wrote for the PO to decide (a draft: nothing is saved before the PO's answer)."""

from dataclasses import replace

import pytest

from tests.analysis.support.guided import World
from tests.support.work import MemoryWorkSink

# The one-proposal-at-a-time path (before ADR-127), kept for the sessions parked on one of its cards.
pytestmark = pytest.mark.usefixtures("one_proposal_path")


def test_the_first_step_tells_its_feedback_its_need_and_the_request_written() -> None:
    world, sink = World(), MemoryWorkSink()
    world.ctx = replace(world.ctx, analysis=replace(world.ctx.analysis, works=sink))
    view = world.start()

    assert view.proposal_id is not None
    [need] = world.need_of(1)
    assert sink.told("read_feedback", "check_readings")[:2] == [
        ("read_feedback", "feedback", 1, "start", {}),
        ("read_feedback", "feedback", 1, "end", {"needs": 1, "bugs": 0}),
    ]
    assert [row[3] for row in sink.told("judge_needs")] == ["start", "end"]
    placed = sink.told("place_needs", "write_requests")
    assert placed[0] == ("place_needs", "need", need, "start", {"feedback_id": 1})
    assert placed[1][:4] == ("write_requests", "request", (None, f"feature-{need}"), "start")
    assert placed[2][:4] == ("write_requests", "request", (None, f"feature-{need}"), "end")
    assert placed[3] == ("place_needs", "need", need, "end", {"feedback_id": 1, "draft": f"feature-{need}"})
    assert {(r.run_id, r.graph) for r in sink.rows} == {(view.run_id, "guided_analysis")}
    assert not [r for r in sink.rows if r.outcome.get("reason") == "unfinished"]
