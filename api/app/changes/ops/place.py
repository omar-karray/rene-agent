"""Place a need into a request (ADR-065): from another request, from the open needs, or from those set aside.
Pure.

- Checks: the need is not already in that request, and is not its request's last need (that request would be
  left empty: the PO merges or deletes it instead).
- Writes: the need into the request (no longer set aside), and the keep mark on the request: a reset keeps it
  with the need. Both requests' centroids and evidence follow their needs.
- Inverse: the need back where it was (its request, open, or set aside), while it is still in the request this
  place set and the request it left still exists.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    NeedNamed,
    OperationRefused,
    SetNeeds,
    Target,
    World,
    named,
    need_ref,
    request_key,
)
from app.domain.keys import format_key
from app.domain.vocabulary import ChangeOperation

NEED = "need"  # the key under which an entry keeps the need


class PlaceArgs(OperationArgs):
    operation: Literal["place"] = "place"
    need: int
    request: int


class Place(Defaults):
    name: ClassVar[ChangeOperation] = "place"
    Args = PlaceArgs

    def reads(self, args: PlaceArgs) -> list[str]:
        return [need_ref(args.need), request_key(args.request)]

    def change(self, args: PlaceArgs, world: World) -> ChangeDraft:
        need, request = world.need(args.need), world.request(args.request)
        left = need.request_id
        if left == request.row.id:
            raise OperationRefused("same_request", f"need {need.id} is already in {request.key}")
        expect = [Expect(need_ref(need.id), True, {"request": request.row.id, "excluded": False})]
        before: dict[str, Any] = {
            NEED: {
                "id": need.id,
                "feedback_id": need.feedback_id,
                "statement": need.statement,
                "request": left,
                "excluded": need.excluded,
                "later": need.later,
                "kind": need.kind,
            },
            request.key: {"title": request.naming.shown},
        }
        targets = [request.key]
        if left is not None:
            source = world.request(left)
            if source.need_ids == (need.id,):
                raise OperationRefused("last_need", f"need {need.id} is the last of {source.key}")
            expect.append(Expect(source.key))
            before[source.key] = {"title": source.naming.shown}
            targets.append(source.key)
        refresh = tuple(sorted({request.row.id} | ({left} if left is not None else set())))
        # Undo puts the need back as it was: in its request, or open, « plus tard » or « sans suite » again.
        back = SetNeeds((need.id,), left, need.excluded, need.later)
        inverse = Inverse("place", tuple(expect), (back,), refresh)
        return ChangeDraft(
            targets=targets,
            before=before,
            after={NEED: {"request": request.row.id, "excluded": False}},
            inverse=inverse.as_json(),
            writes=(SetNeeds((need.id,), request.row.id), Keep(Target("request", request.row.id))),
            refresh=refresh,
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        need = before[NEED]
        left, went = need["request"], after[NEED]["request"]
        return ChangeDetail(
            before=request_key(left) if left is not None else "",
            after=request_key(went),
            need=NeedNamed(
                id=need["id"],
                feedback_key=format_key("feedback", need["feedback_id"]),
                statement=need["statement"],
                kind=need.get("kind"),
            ),
            source=None if left is None else named(request_key(left), before.get(request_key(left))),
            destination=named(request_key(went), before.get(request_key(went))),
        )


OPERATION = Place()
