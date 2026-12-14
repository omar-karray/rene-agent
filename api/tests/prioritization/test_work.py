"""What the prioritize graph tells the run's work log (R7, ADR-126), offline: each request as it is assessed,
proposed a ceiling and explained, with the codes code stores; an assessment invalid twice is a `fail`."""

from dataclasses import replace

import pytest

from app.prioritization.graphs import runner
from app.prioritization.judging.schema import ImpactAnswer
from tests.prioritization.support.judging import ScriptedModel, assess_answer, context, need, request
from tests.support.work import MemoryWorkSink

pytestmark = pytest.mark.anyio

SMS = request(1, "Rappels par SMS", [need(1, 10, "A", "smb"), need(2, 11, "B", "mid")])
FAX = request(2, "Envoi des plannings par télécopie", [need(3, 12, "C", "enterprise")])


async def test_each_request_judged_is_told_with_its_codes() -> None:
    model = ScriptedModel({ImpactAnswer: [assess_answer(("high", "S", None)), {}, {}]})
    sink = MemoryWorkSink()
    await runner.run_prioritization(replace(context([SMS, FAX], model), works=sink))

    assert sink.told() == [
        ("assess_impact", "request", 1, "start", {}),
        ("assess_impact", "request", 1, "end", {"impact": "high", "effort": "S"}),
        ("assess_impact", "request", 2, "start", {}),
        ("assess_impact", "request", 2, "fail", {"reason": "invalid_twice"}),
        ("propose_moscow", "request", 1, "start", {}),
        ("propose_moscow", "request", 1, "end", {"category": "should"}),
        ("explain_ranks", "request", 1, "start", {}),
        ("explain_ranks", "request", 1, "end", {"cited": 1}),
    ]
    assert {r.graph for r in sink.rows} == {"prioritize"}
