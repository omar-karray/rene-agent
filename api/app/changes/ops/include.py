"""« Remets FB-n » : a feedback the PO took out of the analysis brought back (L4.3, ADR-113). Pure.

The twin of `exclude` (`ops/exclude.flip`): checks the feedback is out (`unchanged` otherwise), writes
`feedback.excluded_at` back to NULL; its inverse takes it out again while it is still in. The next « analyse »
takes it with the feedback of its state (new, partial), as code derives it.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.changes.ops.exclude import flip, flipped
from app.domain.changes import ChangeDetail, ChangeDraft, World, feedback_ref
from app.domain.vocabulary import ChangeOperation


class IncludeArgs(OperationArgs):
    """« Remets FB-n » : the feedback back into the analysis."""

    operation: Literal["include"] = "include"
    feedback: int


class Include(Defaults):
    name: ClassVar[ChangeOperation] = "include"
    Args = IncludeArgs

    def reads(self, args: IncludeArgs) -> list[str]:
        return [feedback_ref(args.feedback)]

    def change(self, args: IncludeArgs, world: World) -> ChangeDraft:
        return flip(self.name, args.feedback, False, world)

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        return flipped(before, after, undo=undo)


OPERATION = Include()
