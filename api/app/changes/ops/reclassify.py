"""« Ce n'est pas un bug », or the reverse (LB.1, ADR-119): the request's kind, its needs' kind following.
Pure.

A feature is ranked by RICE from then on; a bug is triaged by severity. A bug's own facts (the PO's status and
severity) do not survive the change to a feature (`request.bug_facts` CHECK): the log keeps them, and
« Annuler » puts them back.

- Checks: the kind changes (`unchanged`); a feature with the PO's priority does not become a bug
  (`has_po_priority`: bugs are not ranked; René offers to remove it first).
- Writes: the request's kind (its bug facts cleared when it leaves `bug`), every need's kind, the keep mark.
- Inverse: the request's kind and bug facts, and each need's kind, as they were; while the request is of the
  kind this change set and holds the same needs.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    OperationRefused,
    SetBugStatus,
    SetNeedKind,
    SetRequestKind,
    SetSeverity,
    Target,
    World,
    Write,
    named,
    named_now,
    request_key,
)
from app.domain.vocabulary import ChangeOperation, NeedKind


class ReclassifyArgs(OperationArgs):
    """« Ce n'est pas un bug », or the reverse: the request's kind, its needs' kind following."""

    operation: Literal["reclassify"] = "reclassify"
    request: int
    kind: NeedKind


class Reclassify(Defaults):
    name: ClassVar[ChangeOperation] = "reclassify"
    Args = ReclassifyArgs

    def reads(self, args: ReclassifyArgs) -> list[str]:
        return [request_key(args.request)]

    def change(self, args: ReclassifyArgs, world: World) -> ChangeDraft:
        request = world.request(args.request)
        row, was = request.row, request.row.kind
        if args.kind == was:
            raise OperationRefused("unchanged", f"{request.key} is already a {was}")
        if args.kind == "bug" and request.po_priority:
            raise OperationRefused(
                "has_po_priority", f"{request.key} has the PO's priority: a bug is not ranked"
            )
        bugs = set(request.bug_needs)
        features = tuple(n for n in request.need_ids if n not in bugs)
        undo: list[Write] = [SetRequestKind(row.id, "bug" if was == "bug" else "feature")]
        if was == "bug":  # back to a bug first, then its facts (`bug_facts` CHECK)
            undo += [
                SetBugStatus(row.id, row.bug_status),
                SetSeverity(row.id, row.po_severity, row.po_severity_note),
            ]
        undo += [SetNeedKind(request.bug_needs, "bug")] if request.bug_needs else []
        undo += [SetNeedKind(features, "feature")] if features else []
        inverse = Inverse(
            "reclassify",
            (Expect(request.key, True, {"kind": args.kind, "needs": list(request.need_ids)}),),
            tuple(undo),
            refresh=(row.id,),
        )
        return ChangeDraft(
            targets=[request.key],
            before={request.key: named_now(request) | {"kind": was}},
            after={request.key: {"kind": args.kind}},
            inverse=inverse.as_json(),
            writes=(
                SetRequestKind(row.id, args.kind),
                *((SetNeedKind(request.need_ids, args.kind),) if request.need_ids else ()),
                Keep(Target("request", row.id)),
            ),
            refresh=(row.id,),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(iter(before))
        return ChangeDetail(
            before=str(before[key]["kind"]), after=str(after[key]["kind"]), subject=named(key, before[key])
        )


OPERATION = Reclassify()
