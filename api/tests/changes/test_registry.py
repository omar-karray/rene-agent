"""The ops registry (rev 2 layer 1, ADR-117, `app/changes/ops/__init__.py`): how an operation is declared and
found, and what it may never reach.

- Every name of `domain.vocabulary.ChangeOperation` is either an operation module or pending, never both.
- An operation is its module alone: named after the operation, with one `OPERATION`; a malformed module stops
  the import rather than leaving a gap in the action set.
- One way in, one body per operation (owner, 2026-12-10): `POST /changes` takes every operation's typed body,
  a built one's its module's `Args`, a pending one's fixed by the contract (`ops/_bodies.py`); the API
  document lists each with its fields; a page cannot run one not built yet (501).
- Rule 4: no operation module reaches the send to Plane (the story graph, behind its `interrupt()`).
"""

import ast
from types import SimpleNamespace
from typing import Any, Literal, get_args

import pytest
from pydantic import BaseModel, TypeAdapter, ValidationError

import app.changes.ops as ops
from app.changes.ops import (
    NO_BODY,
    OPERATIONS,
    PENDING,
    PROPOSED_ONLY,
    NotBuilt,
    OperationBody,
    RegistryError,
    discover,
    on_page,
    operation,
)
from app.changes.ops._bodies import REV2_BODIES
from app.domain.vocabulary import CHANGE_OPERATIONS
from app.main import app
from tests.support import paths

BUILT = {"rename", "merge", "move", "delete", "place", "reprioritize", "create"}


def test_every_name_of_the_vocabulary_is_registered_or_pending_never_both() -> None:
    assert set(OPERATIONS) | PENDING == set(CHANGE_OPERATIONS)
    assert not set(OPERATIONS) & PENDING


def test_each_operation_module_is_found() -> None:
    assert set(OPERATIONS) >= BUILT  # those built before rev 2
    assert ops.operation_modules() == sorted(OPERATIONS)


def test_each_operation_names_itself_in_its_module_and_its_args() -> None:
    for name, op in OPERATIONS.items():
        assert op.name == name and op.Args.model_fields["operation"].default == name
        assert operation(name) is op


def test_a_pending_operation_is_not_found() -> None:
    with pytest.raises(NotBuilt):
        operation("release")
    with pytest.raises(KeyError):  # what callers caught before rev 2 still catches it
        operation("release")


# ── One way in, one body per operation ─────────────────────────────────────────────────────────────────


def bodies() -> list[type[BaseModel]]:
    """The members of `OperationBody`, in order."""
    return list(get_args(get_args(OperationBody)[0]))


def name_of(body: type[BaseModel]) -> str:
    return str(body.model_fields["operation"].default)


def test_every_operation_has_exactly_one_body_and_every_body_one_operation() -> None:
    named = [name_of(body) for body in bodies()]
    assert len(named) == len(set(named))  # no operation has two
    assert set(named) == (set(OPERATIONS) | PENDING) - NO_BODY  # every one has one, no body is a stranger
    assert NO_BODY <= PENDING and set(OPERATIONS) >= PROPOSED_ONLY
    by_name = dict(zip(named, bodies(), strict=True))
    for name, op in OPERATIONS.items():
        assert by_name[name] is op.Args  # a built operation's body is its own `Args`, never a copy
    assert {by_name[name] for name in PENDING - NO_BODY} == set(REV2_BODIES)  # the contract's, until built


def test_each_body_is_typed_to_its_own_operation_only() -> None:
    for body in bodies():
        assert body.model_fields["operation"].annotation == Literal[name_of(body)]  # type: ignore[valid-type]
        assert body.model_config.get("extra") == "forbid"  # a field of another operation is refused


