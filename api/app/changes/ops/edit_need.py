"""Reword a need, or change its kind (LN.2, ADR-118): the PO corrects what René read. Pure.

Her sentence is shown instead of René's (`po_statement`, as `po_title` is for a request); René's stays. Typing
René's own sentence back clears hers. The kind (feature / bug) may change too.

- Checks: something changes (`unchanged` otherwise).
- Writes: her sentence, the kind, and the feedback's reading frozen (`FreezeReading`): the next reading and a
  reset keep her version. The need's vector follows her words at the next embedding pass (`changes.store`).
- Inverse: her sentence and the kind as they were, while the need still reads as this edit left it.
"""

from typing import Any, ClassVar, Literal, Self

from pydantic import model_validator

from app.changes.ops._bodies import Statement
from app.changes.ops._needs import NEED, kept_need, need_named
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    FreezeReading,
    Inverse,
    OperationRefused,
    SetNeedKind,
    SetNeedStatement,
    World,
    Write,
    need_ref,
    request_key,
    shown,
)
from app.domain.vocabulary import ChangeOperation, NeedKind


class EditNeedArgs(OperationArgs):
    """The PO's own sentence for a need (`po_statement`; René's is kept) and / or its kind (LN.2)."""

    operation: Literal["edit_need"] = "edit_need"
    need: int
    statement: Statement | None = None
    kind: NeedKind | None = None

    @model_validator(mode="after")
    def _changes_something(self) -> Self:
        if self.statement is None and self.kind is None:
            raise ValueError("edit_need changes the statement, the kind or both")
        return self


class EditNeed(Defaults):
    name: ClassVar[ChangeOperation] = "edit_need"
    Args = EditNeedArgs

    def reads(self, args: EditNeedArgs) -> list[str]:
        return [need_ref(args.need)]

    def change(self, args: EditNeedArgs, world: World) -> ChangeDraft:
        need = world.need(args.need)
        own = need.po_statement
        if args.statement is not None:
            typed = " ".join(args.statement.split())
            own = None if typed == need.statement else typed  # René's own words back: hers cleared
        kind = need.kind if args.kind is None else args.kind
        if (own, kind) == (need.po_statement, need.kind):
            raise OperationRefused("unchanged", f"{need.key} already reads so")
        writes: list[Write] = []
        undo: list[Write] = []
        if own != need.po_statement:
            writes.append(SetNeedStatement(need.id, own))
            undo.append(SetNeedStatement(need.id, need.po_statement))
        if kind != need.kind:
            writes.append(SetNeedKind((need.id,), kind))
            undo.append(SetNeedKind((need.id,), need.kind))
        refresh = () if need.request_id is None else (need.request_id,)
        inverse = Inverse(
            "edit_need", (Expect(need_ref(need.id), True, {"own": own, "kind": kind}),), tuple(undo), refresh
        )
        return ChangeDraft(
            targets=[need.key, *([] if need.request_id is None else [request_key(need.request_id)])],
            before={NEED: kept_need(need) | {"kind": need.kind}},
            after={NEED: {"statement": shown(own, need.statement), "kind": kind}},
            inverse=inverse.as_json(),
            writes=(*writes, FreezeReading(need.feedback_id)),
            refresh=refresh,
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """`before` / `after`: the sentence as shown, or the kind when only the kind changed."""
        if undo:
            before, after = after, before
        need, was, now = need_named(before[NEED]), before[NEED], after[NEED]
        field = "kind" if was["statement"] == now["statement"] else "statement"
        return ChangeDetail(
            before=str(was[field]), after=str(now[field]), need=need, feedback=need.feedback_key
        )


OPERATION = EditNeed()
