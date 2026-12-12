"""The end-of-run outcome summary (TC.9): Analysis and Prioritize keep one in their run's stats when their
context has a source, and a source that fails never fails the run. Offline: the graph tests' fakes."""

from dataclasses import replace

import pytest

from app.bugs.alarm import SeverityNow
from app.domain.run_outcome import PrioritizeOutcome, parse_outcome
from app.domain.vocabulary import Severity
from app.prioritization.graphs.runner import run_prioritization
from app.prioritization.rules.triage import Trend, Triage
from app.runtime.outcome import RETRY_MARKER, DataState, s1_alarms, severities_before, severities_now
from tests.prioritization.support.fakes import MemoryRunStore
from tests.prioritization.support.judging import ScriptedModel, context, need, request

pytestmark = pytest.mark.anyio

STATE = DataState(themes=2, requests={"feature": 1, "bug": 1}, bugs_by_severity={"S2": 1}, read=9, unthemed=1)


class FakeSource:
    def __init__(
        self, *, broken: bool = False, severities: list[dict[int, SeverityNow]] | None = None
    ) -> None:
        self.broken = broken
        self.asked: list[int] = []
        self.readings = list(severities or [])  # one per read: before the run, then after it

    async def data_state(self) -> DataState:
        if self.broken:
            raise RuntimeError("database gone")
        return STATE

    async def severities(self) -> dict[int, SeverityNow]:
        if self.broken:
            raise RuntimeError("database gone")
        return self.readings.pop(0)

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


# ── The S1 alarm (rev 2 layer 4b, plan LB.5) ─────────────────────────────────────────────────────────


def _now(severity: Severity, *reports: int) -> SeverityNow:
    return SeverityNow(severity, reports)


async def test_a_bug_the_run_made_s1_raises_one_alarm_an_s1_already_raises_none() -> None:
    before = {34: _now("S2", 21), 35: _now("S1", 40)}
    after = {34: _now("S1", 21, 29), 35: _now("S1", 40, 41), 36: _now("S3", 51)}
    source = FakeSource(severities=[before, after])
    read = await severities_before(source)
    assert read == {34: "S2", 35: "S1"}
    assert await s1_alarms(source, read) == [{"request": "REQ-34", "feedback": "FB-29"}]


async def test_without_a_source_or_a_reading_there_is_no_alarm_and_the_run_goes_on() -> None:
    assert await severities_before(None) is None
    assert await severities_before(FakeSource(broken=True)) is None
    assert await s1_alarms(FakeSource(broken=True), {34: "S2"}) == []
    assert await s1_alarms(FakeSource(severities=[{34: _now("S1", 29)}]), None) == []


def test_the_severity_that_counts_is_the_po_s_override_when_they_set_one() -> None:
    def triaged(severity: Severity, *counted: int) -> Triage:
        return Triage(severity, False, False, (), 0, {}, counted, (), None, None, Trend(0, 0, False))

    found = severities_now({34: triaged("S1", 29), 35: triaged("S3", 40)}, {34: "S2"})
    assert found == {34: _now("S2", 29), 35: _now("S3", 40)}  # the PO's S2 over code's S1 raises nothing
