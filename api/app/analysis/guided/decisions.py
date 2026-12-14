"""What the PO's answer to the card on screen does (rev 2 layer 4a, the owner's decisions 1 to 4,
ADR-113): the writes behind `graph.apply_decision`, through the change service only.

- **Valider, Modifier** (and « Ignorer » from a card parked before rev 2): the card decided as it is
  (`decide`).
- **Plus tard, Sans suite:** the card's needs set aside as the PO chose, the card closed unapplied
  (`Changes.set_aside`, one transaction): the need comes back with the waiting needs, or never.
- **Passer:** the card's needs and the rest of the feedback's undecided ones kept « plus tard »; the feedback
  is « partiel » and comes back (decision 3).
- **René's card in its place** (decision 2): when the PO disagreed and René proposed his own card for the
  need, the change service closed the session's card « remplacée » (`replaced`); the PO's answer then goes to
  his card (a typed « oui » in the chat), or his card was decided on its own (`POST
  /proposals/{id}/decision`) and the session only counts how it ended (`session.go_on`).
- **Modifier le besoin** (LN.4): the need reworded (`edit_need`, the PO's), the card set aside and not
  counted, the need's vector computed again in process (rule 12), so the placement proposed next reads the
  PO's words and the need never drops out of the loop for want of a vector.

The two-step analysis (ADR-127) adds two writes:

- **« Valider » on the routes card** (`apply_routes`): each need's final route applied through the change
  service, René's as a proposal of his the PO accepted (proposed, then decided: actor `rene`, the log and the
  marks say his), the PO's own at once (actor `po`); new requests first (`routing.new_requests`), then each
  need in reading order. A route whose need moved since the card (placed, « sans suite » or deleted on a page:
  no longer `in_play`) is not applied and counted `stale`, never forced, whatever its operation would allow (a
  `place` would move it out of the request the PO chose); one an operation refuses is too; a need already set
  aside the way it is routed counts as done. A need left as the documentation answers it (`answered`) writes
  nothing.
- **« Sortir le retour de l'analyse »** (`exclude_feedback`): the feedback out (`exclude`), the PO's.

Every write is idempotent on a resumed step: a decided card answers as it ended, a need already set aside that
way counts as set aside, a rewording already applied is not applied twice.
"""

from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from app.analysis.context import AnalysisContext
from app.analysis.guided.routing import Drafted, NeedRoute, NewOne, RouteTo, new_requests
from app.analysis.reading.embed import vectors_for
from app.changes.ops.base import OperationArgs
from app.changes.ops.create import CreateArgs
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.ops.exclude import ExcludeArgs
from app.changes.ops.place import PlaceArgs
from app.changes.ops.release import ReleaseArgs
from app.changes.service import Changes, Decision, ProposalView
from app.domain.changes import OperationRefused, TargetNotFound, TitleRefused
from app.domain.vocabulary import ChangeVia, Documented, NeedAside, NeedKind


class NeedEditRefused(ValueError):
    """« Modifier le besoin » refused before anything runs: which need, or its new words, are not right."""


@dataclass(frozen=True)
class Answered:
    """The card the answer closed (René's, when his replaced the session's), whether his did, and how many
    needs the answer set aside."""

    view: ProposalView
    replaced: bool = False
    aside: int = 0


async def card_answered(changes: Changes, proposal_id: int) -> tuple[int, bool]:
    """The card the PO's answer goes to: the session's own, or René's that replaced it; and whether it was
    replaced."""
    found = await changes.proposal(proposal_id)
    if found is None or found.status != "replaced":
        return proposal_id, False
    by = await changes.replacement(proposal_id)
    return (proposal_id if by is None else by.id), True


