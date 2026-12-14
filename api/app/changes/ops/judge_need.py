"""Judge a need otherwise (the two-step analysis, ADR-127 (3)): the PO's verdict over grounding's. Pure.

Grounding judged the need against the product's documentation (`resolution`, ADR-059): « Nouveau »,
« Limite connue », « Déjà possible », « Déjà livré », « Défaut ». The PO may know better (a limit the wiki
does not document yet, a capability that exists in a plan the customer does not have): their verdict replaces
grounding's, the reason grounding wrote stays (the log says whose the verdict is).

- Checks: the verdict changes (`unchanged` otherwise); a need in a request keeps a verdict that asks for one
  (`placed`: « Déjà possible » or « Déjà livré » on a placed need would leave its request holding a need that
  asks nothing; the PO takes it out first).
- Writes: the verdict, and the feedback's reading frozen (`FreezeReading`): the next reading and a reset keep
  the PO's version, as for a reworded need. A verdict that asks for no request takes the need out of the
  guided analysis's routes (`requests/store.open_needs` reads requestable verdicts only).
- Inverse: the verdict as it was, while the need exists.
"""

from typing import Any, ClassVar, Literal, cast

from app.changes.ops._needs import NEED, kept_need, need_named
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    FreezeReading,
    Inverse,
    OperationRefused,
    SetNeedResolution,
    World,
    need_ref,
    request_key,
)
from app.domain.vocabulary import REQUESTABLE, ChangeOperation, Resolution

VERDICT = "verdict"  # the key under which an entry keeps the verdict, before and after


class JudgeNeedArgs(OperationArgs):
    """The PO's verdict on a need (`resolution`), over grounding's."""

    operation: Literal["judge_need"] = "judge_need"
    need: int
    resolution: Resolution


class JudgeNeed(Defaults):
    name: ClassVar[ChangeOperation] = "judge_need"
    Args = JudgeNeedArgs

    def reads(self, args: JudgeNeedArgs) -> list[str]:
        return [need_ref(args.need)]

    def change(self, args: JudgeNeedArgs, world: World) -> ChangeDraft:
        need = world.need(args.need)
        was = cast(Resolution | None, need.whole().resolution)  # a stored verdict: one of the list
        if was == args.resolution:
            raise OperationRefused("unchanged", f"{need.key} is already judged so")
        if need.request_id is not None and args.resolution not in REQUESTABLE:
            raise OperationRefused(
                "placed", f"{need.key} is in {request_key(need.request_id)}: take it out first"
            )
        inverse = Inverse(
            "judge_need",
            (Expect(need_ref(need.id)),),
            (SetNeedResolution(need.id, was),),
        )
        return ChangeDraft(
            targets=[need.key],
            before={NEED: kept_need(need), VERDICT: was},
            after={NEED: kept_need(need), VERDICT: args.resolution},
            inverse=inverse.as_json(),
            writes=(SetNeedResolution(need.id, args.resolution), FreezeReading(need.feedback_id)),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """`before` / `after`: the verdicts (empty: not judged)."""
        if undo:
            before, after = after, before
        need = need_named(before[NEED])
        return ChangeDetail(
            before=before[VERDICT] or "", after=after[VERDICT] or "", need=need, feedback=need.feedback_key
        )


OPERATION = JudgeNeed()
