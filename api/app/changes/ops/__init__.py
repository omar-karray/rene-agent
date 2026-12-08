"""The PO's operations on the analysis (ADR-063, ADR-065), one module each, pure: `rename`, `merge`, `move`,
`delete` (« Pas une demande »), `place`, TV.1's `reprioritize` (the PO's override of a request's
priority), and P7's `create` (a new request René wrote in the guided analysis; proposed only: it is not in
`OperationBody`, so no page applies it directly). Each holds its checks, diff and inverse; the rules they
share are in `app/domain/changes.py`, what each must provide in `ops/base.py`.

`OPERATIONS` is the one list the service and the API read: adding an operation (TV.1's `reprioritize`) is its
module and one line here. `OperationBody` is the API's body: the union of every operation's `Args`, told
apart by `operation`.
"""

from typing import Annotated

from pydantic import Field

from app.changes.ops import create, delete, merge, move, place, rename, reprioritize
from app.changes.ops.base import Operation
from app.changes.ops.delete import DeleteArgs
from app.changes.ops.merge import MergeArgs
from app.changes.ops.move import MoveArgs
from app.changes.ops.place import PlaceArgs
from app.changes.ops.rename import RenameArgs
from app.changes.ops.reprioritize import ReprioritizeArgs
from app.domain.vocabulary import ChangeOperation

OPERATIONS: dict[ChangeOperation, Operation] = {
    op.name: op
    for op in (
        rename.OPERATION,
        merge.OPERATION,
        move.OPERATION,
        delete.OPERATION,
        place.OPERATION,
        reprioritize.OPERATION,
        create.OPERATION,
    )
}

OperationBody = Annotated[
    RenameArgs | MergeArgs | MoveArgs | DeleteArgs | PlaceArgs | ReprioritizeArgs,
    Field(discriminator="operation"),
]


def operation(name: ChangeOperation) -> Operation:
    """The operation of that name; `KeyError` for one no module implements yet (`reanalyse`)."""
    return OPERATIONS[name]
