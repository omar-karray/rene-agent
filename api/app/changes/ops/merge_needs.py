"""Merge two needs of the same feedback (LN.2, ADR-118): René read one need as two. Pure.

Across feedback, that is what a request is for: two needs of different feedback are refused
(`other_feedback`). `into` keeps its key and place; `absorbed` disappears; their quotes are joined by code
(in order, without repeats) under the PO's one sentence.

- Checks: two different needs (`same_need`) of one feedback; `absorbed` is not the last need of a request
  `into` is not in (`last_need`: that request would be left empty; the PO merges or deletes it first).
- Writes: `into`'s sentence (hers, unless it is René's own) and joined quotes, `absorbed` deleted, the
  feedback's reading frozen. Both requests' evidence follow their needs; the vector at the next pass.
- The log keeps `absorbed` whole, so « Annuler » puts it back with its key, where it was.
- Inverse: while `into` reads as this merge left it, `absorbed` is still gone, and its request still exists.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._bodies import Statement
from app.changes.ops._needs import NEED, kept_need, need_named
from app.changes.ops.base import Defaults, OperationArgs
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    DeleteNeed,
    Expect,
    FreezeReading,
    InsertNeed,
    Inverse,
    OperationRefused,
    SetNeedQuotes,
    SetNeedStatement,
    World,
    Write,
    need_ref,
    request_key,
    shown,
)
from app.domain.vocabulary import ChangeOperation

ABSORBED = "absorbed"  # what an entry keeps of the need that disappears


class MergeNeedsArgs(OperationArgs):
    """Two needs of the same feedback become one (LN.2): `absorbed` disappears, `into` keeps its key, the
    quotes joined by code under one statement."""

    operation: Literal["merge_needs"] = "merge_needs"
    absorbed: int
    into: int
    statement: Statement


class MergeNeeds(Defaults):
    name: ClassVar[ChangeOperation] = "merge_needs"
    Args = MergeNeedsArgs

    def reads(self, args: MergeNeedsArgs) -> list[str]:
        return [need_ref(args.absorbed), need_ref(args.into)]

    def change(self, args: MergeNeedsArgs, world: World) -> ChangeDraft:
        absorbed, into = world.need(args.absorbed), world.need(args.into)
        if absorbed.id == into.id:
            raise OperationRefused("same_need", f"{into.key} cannot be merged into itself")
        if absorbed.feedback_id != into.feedback_id:
            raise OperationRefused("other_feedback", f"{absorbed.key} and {into.key} come from two feedback")
        left = absorbed.request_id
        if left is not None and left != into.request_id and world.request(left).need_ids == (absorbed.id,):
            raise OperationRefused("last_need", f"{absorbed.key} is the last need of {request_key(left)}")
        typed = " ".join(args.statement.split())
        own = None if typed == into.statement else typed
        quotes = tuple(dict.fromkeys([*into.whole().quotes, *absorbed.whole().quotes]))
        writes: list[Write] = [] if own == into.po_statement else [SetNeedStatement(into.id, own)]
        requests = sorted({r for r in (into.request_id, left) if r is not None})
        inverse = Inverse(
            "merge_needs",
            (
                Expect(need_ref(into.id), True, {"own": own, "quotes": list(quotes)}),
                Expect(need_ref(absorbed.id), exists=False),
                *([Expect(request_key(left))] if left is not None else []),
            ),
            (
                InsertNeed(absorbed.whole()),
                SetNeedStatement(into.id, into.po_statement),
                SetNeedQuotes(into.id, into.whole().quotes),
            ),
            tuple(requests),
        )
        return ChangeDraft(
            targets=[into.key, absorbed.key, *(request_key(r) for r in requests)],
            before={NEED: kept_need(into), ABSORBED: kept_need(absorbed)},
            after={NEED: {"statement": shown(own, into.statement)}, ABSORBED: None},
            inverse=inverse.as_json(),
            writes=(
                *writes,
                SetNeedQuotes(into.id, quotes),
                DeleteNeed(absorbed.id),
                FreezeReading(into.feedback_id),
            ),
            refresh=tuple(requests),
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """`need`: the need kept; `other`: the one absorbed; `after`: the sentence they share."""
        if undo:
            before, after = after, before
        need = need_named(before[NEED])
        return ChangeDetail(
            before=need.statement,
            after=str(after[NEED]["statement"]),
            need=need,
            other=need_named(before[ABSORBED]),
            feedback=need.feedback_key,
        )


OPERATION = MergeNeeds()
