"""Starting prioritize v2 (TV.1 V2), offline: the chained start after an analysis (built, not wired until W3)
and « Expliquer » on demand for a feature outside the horizon.
"""

import asyncio
from collections.abc import Callable
from typing import cast

import pytest

from app.prioritization import ranking
from app.prioritization.graphs import runner
from app.prioritization.graphs.prioritize import GRAPH, PrioritizeState
from app.prioritization.graphs.runner import explain_on_demand, requests_changed, start_after_analysis
from app.prioritization.judging.explain import PROMPT as EXPLAIN_PROMPT
from app.prioritization.judging.schema import RationaleAnswer
from app.prioritization.judging.store import RationaleAuthor
from app.prioritization.rules.plan import Plan
from app.runtime.graph_runs import GraphRunner
from app.runtime.trace import TraceHub
from tests.prioritization.support.fakes import NOW, MemoryJudgmentStore, MemoryRunStore
from tests.prioritization.support.judging import ScriptedModel, context, need, request

pytestmark = pytest.mark.anyio

SMS = request(1, "Rappels par SMS", [need(1, 10, "A", "smb"), need(2, 11, "B", "mid")])
FAX = request(2, "Envoi des plannings par télécopie", [need(3, 12, "C", "enterprise")])


# ── The start after an analysis ─────────────────────────────────────────────────────────────────────


def test_an_analysis_changed_requests_when_it_created_attached_partitioned_or_recovered() -> None:
    assert requests_changed({"requests": 2})
    assert requests_changed({"attached": [4, 5]})
    assert requests_changed({"partitioned": 1, "requests": 0})
    assert requests_changed({"recovered": ["REQ-7"]})
    assert not requests_changed({"requests": 0, "attached": [], "feedback": 12})
    assert not requests_changed({"requests": True})  # a flag is not a count
    assert not requests_changed({})


@pytest.fixture
def runners(monkeypatch: pytest.MonkeyPatch) -> tuple[GraphRunner, GraphRunner, MemoryRunStore]:
    prioritize, reset, runs = GraphRunner("prioritize"), GraphRunner("reset"), MemoryRunStore()
    monkeypatch.setattr(runner, "get_prioritize_runner", lambda: prioritize)
    monkeypatch.setattr(runner, "get_reset_runner", lambda: reset)
    monkeypatch.setattr(runner, "get_trace_hub", TraceHub)
    monkeypatch.setattr(runner, "_live_context", lambda: context([SMS], ScriptedModel(), runs=runs))
    return prioritize, reset, runs


async def test_a_changed_analysis_starts_a_run_chained_to_it(
    runners: tuple[GraphRunner, GraphRunner, MemoryRunStore],
) -> None:
    prioritize, _, runs = runners
    assert await start_after_analysis(7, {"requests": 0}) is None  # nothing changed: nothing to judge

    run_id = await start_after_analysis(7, {"requests": 1})
    assert run_id == 1 and prioritize.task is not None
    await prioritize.task
    stats = runs.stats[1]
    assert stats["trigger"] == "analysis" and stats["after_run"] == 7 and stats["judged"] == 1


async def test_no_chained_run_while_another_prioritization_or_a_reset_runs(
    runners: tuple[GraphRunner, GraphRunner, MemoryRunStore],
) -> None:
    prioritize, reset, runs = runners
    gate = asyncio.Event()

    async def busy(on_started: Callable[[int], None]) -> None:  # another run, open until the gate opens
        on_started(99)
        await gate.wait()

    for open_runner in (prioritize, reset):
        await open_runner.launch(busy)
        assert await start_after_analysis(7, {"requests": 1}) is None
        gate.set()
        assert open_runner.task is not None
        await open_runner.task
        gate.clear()
    assert runs.stats == {}


# ── « Expliquer » on demand ─────────────────────────────────────────────────────────────────────────


async def planned(
    model: ScriptedModel, judgments: MemoryJudgmentStore, runs: MemoryRunStore
) -> tuple[Plan, object]:
    ctx = context([SMS, FAX], model, judgments=judgments, runs=runs)
    await runner.run_prioritization(ctx)
    state = cast(PrioritizeState, await GRAPH.ainvoke({}, context=ctx))  # the plan the PO reads now
    return state["plan"], ctx


async def test_explain_on_demand_writes_one_rationale_on_the_latest_judgment_in_place() -> None:
    model = ScriptedModel(ceilings={"Envoi des plannings par télécopie": "wont"})
    judgments, runs = MemoryJudgmentStore(), MemoryRunStore()
    plan, ctx = await planned(model, judgments, runs)
    assert (await judgments.latest())[2].judgment.rationale is None  # Won't: not explained by the run
    rows = len(judgments.rows)

    judgment = await explain_on_demand(ctx, plan, 2)  # type: ignore[arg-type]
    assert judgment is not None and judgment.rationale is not None
    assert len(judgments.rows) == rows  # in place: no new row, the movement column unmoved
    stored = (await judgments.latest())[2]
    assert stored.judgment == judgment and stored.run_id == 1 and judgment.rationale_run_id == 2
    assert stored.facts.prompt_versions["explain_ranks"] == EXPLAIN_PROMPT.ref
    assert runs.stats[2] == {
        "trigger": "on_demand",
        "request_id": 2,
        "explained": True,
        "failed": False,
        "stopped": None,
        "calls": [runs.stats[2]["calls"][0]],
    }
    assert "Envoi des plannings par télécopie" in model.users(RationaleAnswer)[-1]


async def test_an_on_demand_rationale_names_the_call_that_wrote_it_never_the_batch_s() -> None:
    model = ScriptedModel(ceilings={"Envoi des plannings par télécopie": "wont"})
    judgments, runs = MemoryJudgmentStore(), MemoryRunStore()
    plan, ctx = await planned(model, judgments, runs)
    await explain_on_demand(ctx, plan, 2)  # type: ignore[arg-type]
    stored = (await judgments.latest())[2]

    unknown = ranking.rationale_view(stored, stored.facts)  # its run not read back: nothing, not the batch's
    assert unknown is not None and (unknown.generated_by.provider, unknown.generated_by.model) == (None, None)
    by = RationaleAuthor(provider="mistral", model="mistral-medium-2604", at=NOW)
    view = ranking.rationale_view(stored.model_copy(update={"rationale_by": by}), stored.facts)
    assert view is not None
    g = view.generated_by
    assert (g.provider, g.model, g.at, g.run_id) == ("mistral", "mistral-medium-2604", NOW, 2)


async def test_explain_on_demand_says_why_it_wrote_nothing() -> None:
    model = ScriptedModel(ceilings={"Envoi des plannings par télécopie": "wont"})
    judgments, runs = MemoryJudgmentStore(), MemoryRunStore()
    plan, ctx = await planned(model, judgments, runs)
    with pytest.raises(LookupError):
        await explain_on_demand(ctx, plan, 99)  # type: ignore[arg-type]

    model.unreachable_after[RationaleAnswer] = len(model.users(RationaleAnswer))
    assert await explain_on_demand(ctx, plan, 2) is None  # type: ignore[arg-type]
    last = runs.stats[max(runs.stats)]
    assert last["explained"] is False and last["stopped"] is not None
    assert (await judgments.latest())[2].judgment.rationale is None