async def answer_card(
    changes: Changes,
    proposal_id: int,
    decision: Decision,
    *,
    aside: NeedAside | None = None,
    thread_id: str | None = None,
) -> Answered:
    """Valider, Modifier, Plus tard, Sans suite or Passer on the card (see the module's note): `aside`, the
    card's needs set aside so (« Plus tard », « Sans suite », and « Passer »'s `later`); else `decision`, the
    change service's."""
    card, replaced = await card_answered(changes, proposal_id)
    if aside is not None:
        found = await changes.proposal(card)
        if (
            found is not None and found.operation == "release"
        ):  # René's « sortir » card: their choice applies it
            chosen = Decision(action="apply", choice=aside)
            view = await changes.decide(card, chosen, actor="rene", via="screen", thread_id=thread_id)
            return Answered(view, replaced, int(view.status == "applied"))
        view, count = await changes.set_aside(card, aside, thread_id=thread_id)
        return Answered(view, replaced, count)
    return Answered(await changes.decide(card, decision, actor="rene", via="screen"), replaced)


async def keep_for_later(changes: Changes, need_ids: Iterable[int], thread_id: str | None) -> int:
    """« Passer »: the feedback's needs still waiting in its drafts kept « plus tard »; how many."""
    return await changes.set_needs_aside(need_ids, "later", thread_id=thread_id)


async def need_edited(changes: Changes, proposal_id: int, need: int | None) -> int:
    """The need « Modifier le besoin » rewords: the one named, which must be one of the card's, or the card's
    only need. `NeedEditRefused` otherwise."""
    needs = await changes.needs_of(proposal_id)
    if need is None:
        if len(needs) != 1:
            raise NeedEditRefused(f"the card holds {len(needs)} needs: name the one to edit")
        return needs[0]
    if need not in needs:
        raise NeedEditRefused(f"need {need} is not on this card")
    return need


def edit_args(need: int, statement: str | None, kind: NeedKind | None) -> EditNeedArgs:
    """The rewording as the operation checks it; `NeedEditRefused` with the problem otherwise."""
    try:
        return EditNeedArgs.model_validate({"need": need, "statement": statement, "kind": kind})
    except ValidationError as e:
        raise NeedEditRefused(e.errors()[0]["msg"]) from e


async def edit_need(
    changes: Changes, analysis: AnalysisContext, proposal_id: int, args: EditNeedArgs
) -> None:
    """« Modifier le besoin »: the PO's words applied (theirs: actor `po`), the card set aside (René proposes
    again from them), the need's vector made again in process from them. A step resumed after its write
    finds it applied (`unchanged`) and goes on."""
    try:
        await changes.apply_now(args)
    except OperationRefused as e:
        if e.reason != "unchanged":
            raise
    await changes.decide(proposal_id, Decision(action="reject"), actor="rene", via="screen")
    await embed_again(analysis)


async def embed_again(analysis: AnalysisContext) -> None:
    """Every need or read feedback saved without a vector, embedded now by the configured embedder (the
    self-hosted model server by default, in process with `local`; never a cloud API, rule 12):
    a reworded need loses its vector (`changes.store`), and the placement only reads needs that have one."""
    texts = await analysis.readings.unembedded()
    if texts.needs or texts.feedback:
        vectors = await vectors_for(texts, analysis.embedder)
        await analysis.readings.save_readings([], vectors, analysis.run_id, analysis.clock())


# ── The two-step analysis (ADR-127) ─────────────────────────────────────────────────────────────────


class Routed(BaseModel):
    """One need's route as « Valider » left it: where it went (`request`: the request it joined or opened;
    None for « plus tard », « sans suite » or a need the documentation answers, `resolution` then), whether it
    opened that request (`opened`), whose route it was, and whether it went through (`done`: False when the
    need had moved meanwhile, nothing applied)."""

    model_config = ConfigDict(frozen=True)

    need: int
    n: int
    to: RouteTo
    request: int | None = None
    opened: bool = False
    by: Literal["rene", "po"] = "rene"
    done: bool = True
    resolution: Documented | None = None  # `answered` only


REFUSED = (OperationRefused, TargetNotFound, TitleRefused)


