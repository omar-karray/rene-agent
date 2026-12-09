"""The `guide` node: « Analyser les retours » driven by code, with no model call (TC.37).

`prepare` routes here when the PO's message is a step of the guided analysis (`guided.moves.step_of`: the
command `/analyser`, a button of a guided entry, or, inside the skill, a typed « oui » / « non », « Passer »,
« Arrêter », « Reprendre »). This node runs the step on the session the Flux panel shows
(`guided.drive`), then answers as `clarify` does, by code: the step's text (what the decision did, « Retour 2
sur 5 · FB-412 », the notes, the card's operation, a pause or the end) and, for the chat to draw, its data
(`guided`: the move, a refusal, the session's view). The card is the proposal's own, decided through the
session again, never applied by the chat.

The feedback being analysed becomes the focus's subject (the PO moved the session to it): « ce retour » in her
next question points at it, and it is citable, with the request a need would join. The proposal the thread
shows is kept (`guided_shown`): a typed « oui » answers that card, and only while it is the session's.
"""

from collections.abc import Mapping, Sequence
from typing import Any, cast

from app.assistant.answers.answer import wire
from app.assistant.graph.binding import SKILL_SETS, active_skill
from app.assistant.graph.events import say, status
from app.assistant.graph.state import AssistantState, Context
from app.assistant.guided.drive import drive
from app.assistant.guided.lines import payload, refs_of, session_note, step_text
from app.assistant.guided.moves import SKILL, GuidedButton, Step, step_of
from app.assistant.guided.port import GuidedSession
from app.assistant.memory.focus import focus_of, start_turn
from app.assistant.refs import ObjectRef, Refs, RefType
from app.assistant.skills.commands import command_in
from app.assistant.tools.result import merge_refs
from app.assistant.tools.sets.toolset import ToolSet

GUIDED_TOOL = "guided_analysis"  # the status the chat shows while a step runs (`status{phase: tool}`)


def guided_step(state: Mapping[str, Any], toolset: ToolSet) -> Step | None:
    """The step of the guided analysis this turn's message asks, or None (a question for René). The command
    counts on the sets the skills are written in only, as every skill command (`SKILL_SETS`)."""
    raw = state.get("guided_button")
    button = None if raw is None else GuidedButton.model_validate(raw)
    started = command_in(state["question"]) if toolset.name in SKILL_SETS else None
    skill = active_skill(state, toolset)
    return step_of(
        state["question"],
        button,
        command=started is not None and started.name == SKILL,
        in_skill=skill is not None and skill.name == SKILL,
    )


async def guide(state: AssistantState, runtime: Context) -> AssistantState:
    """Runs the step `prepare` read, and answers with what code says of it."""
    ctx = runtime.context
    raw = state.get("guided")
    assert raw is not None  # `prepare` routes here only with a step
    step = Step.model_validate(raw)
    await status(ctx, "tool", tool=GUIDED_TOOL)
    driven = await drive(ctx.guided, step, state.get("guided_shown"))
    view = driven.view
    on_screen = None if view is None else view.proposal_id
    card = None if on_screen is None or ctx.guided is None else await ctx.guided.proposal(on_screen)
    refs = refs_of(view, card)
    shown = {
        "text": step_text(driven, card),
        "refs": [wire(r).model_dump() for r in refs],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        "guided": payload(driven),  # written by code: the chat draws it, no violet, no model chip
    }
    said = await say(ctx, state["turn"], shown, None)
    focus = focus_of(state)
    feedback = [r for r in refs if r.type == "feedback"]
    return {
        **said,
        "focus": (start_turn(focus, named=feedback) if feedback else focus).to_state(),
        "seen": cast(dict[str, list[int]], citable(refs)),
        "guided_shown": on_screen if view is not None else state.get("guided_shown"),
    }


async def session_notes(port: GuidedSession | None) -> tuple[list[str], Refs]:
    """Inside the skill, on a free question: where the session stands, as a screen note, and what it shows,
    citable. No step, no model call: the session waits while René answers."""
    if port is None:
        return [], {}
    view = await port.view()
    card = None if view.proposal_id is None else await port.proposal(view.proposal_id)
    return [session_note(view, card)], citable(refs_of(view, card))


def citable(refs: Sequence[ObjectRef]) -> Refs:
    """What a step shows, as the ids René may cite, by type."""
    return merge_refs(*({cast(RefType, r.type): [int(r.id)]} for r in refs))


def guided_stats(answer: Mapping[str, Any]) -> dict[str, Any]:
    """A guided step as its turn's run keeps it (`stats.guided`): the move, a refusal, where the session
    stands, and the session step's own run (its model calls, in the console)."""
    step = answer["guided"]
    view = step["view"] or {}
    return {
        "move": step["move"],
        "refused": step["refused"],
        "status": view.get("status"),
        "proposal_id": view.get("proposal_id"),
        "run_id": view.get("run_id"),
    }
