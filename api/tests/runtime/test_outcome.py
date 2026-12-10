"""The end-of-run outcome summary (TC.9): Analysis and Prioritize keep one in their run's stats when their
context has a source, and a source that fails never fails the run. Offline: the graph tests' fakes."""

from dataclasses import replace

import pytest

from app.domain.run_outcome import PrioritizeOutcome, parse_outcome
from app.prioritization.graphs.runner import run_prioritization
from app.runtime.outcome import RETRY_MARKER, DataState
from tests.prioritization.support.fakes import MemoryRunStore
from tests.prioritization.support.judging import ScriptedModel, context, need, request

pytestmark = pytest.mark.anyio

STATE = DataState(themes=2, requests={"feature": 1, "bug": 1}, bugs_by_severity={"S2": 1}, read=9, unthemed=1)


class FakeSource:
    def __init__(self, *, broken: bool = False) -> None:
        self.broken = broken
        self.asked: list[int] = []

    async def data_state(self) -> DataState:
        if self.broken:
            raise RuntimeError("database gone")
        return STATE

    async def retries(self, run_id: int) -> int:
        self.asked.append(run_id)
        return 3


def test_a_retry_is_recognised_by_the_opening_of_the_retry_prompt() -> None:
    assert RETRY_MARKER.startswith("Ta réponse précédente")
    assert "{" not in RETRY_MARKER


async def test_a_prioritize_run_keeps_its_plan_by_title_with_the_bugs_set_aside() -> None:
    runs = MemoryRunStore()
    sms = request(1, "Rappels par SMS", [need(1, 10, "A", "smb"), need(2, 11, "B", "mid")])
    fax = request(2, "Envoi des plannings par télécopie", [need(3, 12, "C", "enterprise")])
    crash = request(3, "Plantage à l'export", [need(4, 13, "D", "smb")], kind="bug")
    ctx = replace(context([sms, fax, crash], ScriptedModel(), runs=runs), outcome=FakeSource())
    summary = await run_prioritization(ctx)

    outcome = parse_outcome(runs.stats[summary.run_id])
    assert isinstance(outcome, PrioritizeOutcome)
    assert [t.title for t in outcome.top] == ["Rappels par SMS", "Envoi des plannings par télécopie"]
    assert [t.rank for t in outcome.top] == [1, 2]
    assert (outcome.candidates, outcome.ranked, outcome.unscored, outcome.set_aside) == (3, 2, 0, 1)
    assert outcome.lens is None
