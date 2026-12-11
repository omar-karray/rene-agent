"""Add a need René missed (LN.2, ADR-118): « tu as oublié … ». Pure.

The PO's need, of origin `po`, at the id reserved before it exists (`reserves`), in her words, with at least
one quote that copies the customer's (`not_verbatim` otherwise, the reading's own check). It starts open;
it is then placed like any need. Its provenance is the latest run (`read_run_id`).

- Checks: the id is free; every quote is verbatim in the feedback.
- Writes: the need, and the feedback's reading frozen: the next reading and a reset keep it. Its vector comes
  at the next embedding pass.
- Inverse: the need deleted, while it is still open and untouched (placed or set aside since: refused).
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._bodies import Quotes, Statement
from app.changes.ops._needs import NEED, need_named, verbatim
from app.changes.ops.base import Defaults, OperationArgs, reserved
from app.domain.changes import (
    LATEST_RUN,
    ChangeDetail,
    ChangeDraft,
    DeleteNeed,
    Expect,
    FreezeReading,
    InsertNeed,
    Inverse,
    NeedRow,
    OperationRefused,
    Reserved,
    World,
    feedback_ref,
    need_key,
    need_ref,
)
from app.domain.vocabulary import ChangeOperation, NeedKind


class AddNeedArgs(OperationArgs):
    """A need René missed (LN.2), with an id reserved before it exists; it starts open (`origin` `po`)."""

    operation: Literal["add_need"] = "add_need"
    need: int | None = None  # reserved (when proposed, or by the service on a page)
    feedback: int
    kind: NeedKind
    statement: Statement
    quotes: Quotes


class AddNeed(Defaults):
    name: ClassVar[ChangeOperation] = "add_need"
    Args = AddNeedArgs
    reserves: ClassVar[dict[str, Reserved]] = {"need": "need"}

    def reads(self, args: AddNeedArgs) -> list[str]:
        return [feedback_ref(args.feedback), need_ref(reserved(args.need, "add_need")), LATEST_RUN]

    def change(self, args: AddNeedArgs, world: World) -> ChangeDraft:
        need_id, feedback = reserved(args.need, "add_need"), world.feedback_item(args.feedback)
        if world.needs.get(need_id) is not None:  # applied already: `decide` answers before this
            raise OperationRefused("not_open", f"{need_key(need_id)} exists already")
        row = NeedRow(
            id=need_id,
            feedback_id=feedback.id,
            position=feedback.last_position + 1,
            kind=args.kind,
            statement=" ".join(args.statement.split()),
            quotes=verbatim(args.quotes, feedback),
            module=None,
            read_run_id=world.latest_run(),
            origin="po",
        )
        kept = {"id": need_id, "feedback_id": feedback.id, "statement": row.statement, "kind": row.kind}
        inverse = Inverse(
            "add_need",
            (Expect(need_ref(need_id), True, {"request": None, "excluded": False, "later": False}),),
            (DeleteNeed(need_id),),
        )
        return ChangeDraft(
            targets=[need_key(need_id), feedback.key],
            before={NEED: None},
            after={NEED: kept},
            inverse=inverse.as_json(),
            writes=(InsertNeed(row), FreezeReading(feedback.id)),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        if undo:
            before, after = after, before
        need = need_named(after[NEED])
        return ChangeDetail(before="", after=need.statement, need=need, feedback=need.feedback_key)


OPERATION = AddNeed()
