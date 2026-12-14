"""Set a need aside (L4.6, ADR-113; rev 2 layer 4a, the owner's decisions 1, 3 and 4). Pure.

The PO chooses, never the model: « Plus tard » (`later`: open, it comes back with the waiting needs in the
next « analyse ») or « Sans suite » (`excluded`: out for good, unless the PO brings it back). Two cases, one
operation:

- **a need in a request** (it landed there by the analysis' mistake, and it has no new home): René proposes
  « out of REQ-m » with no choice; the PO picks one of the card's two buttons (`chosen`, `Decision.choice`);
- **an open need** (the guided analysis's card: « Plus tard », « Sans suite », « Passer »): the PO's click is
  the choice.

- Checks: a choice is made (`ChoiceRefused` otherwise: never a default); a need in a request is not that
  request's last (`last_need`: René proposes the merge or « Pas une demande » instead); an open need is not
  already set aside that way (`unchanged`).
- Writes: the need open, set aside as they chose (`request_id` cleared in the same write that sets the fact:
  the database refuses an aside need in a request); for a need that left a request, the keep mark on that
  request: a reset keeps it without the need. Its centroid and evidence follow its needs.
- Inverse: the need back where it was (that request, while it still exists; or open, set aside as it was),
  while it is still set aside as this release left it.
"""

from typing import Any, ClassVar, Literal

from app.changes.ops._needs import NEED, aside, kept_need, need_named
from app.changes.ops.base import ChoiceRefused, Defaults, OperationArgs, facts_of
from app.domain.changes import (
    ChangeDetail,
    ChangeDraft,
    Expect,
    Inverse,
    Keep,
    NeedState,
    OperationRefused,
    ProposalDraft,
    SetNeeds,
    Target,
    World,
    Write,
    named,
    need_ref,
    request_key,
)
from app.domain.vocabulary import AsideWhy, ChangeOperation, NeedAside


class ReleaseArgs(OperationArgs):
    """A need set aside: « Plus tard » (`later`) or « Sans suite » (`excluded`). `choice` is None only in
    René's proposal to take a need out of its request: the PO makes it at the click (`Release.chosen`).
    `why`: René's reason when the route was his (the two-step analysis, ADR-127), kept in the log's entry
    for the panel's « Gardé pour plus tard par René le 13 déc. : aucune demande proche. »."""

    operation: Literal["release"] = "release"
    need: int
    choice: NeedAside | None = None
    why: AsideWhy | None = None


def _choice(args: ReleaseArgs) -> NeedAside:
    if args.choice is None:
        raise ChoiceRefused("release: « Plus tard » or « Sans suite », the PO's choice at the click")
    return args.choice


class Release(Defaults):
    name: ClassVar[ChangeOperation] = "release"
    Args = ReleaseArgs

    def reads(self, args: ReleaseArgs) -> list[str]:
        return [need_ref(args.need)]

    def chosen(self, args: ReleaseArgs, choice: NeedAside | None) -> ReleaseArgs:
        """The PO's choice at the click wins over none proposed; one is needed either way."""
        picked = args if choice is None else args.model_copy(update={"choice": choice})
        _choice(picked)
        return picked

    def change(self, args: ReleaseArgs, world: World) -> ChangeDraft:
        choice = _choice(args)
        need = world.need(args.need)
        targets, before = self._seen(need, world)
        facts = aside(choice)
        if need.request_id is None:
            if (need.later, need.excluded) == (facts["later"], facts["excluded"]):
                raise OperationRefused("unchanged", f"{need.key} is already set aside that way")
            back: tuple[Write, ...] = (SetNeeds((need.id,), None, need.excluded, need.later),)
            inverse = Inverse("release", (Expect(need_ref(need.id), True, {"request": None, **facts}),), back)
            writes: tuple[Write, ...] = (SetNeeds((need.id,), None, **facts),)
            refresh: tuple[int, ...] = ()
        else:
            left = world.request(need.request_id)
            inverse = Inverse(
                "release",
                (Expect(need_ref(need.id), True, {"request": None, **facts}), Expect(left.key)),
                (SetNeeds((need.id,), left.row.id),),
                refresh=(left.row.id,),
            )
            writes = (SetNeeds((need.id,), None, **facts), Keep(Target("request", left.row.id)))
            refresh = (left.row.id,)
        why = (
            {} if args.why is None else {"why": args.why}
        )  # named only when set: older entries read as before
        return ChangeDraft(
            targets=targets,
            before=before,
            after={NEED: {"request": None, "choice": choice, **why}},
            inverse=inverse.as_json(),
            writes=writes,
            refresh=refresh,
        )

    def proposal(self, args: ReleaseArgs, world: World) -> ProposalDraft:
        """René's card: the need out of its request, the choice left to the PO's two buttons (or the one
        given); refused as the change would be, but for the choice."""
        need = world.need(args.need)
        if need.request_id is None and args.choice is None:
            raise OperationRefused("not_placed", f"{need.key} is in no request")
        if args.choice is not None:
            self.change(args, world)
        targets, before = self._seen(need, world)
        after = {NEED: {"request": None, "choice": args.choice}}
        return ProposalDraft(
            targets=targets,
            payload=args.model_dump(mode="json"),
            expected=facts_of(world),
            diff={"detail": self.detail(before, after, undo=False).model_dump(mode="json")},
        )

    @staticmethod
    def _seen(need: NeedState, world: World) -> tuple[list[str], dict[str, Any]]:
        """The keys it names and what the log keeps: the need, and the request it leaves when it is in one
        (refused when it is that request's last need)."""
        before: dict[str, Any] = {NEED: kept_need(need)}
        if need.request_id is None:
            return [need.key], before
        left = world.request(need.request_id)
        if left.need_ids == (need.id,):
            raise OperationRefused("last_need", f"{need.key} is the last need of {left.key}")
        return [need.key, left.key], before | {left.key: {"title": left.naming.shown}}

    def detail(self, before: dict[str, Any], after: dict[str, Any], *, undo: bool) -> ChangeDetail:
        """The need, the request it left (none for an open need), the PO's choice; an undo reads the other way
        (back into it, or open again)."""
        if undo:  # the undo's entry logged them the other way (`undo_log`)
            before, after = after, before
        need = need_named(before[NEED])
        left = "" if before[NEED]["request"] is None else request_key(before[NEED]["request"])
        source = named(left, before.get(left)) if left else None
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
