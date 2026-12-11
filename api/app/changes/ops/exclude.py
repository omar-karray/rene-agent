"""« Sors FB-n » : the whole feedback taken out of the analysis (« hors analyse », L4.3, ADR-113). Pure.

A feedback is the customers' words: it is never edited or deleted, only taken out of every « analyse » queue
and brought back (`include`). Its needs stay where they are: « hors analyse » says the feedback is not to be
analysed, not that what was read in it is wrong (that is `release`, `delete_need`). Distinct from
`reading_frozen_at`, which keeps a reading the PO shaped.

- Checks: the feedback is in the analysis (`unchanged` otherwise).
- Writes: `feedback.excluded_at`. Nothing derived follows: the queue and the feedback's state read the fact.
- Inverse: the feedback back in, while it is still out.

`include` is this module's twin (`ops/include.py`): `flip` writes both.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    OperationRefused,
    SetFeedbackOut,
    World,
    feedback_ref,
)
from app.domain.vocabulary import ChangeOperation

OUT = "out"  # what an entry keeps: the feedback out of the analysis, before and after


class ExcludeArgs(OperationArgs):
    """« Sors FB-n » : the whole feedback taken out of the analysis (`feedback.excluded_at`)."""

    operation: Literal["exclude"] = "exclude"
    feedback: int


def flip(name: ChangeOperation, feedback_id: int, out: bool, world: World) -> ChangeDraft:
    """The feedback taken out (`out`) or brought back; `unchanged` when it is so already."""
    feedback = world.feedback_item(feedback_id)
    if feedback.excluded == out:
        where = "out of" if out else "in"
        raise OperationRefused("unchanged", f"{feedback.key} is already {where} the analysis")
    inverse = Inverse(
        name,
        (Expect(feedback.key, True, {"excluded": out}),),
        (SetFeedbackOut(feedback.id, not out),),
    )
    return ChangeDraft(
        targets=[feedback.key],
        before={feedback.key: {OUT: not out}},
        after={feedback.key: {OUT: out}},
        inverse=inverse.as_json(),
        writes=(SetFeedbackOut(feedback.id, out),),
    )


def flipped(before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
    """A line: the feedback, and whether it is out (`after`: « out » or « in »)."""
    if undo:
        before, after = after, before
    key = next(iter(after))
    return ChangeDetail(
        before="out" if before[key][OUT] else "in",
        after="out" if after[key][OUT] else "in",
        feedback=key,
    )


class Exclude(Defaults):
    name: ClassVar[ChangeOperation] = "exclude"
    Args = ExcludeArgs

    def reads(self, args: ExcludeArgs) -> list[str]:
        return [feedback_ref(args.feedback)]

    def change(self, args: ExcludeArgs, world: World) -> ChangeDraft:
        return flip(self.name, args.feedback, True, world)

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        return flipped(before, after, undo=undo)


OPERATION = Exclude()
