"""The PO's severity over code's triage (LB.1, ADR-119, amends ADR-042's « no PO override »). Pure.

Code's severity stays computed (`prioritization/rules/triage.py`); hers is shown beside it, with her note,
as `reprioritize` is for a feature. `severity` null lifts it: code's stands again.

- Checks: the request is a bug (`not_bug`); the override changes (`unchanged`: same severity and note).
- Writes: `request.po_severity` and its note, and the keep mark.
- Inverse: the override as it was, while the request is still a bug with the override this change set.
"""

from typing import Any, ClassVar, Literal, Self

from pydantic import model_validator

from app.changes.ops._bodies import Note
from app.changes.ops.base import Defaults, OperationArgs
from app.changes.ops.bug_status import bug
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    OperationRefused,
    SetSeverity,
    Target,
    World,
    named,
    named_now,
    request_key,
)
from app.domain.vocabulary import ChangeOperation, Severity

CODE = "code"  # how an entry names « code's severity stands » (no override)


class BugSeverityArgs(OperationArgs):
    """The PO's severity over code's triage, with her note; `severity` null lifts it (code's again)."""

    operation: Literal["bug_severity"] = "bug_severity"
    request: int
    severity: Severity | None
    note: Note | None = None

    @model_validator(mode="after")
    def _note_with_severity(self) -> Self:
        if self.severity is None and self.note is not None:
            raise ValueError("a note goes with a severity (`request.po_severity_note`)")
        return self


class OverrideSeverity(Defaults):
    name: ClassVar[ChangeOperation] = "bug_severity"
    Args = BugSeverityArgs

    def reads(self, args: BugSeverityArgs) -> list[str]:
        return [request_key(args.request)]

    def change(self, args: BugSeverityArgs, world: World) -> ChangeDraft:
        request = bug(world, args.request, self.name)
        row = request.row
        if (args.severity, args.note) == (row.po_severity, row.po_severity_note):
            raise OperationRefused("unchanged", f"{request.key} already has that severity")
        expected = request.undo_facts()["bug"] | {"severity": args.severity, "note": args.note}
        inverse = Inverse(
            "bug_severity",
            (Expect(request.key, True, {"kind": "bug", "bug": expected}),),
            (SetSeverity(row.id, row.po_severity, row.po_severity_note),),
        )
        return ChangeDraft(
            targets=[request.key],
            before={
                request.key: named_now(request) | {"severity": row.po_severity, "note": row.po_severity_note}
            },
            after={request.key: {"severity": args.severity, "note": args.note}},
            inverse=inverse.as_json(),
            writes=(SetSeverity(row.id, args.severity, args.note), Keep(Target("request", row.id))),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """`before` / `after`: the PO's severity, or « code » when code's stands."""
        if undo:
            before, after = after, before
        key = next(iter(before))
        return ChangeDetail(
            before=before[key]["severity"] or CODE,
            after=after[key]["severity"] or CODE,
            subject=named(key, before[key]),
            note=after[key]["note"],
        )


OPERATION = OverrideSeverity()
