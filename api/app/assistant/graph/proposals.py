"""Tells the model where the thread's proposals stand (ADR-063); applies a typed « oui » / « non » (D2); says
what a proposal does, in the one set of French words code has for it (René logic 1, the owner's picks of
2026-12-12).

Code tells the model where each recent proposal stands, as trusted notes, and makes their targets citable.
When the whole message is a typed decision and exactly one proposal waits, code applies it through the
proposal's own graph, as the card's button does; the model never decides.

The same words (`what_it_does`, per operation, from code's diff) make three of René's lines, so none can say
something else than the card:

- the note the model reads (« proposition 123 : renommer le thème TH-124 « … » en « … » : appliquée »);
- the sentence code writes first in the answer of a turn whose tools made proposals (`proposed_line`: « Je
  vous propose de renommer le thème TH-124 « … » en « … ». »);
- the confirmation code writes when the PO only acknowledges a card decided since their last message
  (`noted_line`: « C'est noté : le thème TH-124 s'appelle bien « … ». »).

Which cards were decided since the PO's last message is code's own record (`Standing.decided`): the thread's
recent proposals, against the ids the conversation already knew decided (`proposals_decided` in the state),
and the card her typed « oui » / « non » just decided (René logic 2): code confirms it as it confirms a click,
so no model answers over the card.
"""

import logging
import time
from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.assistant.graph.events import code_call_id, tool_chip
from app.assistant.graph.state import AssistantContext
from app.assistant.refs import ARTICLE, TYPE_LABEL, Refs
from app.assistant.tools.result import ToolResult, merge_refs
from app.assistant.tools.text import capped, defuse
from app.changes.service import Decision, ProposalView
from app.domain.changes import typed_decision

log = logging.getLogger(__name__)


MAX_PROPOSAL_NOTES = 5  # the thread's latest proposals, told to the model each turn
DECIDE_TOOL = "decide_proposal"  # the chip of a typed « oui » / « non » code applied (no model tool)
PROPOSAL_STATUS: dict[str, str] = {
    "waiting": "en attente de la décision de la PO",
    "applied": "appliquée",
    "rejected": "ignorée par la PO",
    "stale": "périmée (l'objet a changé depuis) : rien n'a été appliqué",
    "done": "déjà faite par la PO sur une page : la carte est close, rien à appliquer",
    "replaced": "remplacée par la proposition de René pour ce besoin : rien n'a été appliqué",
}


def _title(text: str) -> str:
    """A proposal's title for a note, capped and defused: a generated title comes from customer words."""
    return defuse(capped(text, 120))


def _named(view: ProposalView) -> str:
    """A rename's target with its article and key: « le thème TH-124 », « la demande REQ-34 »."""
    target = view.target
    article = "le" if ARTICLE.get(target.type) == "un" else "la"
    return f"{article} {TYPE_LABEL[target.type]} {target.key}"


def what_it_does(view: ProposalView) -> str:
    """What a proposal does, in a note's words, per operation (René v2.3: merge, move, delete, reprioritize
    beside rename; the guided analysis's place and create, TC.37), from code's diff (`ChangeDetail`): keys and
    capped, defused titles, never René's wording."""
    target, detail = view.target, view.detail
    subject = detail.subject.key if detail.subject is not None else target.key
    if view.operation == "rename":
        return f"renommer {_named(view)} « {_title(view.before)} » en « {_title(view.after)} »"
    if view.operation == "merge" and detail.destination is not None:
        return f"fusionner la demande {subject} dans {detail.destination.key}"
    if view.operation == "move" and detail.destination is not None:
        return f"déplacer la demande {subject} vers le thème {detail.destination.key}"
    if view.operation == "delete":
        return f"marquer la demande {subject} « Pas une demande »"
    if view.operation == "reprioritize":
        return f"changer la priorité de {target.key} : {_title(detail.before)} → {_title(detail.after)}"
    if view.operation == "place" and detail.need is not None and detail.destination is not None:
        return (
            f"ranger le besoin « {_title(detail.need.statement)} » ({detail.need.feedback_key}) dans la "
            f"demande {detail.destination.key} « {_title(detail.destination.title)} »"
        )
    if view.operation == "create" and detail.subject is not None:
        needs = detail.needs or 0
        return (
            f"créer la demande « {_title(detail.subject.title)} » avec {needs} "
            f"{'besoin' if needs == 1 else 'besoins'}"
        )
    return rev2_does(view) or f"{view.operation} sur {target.key}"


