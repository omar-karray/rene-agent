"""Tells the model where the thread's proposals stand (ADR-063); applies a typed « oui » / « non » (D2).

Code tells the model where each recent proposal stands, as trusted notes, and makes their targets citable.
When the whole message is a typed decision and exactly one proposal waits, code applies it through the
proposal's own graph, as the card's button does; the model never decides.
"""

import logging
import time
from typing import Any, Literal

from app.assistant.graph.events import code_call_id, tool_chip
from app.assistant.graph.state import AssistantContext
from app.assistant.refs import TYPE_LABEL, Refs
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


def what_it_does(view: ProposalView) -> str:
    """What a proposal does, in a note's words, per operation (René v2.3: merge, move, delete, reprioritize
    beside rename; the guided analysis's place and create, TC.37), from code's diff (`ChangeDetail`): keys and
    capped, defused titles, never René's wording."""
    target, detail = view.target, view.detail
    subject = detail.subject.key if detail.subject is not None else target.key
    if view.operation == "rename":
        return (
            f"renommer {TYPE_LABEL[target.type]} {target.id} ({target.key}) « {_title(view.before)} » en "
            f"« {_title(view.after)} »"
        )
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


def _proposal_note(view: ProposalView) -> str:
    """One proposal's trusted note: what it does and where it stands."""
    note = f"proposition {view.id} : {what_it_does(view)} : {PROPOSAL_STATUS[view.status]}"
    if view.operation == "rename" and view.applied is not None and view.applied != view.after:
        note += f", avec le titre de la PO « {_title(view.applied)} »"
    return note


async def proposals(
    ctx: AssistantContext, question: str, turn: int
) -> tuple[list[str], list[dict[str, Any]], Refs]:
    """Where the thread's proposals stand, as trusted notes (René knows the outcome on the next turn), their
    targets (citable), and a typed « oui » / « non » (D2): code decides the proposal when the whole message is
    one of `domain.changes.typed_decision`'s phrasings and exactly one proposal waits; never the model."""
    port, thread = ctx.tools.changes, ctx.tools.thread_id
    if port is None or thread is None:
        return [], [], {}
    recent = await port.in_thread(thread, MAX_PROPOSAL_NOTES)
    notes: list[str] = []
    chips: list[dict[str, Any]] = []
    waiting = [p for p in recent if p.status == "waiting"]
    if (typed := typed_decision(question)) is not None and waiting:
        if len(waiting) > 1:
            notes.append("plusieurs propositions attendent : la PO décide avec les boutons de chaque carte")
        else:
            decided, chip = await _decide_typed(ctx, waiting[0], typed, turn)
            chips.append(chip)
            recent = [decided if p.id == decided.id else p for p in recent]
            notes.append(f"la PO a répondu « {typed_answer(question)} » à la proposition {decided.id}")
    notes.extend(_proposal_note(p) for p in recent)
    # A need (`BES-n`, rev 2) is not one of René's citable types yet (layer 3): its card names its feedback.
    targets: list[Refs] = [{p.target.type: [p.target.id]} for p in recent if p.target.type != "need"]
    refs = merge_refs(*targets)
    return notes, chips, refs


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
