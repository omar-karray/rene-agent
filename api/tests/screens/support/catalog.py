"""Helpers other test files import, moved out of `tests/test_catalog_routes.py` (TQ pass)."""

from collections.abc import Collection
from datetime import UTC, datetime, timedelta
from typing import Any

from app.analysis.views import NeedView
from app.screens.catalog import (
    MemberRow,
    RequestRow,
    ThemeRow,
)
from app.screens.provenance import RunRow

GANTT = ThemeRow(
    id=1,
    label="Export PDF du Gantt",
    summary="Résumé.",
    user_problem="Envoyer le planning.",
    user_problems=["Envoyer le planning.", "Imprimer le planning sans le recadrer."],
    first_run_id=34,
)


ANDROID = ThemeRow(
    id=2, label="Push Android", summary="Résumé.", user_problem="Être prévenu.", first_run_id=43
)


EMPTY = ThemeRow(  # its naming run is not found (RUNS has no 99)
    id=3, label="Thème vide", summary="Résumé.", user_problem="Rien.", first_run_id=99
)


NOW = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)


MODEL = "google/gemma-4-26b-a4b-qat"


RUNS = {
    34: RunRow(
        id=34,
        graph="analyze",
        provider="local",
        model=MODEL,
        started_at=datetime(2026, 12, 3, 23, 14, tzinfo=UTC),
        finished_at=datetime(2026, 12, 3, 23, 16, tzinfo=UTC),
    ),
    43: RunRow(
        id=43,
        graph="analyze",
        provider="mistral",
        model="mistral-small-latest",
        started_at=datetime(2026, 12, 4, 0, 27, tzinfo=UTC),
        finished_at=None,
    ),
}


CAD_7 = {
    "shortlist": [
        {"id": "w-9", "ref": "CAD-9", "external_id": None, "title": "Autre", "similarity": 0.7},
        {"id": "w-7", "ref": "CAD-7", "external_id": None, "title": "Export PDF", "similarity": 0.8},
    ],
    "floor": 0.5,
    "work_item_id": "w-7",
    "reason": "Même besoin.",
}


def member(theme: int, feedback: int, **fields: Any) -> MemberRow:
    values: dict[str, Any] = {
        "theme_id": theme,
        "feedback_id": feedback,
        "channel": "email",
        "account_id": f"ACC-{feedback:02d}",
        "segment": "mid",
        "key_quote": f"citation {feedback}",
        "text": f"texte {feedback}",
        "suspicious": False,
        "received_at": NOW - timedelta(days=30),
    }
    return MemberRow.model_validate(values | fields)


def request_row(id: int, theme: int | None, **fields: Any) -> RequestRow:
    values: dict[str, Any] = {
        "id": id,
        "title": f"Demande {id}",
        "description": "Description.",
        "kind": "feature",
        "status": "new",
        "theme_id": theme,
        "evidence_count": 2,
        "accounts": 2,
        "backlog_match": None,
        "first_run_id": None,
    }
    return RequestRow.model_validate(values | fields)


class FakeReader:
    def __init__(self) -> None:
        # In the reader's order: per theme, closest to the centroid first.
        self.member_rows = [
            member(1, 10, channel="intake", suspicious=True),  # the closest, but never quoted
            member(1, 11, account_id="ACC-01", segment="enterprise"),
            member(1, 12, account_id="ACC-01", channel="comment", key_quote=None, text="Bonjour " * 60),
            member(1, 13, account_id=None, segment=None, channel="inapp"),
            member(1, 14),
            member(2, 20),
            member(2, 21, channel="intake"),
        ]
        self.request_rows = [
            request_row(1, 1, status="matched", backlog_match=CAD_7, first_run_id=34),
            request_row(2, 2, kind="bug"),
            request_row(3, None, evidence_count=1, accounts=1),
        ]
        self.need_rows: list[NeedView] = []  # analysis v2: none unless a test places some

    async def themes(self) -> list[ThemeRow]:
        return [GANTT, ANDROID, EMPTY]

    async def members(self) -> list[MemberRow]:
        return self.member_rows

    async def requests(self) -> list[RequestRow]:
        return self.request_rows

    async def runs(self, ids: Collection[int | None]) -> dict[int, RunRow]:
        self.asked_runs = set(ids)
        return {i: RUNS[i] for i in ids if i in RUNS}

    async def needs_of_request(self, request_id: int) -> list[NeedView]:
        return [n for n in self.need_rows if n.request_id == request_id]