def test_the_api_document_lists_each_operation_with_its_fields() -> None:
    schema = app.openapi()
    components = schema["components"]["schemas"]
    for path in ("/changes", "/changes/preview"):
        body = schema["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"]
        mapping: dict[str, str] = body["discriminator"]["mapping"]
        assert body["discriminator"]["propertyName"] == "operation"
        assert set(mapping) == {name_of(b) for b in bodies()}
        for model in bodies():
            listed: dict[str, Any] = components[mapping[name_of(model)].rsplit("/", 1)[1]]
            assert set(listed["properties"]) == set(model.model_fields)


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        ({"operation": "release", "need": 3, "choice": "soon"}, "later"),
        ({"operation": "release", "need": 3, "choice": "later", "request": 4}, "extra"),
        ({"operation": "edit_need", "need": 3}, "the statement, the kind or both"),
        ({"operation": "edit_need", "need": 3, "statement": "ok"}, "at least 3"),
        (
            {
                "operation": "add_need",
                "need": 9,
                "feedback": 1,
                "kind": "bug",
                "statement": "Export",
                "quotes": [],
            },
            "at least 1",
        ),
        (
            {
                "operation": "split_need",
                "need": 3,
                "new_need": 9,
                "parts": [{"statement": "Export", "quotes": ["a"]}],
            },
            "parts.1",
        ),
        ({"operation": "create_theme", "theme": 9, "label": "Exports", "requests": []}, "at least 1"),
        ({"operation": "bug_status", "request": 3, "status": "wont_fix"}, "the PO's reason"),
        ({"operation": "bug_severity", "request": 3, "severity": None, "note": "S2 pour nous"}, "goes with"),
        ({"operation": "bug_severity", "request": 3, "severity": "S4"}, "S1"),
        ({"operation": "reclassify", "request": 3, "kind": "idea"}, "feature"),
    ],
)
def test_a_rev2_body_refuses_what_its_operation_could_not_take(body: dict[str, Any], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        TypeAdapter(OperationBody).validate_python(body)


def test_a_page_runs_a_built_operation_only() -> None:
    """`POST /changes` takes every body but runs only what is built: a pending operation, and `create`
    (applied through its proposal, its id reserved then), answer 501."""
    assert on_page("rename") is OPERATIONS["rename"]
    with pytest.raises(NotBuilt, match="not built yet"):
        on_page("release")
    with pytest.raises(NotBuilt, match="through its proposal only"):
        on_page("create")


@pytest.mark.parametrize(
    ("declared", "problem"),
    [
        (SimpleNamespace(), "declares no OPERATION"),
        (SimpleNamespace(OPERATION=SimpleNamespace(name="merge")), "a module is named after its operation"),
        (SimpleNamespace(OPERATION=SimpleNamespace(name="split")), "is not in domain.vocabulary"),
    ],
)
def test_a_malformed_operation_module_stops_the_registry(
    monkeypatch: pytest.MonkeyPatch, declared: SimpleNamespace, problem: str
) -> None:
    monkeypatch.setattr(ops, "operation_modules", lambda: ["split"])
    monkeypatch.setattr(ops.importlib, "import_module", lambda name: declared)
    with pytest.raises(RegistryError, match=problem):
        discover()


def test_a_helper_module_is_not_an_operation(monkeypatch: pytest.MonkeyPatch) -> None:
    modules = [SimpleNamespace(name=n) for n in ("base", "_needs", "rename")]
    monkeypatch.setattr(ops.pkgutil, "iter_modules", lambda path: modules)
    assert ops.operation_modules() == ["rename"]


def imported(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def test_no_operation_reaches_the_send_to_plane() -> None:
    """Rule 4 (ADR-114, ADR-117): stories and their send stay in the story graph; an operation reads and
    writes the analysis only, so no card's « Appliquer » can push anything to Plane."""
    folder = paths.API / "app" / "changes" / "ops"
    reached = {
        module.name: sorted(
            m for m in imported(module.read_text()) if m.startswith(("app.stories", "app.connectors"))
        )
        for module in sorted(folder.glob("*.py"))
    }
    assert {name: found for name, found in reached.items() if found} == {}
    assert set(reached) >= {f"{name}.py" for name in OPERATIONS} | {"base.py"}  # the walk saw them all
