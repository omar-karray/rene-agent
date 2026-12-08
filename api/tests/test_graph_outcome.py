"""The end-of-run outcome summary (TC.9): Analysis and Prioritize keep one in their run's stats when their
context has a source, and a source that fails never fails the run. Offline: the graph tests' fakes."""

from dataclasses import replace

import pytest

from app.domain.run_outcome import AnalysisOutcome, PrioritizeOutcome, parse_outcome
from app.graphs.analyze import run_analyze
from app.graphs.outcome import RETRY_MARKER, DataState
from app.prioritization.graphs.runner import run_prioritization
from tests import test_analyze_graph as analyze_tests
from tests.prioritization_fakes import MemoryRunStore
from tests.prioritization_judging_fakes import ScriptedModel, context, need, request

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


async def test_an_analysis_keeps_the_state_it_left_and_what_it_cost() -> None:
    store = analyze_tests.MemoryStore.of(*analyze_tests.GANTT, *analyze_tests.ANDROID, analyze_tests.QUESTION)
    source = FakeSource()
    context = analyze_tests.context(store, analyze_tests.ScriptedModel(names=analyze_tests.TWO_NAMES))
    report = await run_analyze(replace(context, outcome=source))

    outcome = parse_outcome(store.runs[report.run_id]["stats"])
    assert isinstance(outcome, AnalysisOutcome)
    assert (outcome.themes, outcome.requests, outcome.bugs_by_severity) == (
        2,
        {"feature": 1, "bug": 1},
        {"S2": 1},
    )
    assert (outcome.read, outcome.unthemed) == (9, 1)
    assert source.asked == [report.run_id]
    assert outcome.cost.retries == 3 and outcome.cost.failed == 0
    assert outcome.cost.seconds == report.seconds


async def test_a_summary_that_cannot_be_gathered_is_left_out_and_the_run_still_ends() -> None:
    store = analyze_tests.MemoryStore.of(*analyze_tests.GANTT, *analyze_tests.ANDROID)
    context = analyze_tests.context(store, analyze_tests.ScriptedModel(names=analyze_tests.TWO_NAMES))
    report = await run_analyze(replace(context, outcome=FakeSource(broken=True)))

    stats = store.runs[report.run_id]["stats"]
    assert "outcome" not in stats and "error" not in stats
    assert report.themes == [1, 2]


async def test_without_a_source_no_summary_is_kept() -> None:
    store = analyze_tests.MemoryStore.of(*analyze_tests.GANTT)
    report = await run_analyze(analyze_tests.context(store, analyze_tests.ScriptedModel()))
    assert "outcome" not in store.runs[report.run_id]["stats"]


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
