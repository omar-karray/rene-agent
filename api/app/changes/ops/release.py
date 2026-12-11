"""Release a need from its request (L4.6, ADR-113): it landed there by the analysis' mistake, and it has no
new home. Pure.

The PO chooses at the click, never the model: « Plus tard » (`later`: open, it comes back with the waiting
needs in the next « analyse ») or « Sans suite » (`excluded`: out for good, unless she brings it back).

- Checks: the need is in a request (`not_placed` otherwise: an open need is placed or set aside, not
  released), and is not that request's last need (`last_need`: René proposes the merge or « Pas une demande »
  instead).
- Writes: the need open and set aside as she chose, and the keep mark on the request it left: a reset keeps
  that request without it. The request's centroid and evidence follow its needs.
- Inverse: the need back into that request, while the request still exists and the need is still open and
  set aside as this release left it.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._needs import NEED, aside, kept_need, need_named
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    OperationRefused,
    SetNeeds,
    Target,
    World,
    named,
    need_ref,
    request_key,
)
from app.domain.vocabulary import ChangeOperation, NeedAside


class ReleaseArgs(OperationArgs):
    """A need out of its request, open again: « Plus tard » (`later`) or « Sans suite » (`excluded`), the
    PO's choice at the click (L4.6)."""

    operation: Literal["release"] = "release"
    need: int
    choice: NeedAside


class Release(Defaults):
    name: ClassVar[ChangeOperation] = "release"
    Args = ReleaseArgs

    def reads(self, args: ReleaseArgs) -> list[str]:
        return [need_ref(args.need)]

    def change(self, args: ReleaseArgs, world: World) -> ChangeDraft:
        need = world.need(args.need)
        if need.request_id is None:
            raise OperationRefused("not_placed", f"{need.key} is in no request")
        left = world.request(need.request_id)
        if left.need_ids == (need.id,):
            raise OperationRefused("last_need", f"{need.key} is the last need of {left.key}")
        facts = aside(args.choice)
        inverse = Inverse(
            "release",
            (Expect(need_ref(need.id), True, {"request": None, **facts}), Expect(left.key)),
            (SetNeeds((need.id,), left.row.id),),
            refresh=(left.row.id,),
        )
        return ChangeDraft(
            targets=[need.key, left.key],
            before={NEED: kept_need(need), left.key: {"title": left.naming.shown}},
            after={NEED: {"request": None, "choice": args.choice}},
            inverse=inverse.as_json(),
            writes=(SetNeeds((need.id,), None, **facts), Keep(Target("request", left.row.id))),
            refresh=(left.row.id,),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """The need, the request it left, the PO's choice; an undo reads the other way (back into it)."""
        if undo:
            before, after = after, before
        need = need_named(before[NEED])
        left = request_key(before[NEED]["request"])
        source = named(left, before.get(left))
        return ChangeDetail(
            before="" if undo else left,
            after=left if undo else "",
            need=need,
            source=None if undo else source,
            destination=source if undo else None,
            feedback=need.feedback_key,
            choice=after[NEED]["choice"],
        )


OPERATION = Release()