async def apply_routes(
    changes: Changes,
    routes: Sequence[NeedRoute],
    drafted: Sequence[Drafted],
    *,
    in_play: Collection[int],
    run_id: int | None,
    via: ChangeVia,
    thread_id: str | None,
) -> list[Routed]:
    """« Valider » on the routes card (see the module's note): every need's final route, in reading order;
    `in_play`: the needs still free to route now (the others moved since the card)."""
    live = [r for r in routes if r.need in in_play]
    opened: dict[int, int | None] = {}  # need id → the request « Valider » created for it (None: refused)
    for new in new_requests(live, drafted):
        request = await _create(changes, new, run_id=run_id, via=via, thread_id=thread_id)
        opened |= dict.fromkeys(new.needs, request)
    routed = []
    for route in routes:
        final = route.final
        by: Literal["rene", "po"] = "rene" if route.by_rene else "po"
        if route.need not in in_play:
            routed.append(Routed(need=route.need, n=route.n, to=final.to, by=by, done=False))
            continue
        if final.to == "answered":
            routed.append(
                Routed(need=route.need, n=route.n, to="answered", by=by, resolution=final.resolution)
            )
            continue
        if final.to == "new":
            request = opened.get(route.need)
            routed.append(
                Routed(
                    need=route.need,
                    n=route.n,
                    to="new",
                    request=request,
                    opened=True,
                    by=by,
                    done=request is not None,
                )
            )
            continue
        args: OperationArgs
        if final.to == "request":
            assert final.request is not None  # a `request` route names it
            args = PlaceArgs(need=route.need, request=final.request)
        else:
            why = final.why if route.by_rene else None
            args = ReleaseArgs(need=route.need, choice=final.to, why=why)
        done = await _apply(changes, args, by_rene=route.by_rene, via=via, thread_id=thread_id)
        request = final.request if final.to == "request" else None
        routed.append(Routed(need=route.need, n=route.n, to=final.to, request=request, by=by, done=done))
    return routed


async def _create(
    changes: Changes, new: NewOne, *, run_id: int | None, via: ChangeVia, thread_id: str | None
) -> int | None:
    """A request « Valider » creates: René's draft as his card, decided at once (the PO's title over his
    when they typed one: « Modifier »); the PO's own, applied as theirs. The request's id, or None when its
    needs had moved meanwhile."""
    args = CreateArgs(
        kind=new.kind,
        title=new.title,
        description=new.description,
        needs=new.needs,
        run=run_id if new.draft is not None else None,
        theme=new.theme,
    )
    try:
        if new.draft is None:
            return (await changes.apply_now(args, actor="po", via=via, thread_id=thread_id)).target.id
        card = await changes.propose(args, thread_id=thread_id)
        decision = Decision(action="apply") if new.own is None else Decision(action="edit", title=new.own)
        decided = await changes.decide(card.id, decision, actor="rene", via=via, thread_id=thread_id)
    except REFUSED:
        return None
    return decided.target.id if decided.status == "applied" else None


async def _apply(
    changes: Changes, args: OperationArgs, *, by_rene: bool, via: ChangeVia, thread_id: str | None
) -> bool:
    """One route: René's as his card, decided at once; the PO's at once. A need already set aside so counts
    as done (`unchanged`); a need that moved meanwhile is refused: not done."""
    try:
        if not by_rene:
            await changes.apply_now(args, actor="po", via=via, thread_id=thread_id)
            return True
        card = await changes.propose(args, thread_id=thread_id)
        decided = await changes.decide(
            card.id, Decision(action="apply"), actor="rene", via=via, thread_id=thread_id
        )
    except OperationRefused as e:
        return e.reason == "unchanged"
    except REFUSED:
        return False
    return decided.status == "applied"


async def exclude_feedback(
    changes: Changes, feedback_id: int, *, via: ChangeVia, thread_id: str | None
) -> bool:
    """« Sortir le retour de l'analyse »: the feedback out, the PO's (`exclude`); False if it was already."""
    try:
        await changes.apply_now(ExcludeArgs(feedback=feedback_id), actor="po", via=via, thread_id=thread_id)
    except OperationRefused as e:
        if e.reason != "unchanged":
            raise
        return False
    return True
