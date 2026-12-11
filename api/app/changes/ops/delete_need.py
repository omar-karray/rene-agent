"""Delete a need (LN.2, ADR-118): « ce besoin n'existe pas », René invented it. Pure.

Unlike « Sans suite » (it exists, it goes nowhere: `release`), the row goes. The log keeps it whole, so
« Annuler » brings it back with its key and its place.

- Checks: it is not its request's last need (`last_need`: the PO merges or deletes the request instead).
- Writes: the row deleted, and the feedback's reading frozen: the next reading and a reset do not read it
  again. Its request's evidence and centroid follow.
- Inverse: the need back, while its key is still free and its request still exists.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._needs import NEED, kept_need, need_named
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteNeed,
    Expect,
    FreezeReading,
    InsertNeed,
    Inverse,
    OperationRefused,
    World,
    need_ref,
    request_key,
)
from app.domain.vocabulary import ChangeOperation


class DeleteNeedArgs(OperationArgs):
    """« Ce besoin n'existe pas » (LN.2): the row deleted, kept whole in the log for « Annuler »."""

    operation: Literal["delete_need"] = "delete_need"
    need: int


class DeleteInventedNeed(Defaults):
    name: ClassVar[ChangeOperation] = "delete_need"
    Args = DeleteNeedArgs

    def reads(self, args: DeleteNeedArgs) -> list[str]:
        return [need_ref(args.need)]

    def change(self, args: DeleteNeedArgs, world: World) -> ChangeDraft:
        need = world.need(args.need)
        held = need.request_id
        if held is not None and world.request(held).need_ids == (need.id,):
            raise OperationRefused("last_need", f"{need.key} is the last need of {request_key(held)}")
        refresh = () if held is None else (held,)
        inverse = Inverse(
            "delete_need",
            (Expect(need_ref(need.id), exists=False), *(Expect(request_key(r)) for r in refresh)),
            (InsertNeed(need.whole()),),
            refresh,
        )
        return ChangeDraft(
            targets=[need.key, *(request_key(r) for r in refresh)],
            before={NEED: kept_need(need)},
            after={NEED: None},
            inverse=inverse.as_json(),
            writes=(DeleteNeed(need.id), FreezeReading(need.feedback_id)),
            refresh=refresh,
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        need = need_named(before[NEED])
        return ChangeDetail(before=need.statement, after="", need=need, feedback=need.feedback_key)


OPERATION = DeleteInventedNeed()
