"""Merge a request into another (ADR-065): the absorbed request's needs join the kept one, and the absorbed
request is deleted. Pure.

- Checks: two different requests; the absorbed one holds no story and no PO priority (they would lose their
  request: the PO merges the other way, or deals with them first).
- Writes: the absorbed request's needs into the kept one, the absorbed row deleted (its evidence and the
  agent's scores go with it), the keep mark on the kept request. Its centroid and evidence follow its needs.
- The log keeps the absorbed row whole and its need ids (`before`), so an undo puts it back with the same id
  and its needs return to it; its soft-deleted stories, which lost it, are linked to it again (rev 2,
  ADR-114). Redirects read the latest merge not undone (`changes.service.Changes.fate`).
- Inverse: while the kept request exists and still holds every need that moved.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.changes.ops.delete import stories_back
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteRequest,
    Expect,
    InsertRequest,
    Inverse,
    Keep,
    OperationRefused,
    SetNeeds,
    Target,
    World,
    named,
    need_ref,
    removable,
    request_key,
    snapshot,
    sorted_ids,
)
from app.domain.vocabulary import ChangeOperation


class MergeArgs(OperationArgs):
    operation: Literal["merge"] = "merge"
    absorbed: int  # the request that disappears
    into: int  # the request kept


class Merge(Defaults):
    name: ClassVar[ChangeOperation] = "merge"
    Args = MergeArgs

    def reads(self, args: MergeArgs) -> list[str]:
        return [request_key(args.absorbed), request_key(args.into)]

    def change(self, args: MergeArgs, world: World) -> ChangeDraft:
        absorbed, into = world.request(args.absorbed), world.request(args.into)
        if absorbed.row.id == into.row.id:
            raise OperationRefused("same_request", f"{into.key} cannot be merged into itself")
        removable(absorbed, "merge")
        moved = absorbed.need_ids
        inverse = Inverse(
            "merge",
            (
                Expect(into.key),
                Expect(absorbed.key, exists=False),
                *(Expect(need_ref(n), True, {"request": into.row.id}) for n in moved),
            ),
            (
                InsertRequest(absorbed.row),
                SetNeeds(moved, absorbed.row.id),
                *stories_back(absorbed.deleted_stories, absorbed.row.id),
            ),
            refresh=(absorbed.row.id, into.row.id),
        )
        return ChangeDraft(
            targets=[into.key, absorbed.key],
            before={
                absorbed.key: snapshot(absorbed),
                into.key: {"title": into.naming.shown, "needs": list(into.need_ids)},
            },
            after={
                absorbed.key: None,
                into.key: {"title": into.naming.shown, "needs": list(sorted_ids([*into.need_ids, *moved]))},
            },
            inverse=inverse.as_json(),
            writes=(
                SetNeeds(moved, into.row.id),
                DeleteRequest(absorbed.row.id),
                Keep(Target("request", into.row.id)),
            ),
            refresh=(into.row.id,),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        absorbed = next(key for key, value in after.items() if value is None)
        into = next(key for key in after if key != absorbed)
        return ChangeDetail(
            before=absorbed,
            after=into,
            subject=named(absorbed, before[absorbed]),
            destination=named(into, after[into]),
            needs=len(before[absorbed]["needs"]),
            total=len(after[into]["needs"]),
        )


OPERATION = Merge()