ASIDE = {"later": "plus tard", "excluded": "sans suite"}
BUG_STATUS = {"to_triage": "à trier", "to_fix": "à corriger", "wont_fix": "ne sera pas corrigé"}


def rev2_does(view: ProposalView) -> str | None:
    """What one of rev 2's proposals does (ADR-117: a need set aside, a feedback out or back, a theme, a
    need corrected, a bug's decision), by key; None for another operation."""
    detail = view.detail
    need = f"le besoin de {detail.need.feedback_key}" if detail.need is not None else "le besoin"
    subject = detail.subject.key if detail.subject is not None else view.target.key
    feedback = detail.feedback or view.target.key
    match view.operation:
        case "release":
            return f"sortir {need} de sa demande ({ASIDE.get(detail.choice or '', 'mis de côté')})"
        case "exclude":
            return f"sortir {feedback} de l'analyse (hors analyse)"
        case "include":
            return f"remettre {feedback} dans l'analyse"
        case "create_theme":
            return f"créer le thème {subject} avec {detail.requests or 0} demande(s)"
        case "merge_theme":
            into = detail.destination.key if detail.destination is not None else "un autre thème"
            return f"fusionner le thème {subject} dans {into}"
        case "delete_theme":
            return f"supprimer le thème vide {subject}"
        case "edit_need":
            return f"corriger {need}"
        case "split_need":
            return f"scinder {need} en deux"
        case "merge_needs":
            return f"fusionner deux besoins de {feedback}"
        case "add_need":
            return f"ajouter un besoin à {feedback}"
        case "delete_need":
            return f"supprimer {need} (il n'existe pas)"
        case "bug_status":
            return f"passer le bug {subject} en « {BUG_STATUS.get(detail.after, detail.after)} »"
        case "bug_severity":
            return f"fixer la sévérité du bug {subject} : {detail.before} → {detail.after}"
        case "reclassify":
            return f"changer le type de {subject} : {detail.before} → {detail.after}"
    return None


def _proposal_note(view: ProposalView, *, fresh: bool = False) -> str:
    """One proposal's trusted note: what it does and where it stands; `fresh`: the PO decided it since their
    last message (on its card, or on another screen)."""
    note = f"proposition {view.id} : {what_it_does(view)} : {PROPOSAL_STATUS[view.status]}"
    if view.operation == "rename" and view.applied is not None and view.applied != view.after:
        note += f", avec le titre de la PO « {_title(view.applied)} »"
    if fresh:
        note += ", décidée par la PO depuis son dernier message"
    return note


@dataclass(frozen=True)
class Standing:
    """Where the thread's proposals stand at the start of a turn (`proposals`)."""

    notes: list[str]  # the trusted notes the model reads
    chips: list[dict[str, Any]]  # the typed « oui » / « non » code applied, as the turn's chip
    refs: Refs  # their targets: citable
    # The cards the PO decided since their last message (on a card, on another screen), then the one this
    # message's typed « oui » / « non » decided: what an acknowledgment confirms and the focus reads again.
    decided: tuple[ProposalView, ...] = ()
    # Every decided proposal the thread holds now: the state's `proposals_decided`, read at the next turn.
    known: tuple[int, ...] = ()


async def proposals(
    ctx: AssistantContext, question: str, turn: int, known: Collection[int] | None = None
) -> Standing:
    """Where the thread's proposals stand, as trusted notes (René knows the outcome on the next turn), their
    targets (citable), and a typed « oui » / « non » (D2): code decides the proposal when the whole message is
    one of `domain.changes.typed_decision`'s phrasings and exactly one proposal waits; never the model.
    `known`: the decided ids the conversation held at the PO's last message (None: a thread from before this
    record, whose decided cards all count as known: none is new)."""
    port, thread = ctx.tools.changes, ctx.tools.thread_id
    if port is None or thread is None:
        return Standing([], [], {})
    recent = await port.in_thread(thread, MAX_PROPOSAL_NOTES)
    before = frozenset(p.id for p in recent if p.status != "waiting") if known is None else frozenset(known)
    fresh = [p for p in reversed(recent) if p.status != "waiting" and p.id not in before]
    notes: list[str] = []
    chips: list[dict[str, Any]] = []
    waiting = [p for p in recent if p.status == "waiting"]
    fresh_ids = {p.id for p in fresh}
    if (typed := typed_decision(question)) is not None and waiting:
        if len(waiting) > 1:
            notes.append("plusieurs propositions attendent : la PO décide avec les boutons de chaque carte")
        else:
            decided, chip = await _decide_typed(ctx, waiting[0], typed, turn)
            chips.append(chip)
            recent = [decided if p.id == decided.id else p for p in recent]
            notes.append(f"la PO a répondu « {typed_answer(question)} » à la proposition {decided.id}")
            if decided.status != "waiting":  # decided (a failed decision leaves it waiting: no line)
                fresh.append(decided)
    notes.extend(_proposal_note(p, fresh=p.id in fresh_ids) for p in recent)
    # A need (`BES-n`, rev 2) is not one of René's citable types yet (layer 3): its card names its feedback.
    targets: list[Refs] = [{p.target.type: [p.target.id]} for p in recent if p.target.type != "need"]
    known_now = tuple(sorted({*before, *(p.id for p in recent if p.status != "waiting")}))
    return Standing(notes, chips, merge_refs(*targets), tuple(fresh), known_now)


