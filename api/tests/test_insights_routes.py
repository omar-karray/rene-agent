"""`GET /insights/summary` (T7.1), on the fakes of `/themes`, `/triage` and `/feedback`: it agrees with them,
and it orders « À regarder » itself."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.prioritization.rules.triage import TriageRules
from app.screens.catalog import get_catalog_reader, get_now, get_scoring_rules
from app.screens.feedback import get_feedback_reader
from app.screens.triage import BugRow, get_triage_reader, get_triage_rules
from tests.prioritization.support.rules import RULES
from tests.screens.support.catalog import NOW, member
from tests.screens.support.catalog import FakeReader as CatalogFake
from tests.screens.support.feedback import FakeReader as FeedbackFake
from tests.screens.support.triage import FakeReader as TriageFake


@pytest.fixture
def fakes() -> Iterator[tuple[CatalogFake, TriageFake]]:
    catalog, triage = CatalogFake(), TriageFake()
    # Gantt (theme 1) rises: 9 feedback in the last 14 days, none before
    catalog.member_rows += [member(1, 40 + n, received_at=NOW - timedelta(days=1 + n)) for n in range(9)]
    triage.bug_rows.append(BugRow(id=9, title="Webhooks muets", theme_id=None))
    overrides: dict[Any, Any] = {
        get_catalog_reader: lambda: catalog,
        get_triage_reader: lambda: triage,
        get_feedback_reader: FeedbackFake,
        get_scoring_rules: lambda: RULES,
        get_triage_rules: lambda: TriageRules(blocking_accounts=2, large_accounts=5),
        get_now: lambda: NOW,
    }
    app.dependency_overrides.update(overrides)
    yield catalog, triage
    for dependency in overrides:
        app.dependency_overrides.pop(dependency, None)


def get(path: str) -> Any:
    response = TestClient(app).get(path)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_summary_agrees_with_themes_and_triage(fakes: tuple[CatalogFake, TriageFake]) -> None:
    summary, themes, triage = get("/insights/summary"), get("/themes"), get("/triage")

    assert summary["themes"] == len(themes)
    assert summary["spikes"] == sum(t["trend"]["spike"] for t in themes) == 1
    assert summary["themed"] == len({m.feedback_id for m in fakes[0].member_rows})
    severities = [b["severity"] for b in triage]
    assert summary["bugs_by_severity"] == {s: severities.count(s) for s in ("S1", "S2", "S3")}
    assert summary["bugs"] == len(triage)
    assert summary["blocking_bugs"] == sum(b["blocking"]["met"] for b in triage)
    assert (summary["feedback_total"], summary["by_channel"]) == (4, {"email": 2, "intake": 1, "comment": 1})
    assert summary["as_of"].startswith("2026-12-04T08:00")


def test_watch_lists_the_spikes_then_the_s1_and_s2_bugs_in_triage_order(
    fakes: tuple[CatalogFake, TriageFake],
) -> None:
    watch = get("/insights/summary")["watch"]
    triage = get("/triage")
    severe = [b for b in triage if b["severity"] in ("S1", "S2")]

    assert watch[0] == {
        "kind": "spike",
        "label": "Export PDF du Gantt",
        "theme_id": 1,
        "request_id": 1,
        "severity": None,
        "recent": 9,
        "previous": 0,
    }
    assert [(w["kind"], w["request_id"], w["severity"]) for w in watch[1:]] == [
        ("bug", b["request_id"], b["severity"]) for b in severe
    ]
    assert severe, "the fake triage has a bug at S1 or S2"
    assert all(w["severity"] != "S3" for w in watch)
