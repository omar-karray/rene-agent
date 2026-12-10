"""The PO's operations on the analysis (ADR-063, ADR-065, ADR-117): one module each, pure. `rename`, `merge`,
`move`, `delete` (« Pas une demande »), `place`, TV.1's `reprioritize` (the PO's override of a request's
priority), and P7's `create` (a new request René wrote in the guided analysis). Each holds its checks, diff
and inverse; the rules they share are in `app/domain/changes.py`, what each must provide in `ops/base.py`.

**The registry.** An operation is declared by its module alone: a module of this package named after the
operation (`release.py` for `release`), holding one `OPERATION` object whose `name` is that name. `OPERATIONS`
finds them all when the package is imported; a module whose name starts with `_` is a helper the operations
share, and `base` is the protocol. A module that breaks the rule (no `OPERATION`, another name, a name outside
`domain.vocabulary.ChangeOperation`) stops the import with `RegistryError`, so the API never starts with half
an action set.

**What is not built yet.** `PENDING` lists the vocabulary's names no module implements yet: `reanalyse`
(never built) and rev 2's new operations (ADR-117), each leaving the list in the change that adds its module.
`tests/changes/test_registry.py` holds the two together: every name of the vocabulary is either registered or
pending, never both, so a name cannot be forgotten and a stale pending entry fails the build.

**One way in, one body per operation** (owner, 2026-12-10; plan §3c rule 1). `POST /changes` and
`/changes/preview` take `OperationBody`: the union of every operation's `Args`, told apart by `operation`, so
the API document lists each action with its exact fields. A built operation's body is its module's `Args`;
a pending one's is fixed in `ops/_bodies.py` by the contract and moves into its module when it is built.
`reanalyse` alone has none (`NO_BODY`): a reread is not a change (L4.6). The test holds the union, the
registry and the vocabulary together.

**Not on a page yet.** `on_page` is what the two routes run: `NotBuilt` (501) for a pending operation, and for
`create`, applied through its proposal only while its id is reserved at the proposal (`PROPOSED_ONLY`; its
page path is L2.3's). The rename routes (`POST /requests/{id}/rename`, `/themes/{id}/rename`) are the same
`rename` as `POST /changes {operation: "rename"}`.
"""

import importlib
import pkgutil
from typing import Annotated

from pydantic import Field

from app.changes.ops._bodies import (
    AddNeedArgs,
    BugSeverityArgs,
    BugStatusArgs,
    CreateThemeArgs,
    DeleteNeedArgs,
    DeleteThemeArgs,
    EditNeedArgs,
    ExcludeArgs,
    IncludeArgs,
    MergeNeedsArgs,
    MergeThemeArgs,
    ReclassifyArgs,
    ReleaseArgs,
    SplitNeedArgs,
)
from app.changes.ops.base import Operation
from app.changes.ops.create import CreateArgs
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.changes.ops.place import PlaceArgs
from app.changes.ops.rename import RenameArgs
from app.changes.ops.reprioritize import ReprioritizeArgs
from app.domain.vocabulary import CHANGE_OPERATIONS, ChangeOperation

PROTOCOL = "base"  # `ops/base.py`: what every operation provides, not an operation

# The vocabulary's names with no module yet. An operation's change removes its name from here (and the test
# says so if it does not).
PENDING: frozenset[ChangeOperation] = frozenset(
    {
        "reanalyse",
        "exclude",
        "include",
        "release",
        "create_theme",
        "merge_theme",
        "delete_theme",
        "edit_need",
        "split_need",
        "merge_needs",
        "add_need",
        "delete_need",
        "bug_status",
        "bug_severity",
        "reclassify",
    }
)


class RegistryError(RuntimeError):
    """A module of `app/changes/ops/` that is not a well-formed operation (see the module docstring)."""


def operation_modules() -> list[str]:
    """The modules that declare an operation, by name, sorted: every module but the protocol and helpers."""
    return sorted(
        m.name for m in pkgutil.iter_modules(__path__) if m.name != PROTOCOL and not m.name.startswith("_")
    )


def discover() -> dict[ChangeOperation, Operation]:
    """Every operation of the package, by name, each checked against the rule of the module docstring."""
    found: dict[ChangeOperation, Operation] = {}
    for name in operation_modules():
        module = importlib.import_module(f"{__name__}.{name}")
        declared = getattr(module, "OPERATION", None)
        if declared is None:
            raise RegistryError(f"ops/{name}.py declares no OPERATION")
        if declared.name != name:
            raise RegistryError(
                f"ops/{name}.py declares {declared.name!r}: a module is named after its operation"
            )
        if declared.name not in CHANGE_OPERATIONS:
            raise RegistryError(f"{declared.name!r} is not in domain.vocabulary.ChangeOperation")
        found[declared.name] = declared
    return found


OPERATIONS: dict[ChangeOperation, Operation] = discover()

NO_BODY: frozenset[ChangeOperation] = frozenset({"reanalyse"})  # in the vocabulary, never a body
PROPOSED_ONLY: frozenset[ChangeOperation] = frozenset({"create"})  # registered, applied through a proposal

OperationBody = Annotated[
    # built (each module's `Args`)
    RenameArgs
    | MergeArgs
    | MoveArgs
    | DeleteArgs
    | PlaceArgs
    | ReprioritizeArgs
    | CreateArgs
    # rev 2, pending (`ops/_bodies.py`)
    | ExcludeArgs
    | IncludeArgs
    | ReleaseArgs
    | EditNeedArgs
    | SplitNeedArgs
    | MergeNeedsArgs
    | AddNeedArgs
    | DeleteNeedArgs
    | CreateThemeArgs
    | MergeThemeArgs
    | DeleteThemeArgs
    | BugStatusArgs
    | BugSeverityArgs
    | ReclassifyArgs,
    Field(discriminator="operation"),
]


class NotBuilt(KeyError):
    """An operation the API takes a body for but cannot run from a page yet (see the module docstring)."""

    def __init__(self, name: ChangeOperation, why: str) -> None:
        super().__init__(name)
        self.name, self.why = name, why

    def __str__(self) -> str:
        return f"{self.name}: {self.why}"


def operation(name: ChangeOperation) -> Operation:
    """The operation of that name; `NotBuilt` (a `KeyError`) for one no module implements yet (`PENDING`)."""
    try:
        return OPERATIONS[name]
    except KeyError:
        raise NotBuilt(name, "not built yet") from None


def on_page(name: ChangeOperation) -> Operation:
    """The operation `POST /changes` and `/changes/preview` run: `NotBuilt` for one not built yet, or one
    applied through its proposal only (`PROPOSED_ONLY`)."""
    if name in PROPOSED_ONLY:
        raise NotBuilt(name, "applied through its proposal only: its id is reserved when it is proposed")
    return operation(name)
