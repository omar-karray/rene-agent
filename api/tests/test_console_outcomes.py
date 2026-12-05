"""`GET /console/runs/comparison` (TC.9): the latest Analysis and Prioritize runs against the one before,
from the outcomes in their stats. Offline: a fake run table."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.console_outcomes import FinishedRun, comparison_of, get_finished_runs
from app.domain.run_outcome import AnalysisOutcome, PrioritizeOutcome, RankedTitle, RunCost
from app.main import app

T0 = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
COST = RunCost(model_calls=20, retries=1, failed=0, seconds=61.0)


def run(run_id: int, stats: dict[str, Any]) -> FinishedRun:
    started = T0 + timedelta(hours=run_id)
    return FinishedRun(id=run_id, started_at=started, finished_at=started + timedelta(minutes=5), stats=stats)


def analysis(themes: int) -> dict[str, Any]:
    outcome = AnalysisOutcome(
        themes=themes, requests={"feature": 12}, bugs_by_severity={}, read=316, unthemed=40, cost=COST
    )
    return {"extracted": 0, "outcome": outcome.model_dump(mode="json")}


def ranking(*titles: str) -> dict[str, Any]:
    top = [RankedTitle(rank=i + 1, title=t, rice=1.0, moscow="could") for i, t in enumerate(titles)]
    outcome = PrioritizeOutcome(
        lens=None, candidates=len(titles), ranked=len(titles), unscored=0, set_aside=0, top=top, cost=COST
    )
    return {"saved": len(titles), "outcome": outcome.model_dump(mode="json")}


def test_two_runs_with_a_summary_are_compared() -> None:
    shown = comparison_of("analyze", [run(12, analysis(17)), run(9, analysis(16))])
    assert shown.state == "compared" and shown.without_summary == []
    assert shown.latest is not None and shown.latest.id == 12
    assert shown.previous is not None and shown.previous.id == 9
    assert shown.comparison is not None
    themes = next(c for c in shown.comparison.changes if c.name == "themes")
    assert (themes.before, themes.after, themes.delta) == (16, 17, 1)


def test_an_older_run_without_a_summary_is_named_and_nothing_is_compared() -> None:
    shown = comparison_of("analyze", [run(12, analysis(17)), run(9, {"extracted": 273})])
    assert (shown.state, shown.without_summary, shown.comparison) == ("no_summary", [9], None)
    assert isinstance(shown.outcome, AnalysisOutcome)  # the latest is still shown


def test_a_single_run_or_none_says_so() -> None:
    assert comparison_of("prioritize", []).state == "no_run"
    assert comparison_of("prioritize", [run(3, ranking("SSO SAML"))]).state == "first"
    assert comparison_of("prioritize", [run(3, {"saved": 0})]).state == "no_summary"


class FakeRuns:
    def __init__(self, runs: dict[str, list[FinishedRun]]) -> None:
        self.runs = runs

    async def last(self, graph: str, count: int) -> list[FinishedRun]:
        return self.runs.get(graph, [])[:count]


@pytest.fixture
def client() -> Iterator[TestClient]:
    runs = FakeRuns(
        {
            "analyze": [run(12, analysis(17)), run(9, analysis(16))],
            "prioritize": [
                run(13, ranking("SSO SAML", "Export PDF du Gantt")),
                run(10, ranking("Export PDF du Gantt")),
            ],
        }
    )
    app.dependency_overrides[get_finished_runs] = lambda: runs
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_the_route_compares_both_graphs_in_pipeline_order(client: TestClient) -> None:
    body = client.get("/console/runs/comparison").json()
    assert [g["graph"] for g in body] == ["analyze", "prioritize"]
    moves = body[1]["comparison"]["ranking"]
    assert [(m["title"], m["status"], m["rank_before"], m["rank_after"]) for m in moves] == [
        ("SSO SAML", "new", None, 1),
        ("Export PDF du Gantt", "moved", 1, 2),
    ]
