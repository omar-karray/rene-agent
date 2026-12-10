"""Helpers other test files import, moved out of `tests/test_changes_ops.py` (TQ pass)."""

from typing import Any

from app.domain.changes import (
    NeedState,
    RequestRow,
    RequestState,
    ThemeState,
    World,
)


def request(
    id: int, title: str, needs: tuple[int, ...], theme: int | None, *, stories: int = 0, po: bool = False
) -> RequestState:
    row = RequestRow(
        id=id,
        title=title,
        description=f"Les clients demandent : {title.lower()}.",
        theme_id=theme,
        kind="feature",
        plane_issue_id=None,
        status="new",
        backlog_match=None,
        first_run_id=3,
        po_title=None,
        po_kept_at=None,
    )
    return RequestState(row=row, need_ids=needs, stories=stories, po_priority=po)


def need(id: int, request_id: int | None, *, excluded: bool = False) -> NeedState:
    return NeedState(
        id=id, feedback_id=100 + id, request_id=request_id, excluded=excluded, statement=f"besoin {id}"
    )


def world(**changed: Any) -> World:
    requests = {
        34: request(34, "Export PDF du Gantt", (1, 2), 12),
        35: request(35, "Export PNG", (3,), 12),
        36: request(36, "Import Jira", (4,), 13),
    }
    themes = {
        12: ThemeState(id=12, label="Exports", po_label=None, po_kept_at=None),
        13: ThemeState(id=13, label="Imports", po_label=None, po_kept_at=None),
    }
    needs = {1: need(1, 34), 2: need(2, 34), 3: need(3, 35), 4: need(4, 36), 5: need(5, None)}
    needs[6] = need(6, None, excluded=True)
    for key, value in changed.items():
        kind, ident = key.split("_")
        table = {"req": requests, "th": themes, "need": needs}[kind]
        if value is None:
            table.pop(int(ident))  # type: ignore[attr-defined]
        else:
            table[int(ident)] = value  # type: ignore[index]
    return World(requests=requests, themes=themes, needs=needs)