# ── René's lines from the proposals: the card's words, never the model's ─────────────────────────────


def proposed_line(views: Sequence[ProposalView]) -> str:
    """What code writes first in the answer of a turn whose tools made these proposals, in French, one
    sentence each: « Je vous propose de renommer le thème TH-124 « … » en « … ». » The card is right under
    it: the line cannot say anything else than the card."""
    return " ".join(f"Je vous propose de {what_it_does(view)}." for view in views)


def noted_line(views: Sequence[ProposalView], undone: Collection[int] = ()) -> str:
    """Code's confirmation when the PO only acknowledges cards decided since their last message, from the
    change log (the title applied, the outcome): « C'est noté : le thème TH-124 s'appelle bien « … ». ».
    `undone`: the change-log entries undone since (an applied card whose change is back says so)."""
    return " ".join(_noted(view, undone) for view in views)


def _noted(view: ProposalView, undone: Collection[int]) -> str:
    if view.status == "applied" and view.entry_id is not None and view.entry_id in undone:
        what = what_it_does(view)
        return f"C'est noté : la proposition de {what} a été appliquée puis annulée : rien n'a changé."
    if view.status == "applied" and view.operation == "rename" and view.applied is not None:
        return f"C'est noté : {_named(view)} s'appelle bien « {_title(view.applied)} »."
    if view.status == "applied":
        return f"C'est noté : la proposition de {what_it_does(view)} est appliquée."
    if view.status == "rejected":
        return "C'est noté : je laisse tout en l'état, rien n'a changé."
    return f"C'est noté : la proposition de {what_it_does(view)} est {PROPOSAL_STATUS[view.status]}."


def decided_cards(views: Sequence[ProposalView]) -> list[str]:
    """The cards decided since the PO's last message as the intent reader reads them: keys and outcomes,
    never a title (rule 11: the router reads only what the PO typed or code wrote)."""
    return [f"proposition {v.id} sur {v.target.key} : {PROPOSAL_STATUS[v.status]}" for v in views]


def typed_answer(question: str) -> str:
    """The PO's typed decision as a note quotes it: capped and defused."""
    return defuse(capped(question, 20))


async def _decide_typed(
    ctx: AssistantContext, waiting: ProposalView, typed: Literal["apply", "reject"], turn: int
) -> tuple[ProposalView, dict[str, Any]]:
    """The PO's typed decision, applied through the proposal's graph as her button is; its chip shows the
    card."""
    assert ctx.tools.changes is not None
    call_id = code_call_id()
    args = {"proposal_id": waiting.id, "decision": typed}
    await ctx.emit({"type": "tool_call", "id": call_id, "name": DECIDE_TOOL, "args": args, "auto": True})
    started = time.perf_counter()
    error: str | None = None
    decided = waiting
    try:
        decided = await ctx.tools.changes.decide(waiting.id, Decision(action=typed))
    except Exception:  # the card's buttons still work: a note, never a failed turn
        log.exception("typed decision on proposal %s failed", waiting.id)
        error = f"proposition {waiting.id} : décision impossible pour le moment, utiliser les boutons"
    refs: Refs = {} if decided.target.type == "need" else {decided.target.type: [decided.target.id]}
    result = ToolResult(data={}, refs=refs, count=1, proposal_id=decided.id)
    ms = round((time.perf_counter() - started) * 1000)
    chip = {**tool_chip(call_id, DECIDE_TOOL, result, ms, error), "auto": True}
    await ctx.emit({"type": "tool_result", **chip})
    return decided, {"kind": "tool", "turn": turn, "args": args, **chip}
