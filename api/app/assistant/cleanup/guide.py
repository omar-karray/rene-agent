"""The guided cleanup's step in the `guide` node (LT 5c): run by code, answered by code, no model call.

`prepare` (a cleanup button, or a typed word while a cleanup card is on screen) or `read_intent` (« fais le
ménage dans le backlog », the router's `cleanup` inside « Organiser les demandes ») hands a step whose flow is
the cleanup to `guide`, which calls `tidy`. The step runs on the person's session (`drive`), then the answer
is code's: the step's text, kept in the thread and the model's transcript, and its data (`guided`, with `flow:
cleanup`) for the chat to draw in the PO's language. The card is the proposal's own, decided through the
session again, never applied by the chat. The card on screen is kept (`cleanup_shown`): a typed « oui »
answers it, and only while it is the session's. The skill stays: the cleanup is one of « Organiser les
demandes »'s ways, not a mode of its own.
"""

from typing import Any, cast

from app.assistant.answers.answer import wire
from app.assistant.cleanup.drive import drive
from app.assistant.cleanup.lines import payload, refs_of, session_note, step_text
from app.assistant.cleanup.port import CleanupSession
from app.assistant.graph.events import say, status
from app.assistant.graph.state import AssistantState, Context
from app.assistant.guided.moves import Step
from app.assistant.memory.focus import focus_of, start_turn
from app.assistant.refs import Refs, RefType
from app.assistant.tools.result import merge_refs
from app.cleanup.session import CleanupView

CLEANUP_TOOL = "guided_cleanup"  # the status the chat shows while a step runs (`status{phase: tool}`)


async def tidy(state: AssistantState, runtime: Context, step: Step) -> AssistantState:
    """Runs the cleanup step `step`, and answers with what code says of it."""
    ctx = runtime.context
    await status(ctx, "tool", tool=CLEANUP_TOOL)
    if ctx.cleanup is not None:
        ctx.cleanup.listen(ctx.tools.thread_id)
    driven = await drive(ctx.cleanup, step, state.get("cleanup_shown"))
    view = driven.view
    refs = refs_of(view)
    shown: dict[str, Any] = {
        "text": step_text(driven),
        "refs": [wire(r).model_dump() for r in refs],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        # written by code: the chat draws it (its guided step, `flow: cleanup`), no model chip
        "guided": payload(driven),
    }
    said = await say(ctx, state["turn"], shown, None)
    focus = focus_of(state)
    focus = start_turn(focus, named=refs) if refs else focus
    shown_now = state.get("cleanup_shown") if view is None else _on_screen(view)
    return {
        **said,
        "focus": focus.to_state(),
        "seen": cast(dict[str, list[int]], merge_refs(*({cast(RefType, r.type): [int(r.id)]} for r in refs))),
        "cleanup_shown": shown_now,
    }


def _on_screen(view: CleanupView) -> int | None:
    """The card the session waits on (on screen, or stopped over it); None once it ended."""
    return view.proposal_id if view.status in ("waiting", "paused") else None


async def cleanup_notes(port: CleanupSession | None) -> tuple[list[str], Refs]:
    """Inside « Organiser les demandes », on a free question while the cleanup waits: where it stands, and
    what its card is about, citable. No step: the session waits while René answers."""
    if port is None:
        return [], {}
    view = await port.view()
    note = session_note(view)
    refs = refs_of(view)
    return ([] if note is None else [note]), merge_refs(*({cast(RefType, r.type): [int(r.id)]} for r in refs))
