"""Delete a request (ADR-065; rev 2, LT 5b, ADR-117): the PO says what happens to its needs. Pure.

- « Sans suite » (`excluded`, the default: « Pas une demande », as before rev 2): its needs ask for nothing;
  grouping never reads them again, so the next run cannot bring the request back.
- « Plus tard » (`later`): the request was a bad grouping; its needs go back to the waiting queue, to be
  placed again in the next « analyse ».

Moving its needs elsewhere is a merge or a place, not a delete.

- Checks: the request holds no live story and no PO priority (`removable`: they would lose their request;
  René offers to deal with them first).
- Writes: its needs open and set aside as she chose, then the row deleted (its evidence and the agent's scores
  go with it; its soft-deleted stories lose it, `ON DELETE SET NULL`).
- The log keeps the row whole, its need ids and its soft-deleted stories (`before`), so an undo puts it back
  with the same id, its needs in it and those stories linked to it again (`LinkStories`).
- Inverse: while every need is still set aside as this delete left it, and in no request.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._needs import aside
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteRequest,
    Expect,
    InsertRequest,
    Inverse,
    LinkStories,
    SetNeeds,
    World,
    Write,
    named,
    need_ref,
    removable,
    request_key,
    snapshot,
)
from app.domain.vocabulary import ChangeOperation, NeedAside

CHOICE = "choice"  # what an entry keeps of the PO's choice (absent before rev 2: « sans suite »)


class DeleteArgs(OperationArgs):
    operation: Literal["delete"] = "delete"
    request: int
    choice: NeedAside = "excluded"  # « Sans suite », as « Pas une demande » before rev 2


def stories_back(deleted: tuple[int, ...], request_id: int) -> tuple[Write, ...]:
    """The soft-deleted stories a removed request had, linked back by an undo that puts it back."""
    return (LinkStories(deleted, request_id),) if deleted else ()


class Delete(Defaults):
    name: ClassVar[ChangeOperation] = "delete"
    Args = DeleteArgs

    def reads(self, args: DeleteArgs) -> list[str]:
        return [request_key(args.request)]

    def chosen(self, args: DeleteArgs, choice: NeedAside | None) -> DeleteArgs:
        """The PO's choice at the click (LT 5b, rev 2 layer 4b: the card asks « Sans suite » or « Plus tard »
        for the request's needs) over the one proposed; none given: the one proposed."""
        return args if choice is None else args.model_copy(update={"choice": choice})

    def change(self, args: DeleteArgs, world: World) -> ChangeDraft:
        request = world.request(args.request)
        removable(request, "delete")
        needs, facts = request.need_ids, aside(args.choice)
        # « Sans suite » expects the facts an entry before rev 2 expected, so both read the same.
        expected = (
            {"request": None, **facts} if args.choice == "later" else {"request": None, "excluded": True}
        )
        inverse = Inverse(
            "delete",
            (
                Expect(request.key, exists=False),
                *(Expect(need_ref(n), True, expected) for n in needs),
            ),
            (
                InsertRequest(request.row),
                SetNeeds(needs, request.row.id),
                *stories_back(request.deleted_stories, request.row.id),
            ),
            refresh=(request.row.id,),
        )
        kept = snapshot(request) | (
            {"stories": list(request.deleted_stories)} if request.deleted_stories else {}
        )
        return ChangeDraft(
            targets=[request.key],
            before={request.key: kept},
            after={request.key: None, "excluded": list(needs)}
            | ({CHOICE: args.choice} if args.choice == "later" else {}),
            inverse=inverse.as_json(),
            writes=(SetNeeds(needs, None, **facts), DeleteRequest(request.row.id)),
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
            choice=after.get(CHOICE, "excluded"),
        )


OPERATION = Delete()
