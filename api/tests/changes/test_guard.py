"""The PO's titles hold (ADR-063): no run ever writes `po_title` / `po_label`, and every reader that shows a
request's title or a theme's label shows hers when she set one.

- Writes: one module writes the PO's columns, `app/changes/store.py`. Every other module of `app/` (the
  analysis, `app/analysis/`, prioritize, the stories, the seeds, the console) is read as code
  (AST) and may name `po_title` / `po_label` only to read them: never as a keyword (`values(po_title=…)`,
  `CustomerRequest(po_title=…)`), an assigned attribute (`row.po_title = …`), a dict key (`{"po_title": …}`).
- The PO's keep facts (ADR-065: `po_kept_at`, `excluded_at`, `reading_frozen_at`; rev 2's `later_at`,
  ADR-113, and the feedback's own `excluded_at`, « hors analyse ») are written the same way by two modules
  only: the change store, which sets them, and `app/changes/keep.py`, whose reset forgets them.
- Rev 2's other facts of the PO (ADR-118, ADR-119: a need's `po_statement`, a bug's `bug_status`,
  `po_severity` and its note) are written by the change store alone: they change through an operation of
  `app/changes/ops/`, logged and undoable (ADR-117), never beside it.
- Reads: the generated columns (`CustomerRequest.title`, `Theme.label`) are selected only by the shown-title
  helpers, the catalog (which selects both, to show « titre généré »), the change store, and the pipeline
  (which reads what it generated). Any other reader goes through `app/changes/shown.py`.
- The catalog, which the request and theme pages, Insights, the home, the ranking's neighbours and René's
  tools read, is checked on recorded rows.

Each rule walks every module once and names the offenders (module → where), so a failure says which module
broke it.
"""

import ast
import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path
from typing import Any

from sqlalchemy.dialects import postgresql

from app.changes.shown import request_title, theme_label
from app.screens.catalog import SqlCatalogReader
from tests.support import paths

APP = paths.API / "app"
PO_COLUMNS = {"po_title", "po_label"}
WRITER = APP / "changes" / "store.py"
KEEP_COLUMNS = {"po_kept_at", "excluded_at", "reading_frozen_at", "later_at"}
PO_FACTS = {"po_statement", "bug_status", "po_severity", "po_severity_note"}
KEEP_WRITERS = {WRITER, APP / "changes" / "keep.py"}
# The modules that may select the generated columns themselves (see the module docstring).
GENERATED_READERS = {
    "changes/shown.py",
    "changes/store.py",
    "screens/catalog.py",  # selects both, shows `domain.changes.shown`, keeps the generated one for the page
    "e2e/stack.py",  # the end-to-end check reads what the run generated
}
GENERATED_COLUMNS = ("CustomerRequest.title", "Theme.label")


@cache
def sources() -> dict[str, str]:
    """Every module of `app/` but the migrations, by its path under `app/`, read once."""
    return {
        str(p.relative_to(APP)): p.read_text()
        for p in sorted(APP.rglob("*.py"))
        if "migrations" not in p.parts
    }


