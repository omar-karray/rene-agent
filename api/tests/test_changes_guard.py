"""The PO's titles hold (ADR-063): no run ever writes `po_title` / `po_label`, and every reader that shows a
request's title or a theme's label shows hers when she set one.

- Writes: one module writes the PO's columns, `app/changes/store.py`. Every other module of `app/` (the v1
  analysis, `app/analysis/` as v2 builds it, prioritize, the stories, the seeds, the console) is read as code
  (AST) and may name `po_title` / `po_label` only to read them: never as a keyword (`values(po_title=…)`,
  `CustomerRequest(po_title=…)`), an assigned attribute (`row.po_title = …`), a dict key (`{"po_title": …}`).
- Reads: the generated columns (`CustomerRequest.title`, `Theme.label`) are selected only by the shown-title
  helpers, the catalog (which selects both, to show « titre généré »), the change store, and the pipeline
  (which reads what it generated). Any other reader goes through `app/changes/shown.py`.
- The catalog, which the request and theme pages, Insights, the home, the ranking's neighbours and René's
  tools read, and the story draft's context are checked on recorded rows.
"""

import ast
import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.dialects import postgresql

from app.catalog_routes import SqlCatalogReader
from app.changes.shown import request_title, theme_label
from app.graphs.stories_store import SqlStoriesStore

APP = Path(__file__).resolve().parents[1] / "app"
PO_COLUMNS = {"po_title", "po_label"}
WRITER = APP / "changes" / "store.py"
# The modules that may select the generated columns themselves (see the module docstring).
GENERATED_READERS = {
    "changes/shown.py",
    "changes/store.py",
    "catalog_routes.py",  # selects both, shows `domain.changes.shown`, keeps the generated one for the page
    "graphs/analyze_store.py",  # v1 analysis: the labels it generated, as its naming step's input
    "graphs/request_store.py",  # v1 analysis: the themes it matches requests against
    "e2e/stack.py",  # the end-to-end check reads what the run generated
}


def modules() -> Iterator[Path]:
    yield from sorted(p for p in APP.rglob("*.py") if "migrations" not in p.parts)


def po_writes(source: str) -> list[str]:
    """Where a module writes a PO column: a keyword, an assigned attribute, a dict key."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.keyword) and node.arg in PO_COLUMNS:
            found.append(f"line {node.value.lineno}: keyword {node.arg}=")
        elif isinstance(node, ast.Attribute) and node.attr in PO_COLUMNS and isinstance(node.ctx, ast.Store):
            found.append(f"line {node.lineno}: assigns .{node.attr}")
        elif isinstance(node, ast.Dict):
            for key in node.keys:
                if isinstance(key, ast.Constant) and key.value in PO_COLUMNS:
                    found.append(f"line {key.lineno}: dict key {key.value!r}")
    return found


def test_the_guard_sees_each_way_of_writing() -> None:
    source = (
        "update(Request).values(po_title='x')\nrow.po_label = 'y'\n"
        "session.execute(update(T).values({'po_title': None}))\n"
    )
    assert len(po_writes(source)) == 3
    assert po_writes("select(CustomerRequest.po_title)\nshown(row.po_title, row.title)\n") == []


@pytest.mark.parametrize("path", [p for p in modules() if p != WRITER], ids=lambda p: str(p.relative_to(APP)))
def test_no_module_but_the_change_store_writes_the_pos_titles(path: Path) -> None:
    assert po_writes(path.read_text()) == []


def test_the_pipeline_modules_are_among_those_guarded() -> None:
    guarded = {str(p.relative_to(APP)) for p in modules() if p != WRITER}
    pipeline = {
        "graphs/analyze.py",
        "graphs/analyze_store.py",
        "graphs/request_store.py",
        "graphs/prioritize.py",
    }
    assert pipeline <= guarded
    assert any(p.startswith("analysis/requests/") for p in guarded)
    assert any(p.startswith("analysis/themes/") for p in guarded)


@pytest.mark.parametrize("path", list(modules()), ids=lambda p: str(p.relative_to(APP)))
def test_readers_show_the_pos_title_through_the_helper(path: Path) -> None:
    if str(path.relative_to(APP)) in GENERATED_READERS or path.parts[-2] == "seedgen":
        return
    source = path.read_text()
    assert "CustomerRequest.title" not in source and "Theme.label" not in source


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))


def test_the_sql_helpers_put_the_pos_text_first() -> None:
    assert sql(request_title()) == "coalesce(request.po_title, request.title)"
    assert sql(theme_label()) == "coalesce(theme.po_label, theme.label)"


# ── The catalog and the story draft, on recorded rows ───────────────────────────────────────────────


class Result:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self._rows = rows

    def tuples(self) -> list[tuple[Any, ...]]:
        return self._rows

    def all(self) -> list[tuple[Any, ...]]:
        return self._rows


class Session:
    """Answers each `execute` with the next recorded rows; `get` with the objects it holds by class."""

    def __init__(self, answers: list[list[tuple[Any, ...]]], objects: dict[str, Any] | None = None) -> None:
        self.answers = answers
        self.objects = objects or {}
        self.statements: list[str] = []

    async def execute(self, statement: Any) -> Result:
        self.statements.append(sql(statement))
        return Result(self.answers.pop(0))

    async def get(self, model: type, ident: int) -> Any:
        return self.objects.get(model.__name__)


def sessions(session: Session) -> Any:
    @asynccontextmanager
    async def open_session() -> AsyncIterator[Session]:
        yield session

    return open_session


def test_the_catalog_shows_the_pos_label_and_keeps_the_generated_one() -> None:
    session = Session(
        [
            [
                (12, "Exports", "Exports et impressions", "Résumé", "Problème", ["Problème", "Autre"], 3),
                (13, "Imports", None, "R", "P", None, 3),
            ]
        ]
    )
    themes = asyncio.run(SqlCatalogReader(sessions(session)).themes())
    assert "theme.po_label" in session.statements[0]
    assert [(t.label, t.generated_label) for t in themes] == [
        ("Exports et impressions", "Exports"),
        ("Imports", None),
    ]


def test_the_catalog_shows_the_pos_title_and_keeps_the_generated_one() -> None:
    row = (34, "Export PDF", "Export PDF et PNG", "Desc", "feature", "new", 1, 3, 2, 0, 0, None, None)
    session = Session([[row, (35, "Import Jira", None, *row[3:])]])
    requests = asyncio.run(SqlCatalogReader(sessions(session)).requests())
    assert "request.po_title" in session.statements[0]
    assert [(r.title, r.generated_title) for r in requests] == [
        ("Export PDF et PNG", "Export PDF"),
        ("Import Jira", None),
    ]


def test_the_story_draft_reads_the_pos_title() -> None:
    request = SimpleNamespace(
        id=34, title="Export PDF", po_title="Export PDF et PNG", description="D", theme_id=None
    )
    evidence = [(1, "email", "smb", "Le texte du client", False, "feature_request")]
    session = Session([evidence], {"CustomerRequest": request})
    loaded = asyncio.run(SqlStoriesStore(sessions(session)).request(34))
    assert loaded.request.title == "Export PDF et PNG"
