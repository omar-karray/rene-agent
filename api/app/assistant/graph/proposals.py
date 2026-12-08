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
}


def _title(text: str) -> str:
    """A proposal's title for a note, capped and defused: a generated title comes from customer words."""
    return defuse(capped(text, 120))


def _proposal_note(view: ProposalView) -> str:
    """One proposal's trusted note: what it renames, from what to what, and where it stands."""
    target = view.target
    note = (
        f"proposition {view.id} : renommer {TYPE_LABEL[target.type]} {target.id} ({target.key}) "
        f"« {_title(view.before)} » en « {_title(view.after)} » : {PROPOSAL_STATUS[view.status]}"
    )
    if view.applied is not None and view.applied != view.after:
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
    targets: list[Refs] = [{p.target.type: [p.target.id]} for p in recent]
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
    refs: Refs = {decided.target.type: [decided.target.id]}
    result = ToolResult(data={}, refs=refs, count=1, proposal_id=decided.id)
    ms = round((time.perf_counter() - started) * 1000)
    chip = {**tool_chip(call_id, DECIDE_TOOL, result, ms, error), "auto": True}
    await ctx.emit({"type": "tool_result", **chip})
    return decided, {"kind": "tool", "turn": turn, "args": args, **chip}