def po_writes(source: str, columns: set[str] = PO_COLUMNS) -> list[str]:
    """Where a module writes one of the columns: a keyword, an assigned attribute, a dict key."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.keyword) and node.arg in columns:
            found.append(f"line {node.value.lineno}: keyword {node.arg}=")
        elif isinstance(node, ast.Attribute) and node.attr in columns and isinstance(node.ctx, ast.Store):
            found.append(f"line {node.lineno}: assigns .{node.attr}")
        elif isinstance(node, ast.Dict):
            for key in node.keys:
                if isinstance(key, ast.Constant) and key.value in columns:
                    found.append(f"line {key.lineno}: dict key {key.value!r}")
    return found


def generated_reads(source: str) -> list[str]:
    """The generated columns a module selects itself, by name."""
    return [column for column in GENERATED_COLUMNS if column in source]


def writers(columns: set[str], allowed: set[Path]) -> dict[str, list[str]]:
    """The modules, other than the allowed ones, that write one of the columns, with where."""
    skip = {str(p.relative_to(APP)) for p in allowed}
    return {
        name: found
        for name, source in sources().items()
        if name not in skip and (found := po_writes(source, columns))
    }


def test_the_guard_sees_each_way_of_writing() -> None:
    source = (
        "update(Request).values(po_title='x')\nrow.po_label = 'y'\n"
        "session.execute(update(T).values({'po_title': None}))\n"
    )
    assert len(po_writes(source)) == 3
    assert po_writes("select(CustomerRequest.po_title)\nshown(row.po_title, row.title)\n") == []


def test_no_module_but_the_change_store_writes_the_pos_titles() -> None:
    assert writers(PO_COLUMNS, {WRITER}) == {}


def test_no_module_but_the_change_store_and_the_reset_write_the_keep_facts() -> None:
    assert writers(KEEP_COLUMNS, KEEP_WRITERS) == {}


def test_no_module_but_the_change_store_writes_the_pos_other_facts() -> None:
    assert writers(PO_FACTS, {WRITER}) == {}


def test_the_keep_guard_sees_each_way_of_writing() -> None:
    source = "values(po_kept_at=now)\nneed.excluded_at = now\nupdate(F).values({'reading_frozen_at': now})\n"
    assert len(po_writes(source, KEEP_COLUMNS)) == 3
    assert po_writes("select(Theme.po_kept_at)\nFeedbackNeed.excluded_at.is_(None)\n", KEEP_COLUMNS) == []


def test_the_allowed_modules_exist() -> None:
    """A renamed writer or reader would make its allowance name nothing, and the guard pass for the wrong
    reason."""
    missing = [str(p) for p in KEEP_WRITERS if not p.is_file()]
    missing += [name for name in GENERATED_READERS if name not in sources()]
    assert missing == []


def test_the_pipeline_modules_are_among_those_guarded() -> None:
    guarded = set(sources()) - {str(WRITER.relative_to(APP))}
    pipeline = {
        "prioritization/graphs/prioritize.py",
    }
    assert pipeline <= guarded
    assert any(p.startswith("analysis/requests/") for p in guarded)
    assert any(p.startswith("analysis/themes/") for p in guarded)


def test_the_readers_guard_sees_each_generated_column() -> None:
    assert generated_reads("select(CustomerRequest.title, Theme.label)") == list(GENERATED_COLUMNS)
    assert generated_reads("select(request_title(), theme_label(), CustomerRequest.po_title)") == []


def test_readers_show_the_pos_title_through_the_helper() -> None:
    offenders = {
        name: found
        for name, source in sources().items()
        if name not in GENERATED_READERS
        and Path(name).parent.name != "seedgen"
        and (found := generated_reads(source))
    }
    assert offenders == {}


def sql(statement: Any) -> str:
    return str(statement.compile(dialect=postgresql.dialect()))


def test_the_sql_helpers_put_the_pos_text_first() -> None:
    assert sql(request_title()) == "coalesce(request.po_title, request.title)"
    assert sql(theme_label()) == "coalesce(theme.po_label, theme.label)"


# ── The catalog, on recorded rows ───────────────────────────────────────────────


class Result:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self._rows = rows

    def tuples(self) -> list[tuple[Any, ...]]:
        return self._rows

    def all(self) -> list[tuple[Any, ...]]:
        return self._rows

    def __iter__(self) -> Iterator[tuple[Any, ...]]:
        return iter(self._rows)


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
            ],
            [],  # the change log's standing entries (who wrote each title): none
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
    session = Session([[row, (35, "Import Jira", None, *row[3:])], []])
    requests = asyncio.run(SqlCatalogReader(sessions(session)).requests())
    assert "request.po_title" in session.statements[0]
    assert [(r.title, r.generated_title) for r in requests] == [
        ("Export PDF et PNG", "Export PDF"),
        ("Import Jira", None),
    ]
