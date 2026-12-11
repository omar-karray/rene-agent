"""The PO's decision on a bug before it is sent (LB.1, ADR-119). Pure.

« À trier » (nothing decided: stored as NULL, which reads as it), « À corriger » (it takes its place in the
sprint's bug reserve), « Ne sera pas corrigé » (with the PO's reason, kept in the change log: the body
requires it).

- Checks: the request is a bug (`not_bug`: a feature is ranked, not triaged); the status changes
  (`unchanged`).
- Writes: `request.bug_status`, and the keep mark: a reset keeps her decision with the request.
- Inverse: the status as it was, while the request is still a bug at the status this change set.
"""

from typing import Any, ClassVar, Literal, Self

from pydantic import model_validator

from app.changes.ops._bodies import Note
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    OperationRefused,
    RequestState,
    SetBugStatus,
    Target,
    World,
    named,
    named_now,
    request_key,
)
from app.domain.vocabulary import BugStatus, ChangeOperation

UNTRIAGED: BugStatus = "to_triage"  # what a NULL status reads as


class BugStatusArgs(OperationArgs):
    """« À trier » · « À corriger » · « Ne sera pas corrigé », the last with her reason."""

    operation: Literal["bug_status"] = "bug_status"
    request: int
    status: BugStatus
    note: Note | None = None

    @model_validator(mode="after")
    def _reason_for_wont_fix(self) -> Self:
        if self.status == "wont_fix" and self.note is None:
            raise ValueError("« ne sera pas corrigé » takes the PO's reason (note)")
        return self


def bug(world: World, request_id: int, operation: str) -> RequestState:
    """The request, refused when it is not a bug (`not_bug`)."""
    request = world.request(request_id)
    if request.row.kind != "bug":
        raise OperationRefused("not_bug", f"{request.key} is not a bug: {operation} refused")
    return request


class SetStatus(Defaults):
    name: ClassVar[ChangeOperation] = "bug_status"
    Args = BugStatusArgs

    def reads(self, args: BugStatusArgs) -> list[str]:
        return [request_key(args.request)]

    def change(self, args: BugStatusArgs, world: World) -> ChangeDraft:
        request = bug(world, args.request, self.name)
        was = request.row.bug_status
        stored = None if args.status == UNTRIAGED else args.status
        if stored == was:
            raise OperationRefused("unchanged", f"{request.key} is already {args.status}")
        expected = request.undo_facts()["bug"] | {"status": stored}
        inverse = Inverse(
            "bug_status",
            (Expect(request.key, True, {"kind": "bug", "bug": expected}),),
            (SetBugStatus(request.row.id, was),),
        )
        return ChangeDraft(
            targets=[request.key],
            before={request.key: named_now(request) | {"status": was or UNTRIAGED}},
            after={request.key: {"status": args.status, "note": args.note}},
            inverse=inverse.as_json(),
            writes=(SetBugStatus(request.row.id, stored), Keep(Target("request", request.row.id))),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        key = next(iter(before))
        return ChangeDetail(
            before=str(before[key]["status"]),
            after=str(after[key]["status"]),
            subject=named(key, before[key]),
            note=after[key].get("note"),
        )


OPERATION = SetStatus()
