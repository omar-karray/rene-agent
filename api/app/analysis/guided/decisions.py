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

Every write is idempotent on a resumed step: a decided card answers as it ended, a need already set aside that
way counts as set aside, a rewording already applied is not applied twice.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import ValidationError

from app.analysis.context import AnalysisContext
from app.analysis.reading.embed import vectors_for
from app.changes.ops.edit_need import EditNeedArgs
from app.changes.service import Changes, Decision, ProposalView
from app.domain.changes import OperationRefused
from app.domain.vocabulary import NeedAside, NeedKind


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
    """Every need or read feedback saved without a vector, embedded now (in process, never a cloud API):
    a reworded need loses its vector (`changes.store`), and the placement only reads needs that have one."""
    texts = await analysis.readings.unembedded()
    if texts.needs or texts.feedback:
        vectors = await vectors_for(texts, analysis.embedder)
        await analysis.readings.save_readings([], vectors, analysis.run_id, analysis.clock())
