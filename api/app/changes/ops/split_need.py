"""Split a need in two (LN.2, ADR-118): « il y a deux besoins là-dedans ». Pure.

The first part stays on the need, so on its key (`BES-n`); the second is a new need, at the id reserved before
it exists (`reserves`), of origin `po`. Both keep the need's feedback, kind, module and place: in its request,
open, or set aside as it was. Each part keeps its share of the quotes, and every quote must still copy the
customer's words (`not_verbatim`, the reading's own check).

- Checks: the new id is free; every quote is verbatim in the feedback.
- Writes: the first part's sentence (hers, unless it is René's own) and quotes, the new need, and the
  feedback's reading frozen: the next reading and a reset keep her version. Both vectors follow at the next
  embedding pass; the request's evidence follows its needs.
- Inverse: the need's sentence and quotes as they were and the new need deleted, while both read as this split
  left them.
"""

from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict

from app.changes.ops._bodies import Quotes, Statement
from app.changes.ops._needs import NEED, kept_need, need_named, verbatim
from app.changes.ops.base import Defaults, OperationArgs, reserved
from app.domain.changes import (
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
    SetNeedQuotes,
    SetNeedStatement,
    World,
    Write,
    need_key,
    need_ref,
    request_key,
    shown,
)
from app.domain.vocabulary import ChangeOperation

NEW = "new"  # what an entry keeps of the new need
# What the new need shares with the one it is split from; the store writes them with the row (ADR-065).
TWIN = ("feedback_id", "kind", "module", "read_run_id", "request_id", "excluded_at", "later_at")


class NeedPart(BaseModel):
    """One of the two needs a split leaves: a sentence and its share of the quotes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    statement: Statement
    quotes: Quotes


class SplitNeedArgs(OperationArgs):
    """One need becomes two (LN.2): the first part stays on the need (its key), the second is a new need
    with an id reserved before it exists. Both keep the need's feedback and kind."""

    operation: Literal["split_need"] = "split_need"
    need: int
    new_need: int | None = None  # reserved (when proposed, or by the service on a page)
    parts: tuple[NeedPart, NeedPart]


class SplitNeed(Defaults):
    name: ClassVar[ChangeOperation] = "split_need"
    Args = SplitNeedArgs
    reserves: ClassVar[dict[str, Reserved]] = {"new_need": "need"}

    def reads(self, args: SplitNeedArgs) -> list[str]:
        return [need_ref(args.need), need_ref(reserved(args.new_need, "split_need"))]

    def change(self, args: SplitNeedArgs, world: World) -> ChangeDraft:
        need, new_id = world.need(args.need), reserved(args.new_need, "split_need")
        if world.needs.get(new_id) is not None:  # applied already: `decide` answers before this
            raise OperationRefused("not_open", f"{need_key(new_id)} exists already")
        feedback, row = world.feedback_item(need.feedback_id), need.whole()
        first, second = args.parts
        quotes = verbatim(first.quotes, feedback), verbatim(second.quotes, feedback)
        typed = " ".join(first.statement.split()), " ".join(second.statement.split())
        own = None if typed[0] == need.statement else typed[0]
        # The new need is the first one's twin (its request, module, run, kind and where it waits) in its own
        # words: the PO typed them, so they are its statement, with no sentence of the PO's over them.
        new = NeedRow(
            **row.model_dump(include=set(TWIN)),
            id=new_id,
            position=feedback.last_position + 1,
            statement=typed[1],
            quotes=quotes[1],
            origin="po",
        )
        writes: list[Write] = [] if own == need.po_statement else [SetNeedStatement(need.id, own)]
        refresh = () if need.request_id is None else (need.request_id,)
        inverse = Inverse(
            "split_need",
            (
                Expect(need_ref(need.id), True, {"own": own, "quotes": list(quotes[0])}),
                Expect(need_ref(new_id), True, {"request": need.request_id, "quotes": list(quotes[1])}),
            ),
            (
                SetNeedStatement(need.id, need.po_statement),
                SetNeedQuotes(need.id, row.quotes),
                DeleteNeed(new_id),
            ),
            refresh,
        )
        return ChangeDraft(
            targets=[need.key, need_key(new_id), *(request_key(r) for r in refresh)],
            before={NEED: kept_need(need)},
            after={
                NEED: {"statement": shown(own, need.statement)},
                NEW: {"id": new_id, "feedback_id": need.feedback_id, "statement": typed[1]},
            },
            inverse=inverse.as_json(),
            writes=(
                *writes,
                SetNeedQuotes(need.id, quotes[0]),
                InsertNeed(new),
                FreezeReading(need.feedback_id),
            ),
            refresh=refresh,
        )

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """`before`: the need's sentence; `after`: its first part's; `other`: the new need."""
        if undo:
            before, after = after, before
        need = need_named(before[NEED])
        return ChangeDetail(
            before=need.statement,
            after=str(after[NEED]["statement"]),
            need=need,
            other=need_named(after[NEW]),
            feedback=need.feedback_key,
        )


OPERATION = SplitNeed()
