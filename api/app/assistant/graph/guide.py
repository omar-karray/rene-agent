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

The skill ends with the session (rev 2 L6.3, `end_event`): once its queue went through, or on « Arrêter »,
the thread leaves « Analyser les retours », silently: the composer's chip says it (ADR-127 (1)). The session
itself stays where it is: the « Reprendre » button, or `/analyser`, takes it on.
"""

from collections.abc import Mapping, Sequence
from typing import Any, cast

from app.assistant.answers.answer import wire
from app.assistant.cleanup import moves as cleanup_moves
from app.assistant.cleanup.guide import cleanup_notes, tidy
from app.assistant.cleanup.port import CleanupSession
from app.assistant.graph.binding import SKILL_SETS, active_skill
from app.assistant.graph.events import say, status, tell_skill
from app.assistant.graph.state import AssistantState, Context
from app.assistant.guided.drive import DECISIONS, Driven, drive
from app.assistant.guided.lines import payload, refs_of, session_note, step_text
from app.assistant.guided.moves import SKILL, Asked, GuidedButton, Step, on_subject, step_of
from app.assistant.guided.port import GuidedSession
from app.assistant.memory.focus import focus_of, start_turn
from app.assistant.refs import ObjectRef, Refs, RefType
from app.assistant.skills.commands import command_in
from app.assistant.skills.model import EndEvent, Skill
from app.assistant.skills.switch import end_skill
from app.assistant.tools.result import merge_refs
from app.assistant.tools.sets.toolset import ToolSet
from app.changes.service import ProposalView

GUIDED_TOOL = "guided_analysis"  # the status the chat shows while a step runs (`status{phase: tool}`)


def guided_step(state: Mapping[str, Any], toolset: ToolSet) -> Step | None:
    """The step of the guided analysis this turn's message asks, or None (a question for René). The command
    counts on the sets the skills are written in only, as every skill command (`SKILL_SETS`)."""
    raw = state.get("guided_button")
    button = None if raw is None else GuidedButton.model_validate(raw)
    started = command_in(state["question"]) if toolset.name in SKILL_SETS else None
    skill = active_skill(state, toolset)
    asked = state.get("guided_asked")
    step = step_of(
        state["question"],
        button,
        command=started is not None and started.name == SKILL,
        in_skill=skill is not None and skill.name == SKILL,
        asked=None if asked is None else Asked.model_validate(asked),
    )
    if step is not None and button is None:  # a bare `/analyser` starts on the subject (René logic 2)
        step = on_subject(step, focus_of(state).primary)
    # rev 2 layer 4b: inside « Organiser les demandes », while a cleanup card is on screen, a typed word
    tidying = (
        skill is not None and skill.name == cleanup_moves.SKILL and state.get("cleanup_shown") is not None
    )
    if step is None and started is None and tidying:
        return cleanup_moves.typed_step(state["question"])
    return step


async def guide(state: AssistantState, runtime: Context) -> AssistantState:
    """Runs the step `prepare` read, and answers with what code says of it."""
    ctx = runtime.context
    raw = state.get("guided")
    assert raw is not None  # `prepare` routes here only with a step
    step = Step.model_validate(raw)
    if step.flow == "cleanup":  # rev 2 layer 4b: the backlog's cleanup, inside « Organiser les demandes »
        return await tidy(state, runtime, step)
    await status(ctx, "tool", tool=GUIDED_TOOL)
    if ctx.guided is not None:  # each feedback the step reads, said live: « René lit FB-412 »

        async def reading(feedback_id: int) -> None:
            await status(ctx, "tool", tool=GUIDED_TOOL, feedback_id=feedback_id)

        ctx.guided.listen(reading, ctx.tools.thread_id)
    driven = await drive(ctx.guided, step, state.get("guided_shown"), state.get("guided_next"))
    view = driven.view
    on_screen = None if view is None else view.proposal_id
    card = None if on_screen is None or ctx.guided is None else await ctx.guided.proposal(on_screen)
    answered = await _answered(ctx.guided, driven)
    refs = refs_of(view, card)
    shown = {
        "text": step_text(driven, card, answered),
        "refs": [wire(r).model_dump() for r in refs],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        "guided": payload(driven, answered),  # written by code: the chat draws it, no violet, no model chip
    }
    said = await say(ctx, state["turn"], shown, None)
    focus = focus_of(state)
    feedback = [r for r in refs if r.type == "feedback"]
    focus = start_turn(focus, named=feedback) if feedback else focus
    if (event := end_event(driven)) is not None:  # the skill ends here (L6.3)
        focus, change = end_skill(focus, event)
        if change is not None:
            said = {**said, "entries": [*said["entries"], await tell_skill(ctx, state["turn"], change)]}
    return {
        **said,
        "focus": focus.to_state(),
        "seen": cast(dict[str, list[int]], citable(refs)),
        "guided_shown": on_screen if view is not None else state.get("guided_shown"),
        "guided_next": _named_next(driven, state.get("guided_next")),
        "guided_asked": None if driven.asked is None else driven.asked.model_dump(mode="json"),
    }


def end_event(driven: Driven) -> EndEvent | None:
    """The skill's end event the step is (rev 2 L6.3): « Arrêter » went through (`analysis_stopped`), or the
    queue went through (`analysis_done`); None for any other step, and for one that moved nothing."""
    if driven.refused is not None or driven.asked is not None:
        return None
    if driven.move == "stop":
        return "analysis_stopped"
    if driven.view is not None and driven.view.status == "done":
        return "analysis_done"
    return None


async def _answered(port: GuidedSession | None, driven: Driven) -> ProposalView | None:
    """The proposal the PO's answer decided, as it ended (René says what it did); None for another move."""
    if port is None or driven.refused is not None or driven.move not in DECISIONS - {"stop"}:
        return None
    decided = None if driven.before is None else driven.before.proposal_id
    return None if decided is None else await port.proposal(decided)


def _named_next(driven: Driven, kept: int | None) -> int | None:
    """The feedback the thread passes with the PO's next answer: the one she just named while a card waited;
    none once an answer carried it (a decision or « Reprendre » that went through)."""
    if driven.queued is not None:
        return driven.queued
    resumed = driven.move == "open" and driven.before is not None and driven.before.status == "paused"
    moved = driven.refused is None and driven.asked is None  # a question asked: the answer still to come
    carried = moved and (driven.move in DECISIONS or driven.move == "resume" or resumed)
    return None if carried else kept


async def session_notes(port: GuidedSession | None) -> tuple[list[str], Refs]:
    """Inside the skill, on a free question: where the session stands, as a screen note, and what it shows,
    citable. No step, no model call: the session waits while René answers."""
    if port is None:
        return [], {}
    view = await port.view()
    card = None if view.proposal_id is None else await port.proposal(view.proposal_id)
    return [session_note(view, card)], citable(refs_of(view, card))


async def skill_context(
    port: GuidedSession | None, skill: Skill | None, cleanup: CleanupSession | None = None
) -> tuple[list[str], Refs]:
    """What René is told of the active skill's state before his tools are bound, in whichever node the skill
    became active (`prepare`: started or kept; `read_intent`: loaded by code, rev 2 L6.2): inside « Analyser
    les retours », where the session stands (`session_notes`); inside « Organiser les demandes », where the
    cleanup stands when it waits (`cleanup_notes`, rev 2 layer 4b); any other skill, nothing."""
    if skill is not None and skill.name == cleanup_moves.SKILL:  # rev 2 layer 4b: the cleanup, if it waits
        return await cleanup_notes(cleanup)
    if skill is None or skill.name != SKILL:
        return [], {}
    return await session_notes(port)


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
