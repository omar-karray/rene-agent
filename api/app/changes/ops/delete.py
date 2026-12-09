"""« Pas une demande »: delete a request whose needs ask for nothing (ADR-065). Pure.

The request is deleted and its needs are set aside (`excluded_at`): grouping never reads them again, so the
next run cannot bring the request back. Moving its needs elsewhere is a merge or a place, not a delete.

- Checks: the request holds no story and no PO priority (they would lose their request).
- Writes: its needs open and excluded, then the row deleted (its evidence and the agent's scores go with it).
- The log keeps the row whole and its need ids (`before`), so an undo puts it back with the same id.
- Inverse: while every need is still set aside and in no request.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteRequest,
    Expect,
    InsertRequest,
    Inverse,
    SetNeeds,
    World,
    named,
    need_ref,
    removable,
    request_key,
    snapshot,
)
from app.domain.vocabulary import ChangeOperation


class DeleteArgs(OperationArgs):
    operation: Literal["delete"] = "delete"
    request: int


class Delete(Defaults):
    name: ClassVar[ChangeOperation] = "delete"
    Args = DeleteArgs

    def reads(self, args: DeleteArgs) -> list[str]:
        return [request_key(args.request)]

    def change(self, args: DeleteArgs, world: World) -> ChangeDraft:
        request = world.request(args.request)
        removable(request, "delete")
        needs = request.need_ids
        inverse = Inverse(
            "delete",
            (
                Expect(request.key, exists=False),
                *(Expect(need_ref(n), True, {"request": None, "excluded": True}) for n in needs),
            ),
            (InsertRequest(request.row), SetNeeds(needs, request.row.id)),
            refresh=(request.row.id,),
        )
        return ChangeDraft(
            targets=[request.key],
            before={request.key: snapshot(request)},
            after={request.key: None, "excluded": list(needs)},
            inverse=inverse.as_json(),
            writes=(SetNeeds(needs, None, excluded=True), DeleteRequest(request.row.id)),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(k for k in before if k.startswith("REQ-"))
        return ChangeDetail(
            before=key,
            after="",
            subject=named(key, before[key]),
            needs=len(before[key]["needs"]),
        )


OPERATION = Delete()
