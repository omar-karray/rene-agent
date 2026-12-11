"""Reads and writes a thread's checkpoint between turns: what the PO saw, and the focus they edit (its chips,
its skill and the skill's pin).

The checkpoint is the thread's record (the graph's state, saved by the checkpointer after each node); these
functions open it through the compiled graph, so they read exactly what the next turn resumes from."""

from collections.abc import Sequence
from dataclasses import replace
from typing import Any, cast

from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel

from app.assistant.graph.build import compiled, thread_config
from app.assistant.graph.state import AssistantContext, AssistantState
from app.assistant.memory.focus import MAX_WORKING_SET, Card, Focus, card_of, focus_of, with_cards
from app.assistant.refs import ObjectRef
from app.assistant.skills.registry import skill_named
from app.assistant.tools.readers.objects import fetch_object
from app.assistant.tools.result import ToolError


class ThreadView(BaseModel):
    """A thread as the chat shows it on reload."""

    thread_id: str
    entries: list[dict[str, Any]]  # the PO's messages, the tool chips and the answers, in order


async def read_entries(checkpointer: BaseCheckpointSaver[Any], thread_id: str) -> list[dict[str, Any]]:
    """What the PO saw of a thread, from its checkpoint: empty when it has none (never used, or unknown)."""
    graph = compiled(checkpointer)
    snapshot = await graph.aget_state(thread_config(thread_id))
    values = cast(AssistantState, snapshot.values or {})
    return list(values.get("entries") or [])


async def read_thread(context: AssistantContext, thread_id: str) -> ThreadView | None:
    """The thread as the PO saw it, from its checkpoint; None when it has none (never used, or unknown)."""
    entries = await read_entries(context.checkpointer, thread_id)
    return ThreadView(thread_id=thread_id, entries=entries) if entries else None


# ── The focus, as the PO sees and edits it (ADR-061) ────────────────────────────────────────────────


class FocusError(ValueError):
    """An object the PO cannot put in the focus: the fetcher's refusal, in French (« la demande 999 n'existe
    pas »)."""


async def read_focus(checkpointer: BaseCheckpointSaver[Any], thread_id: str) -> Focus:
    """A thread's focus, from its checkpoint: empty when it has none."""
    graph = compiled(checkpointer)
    snapshot = await graph.aget_state(thread_config(thread_id))
    return focus_of(snapshot.values or {})


async def write_focus(
    context: AssistantContext, thread_id: str, primary: ObjectRef | None, working_set: Sequence[ObjectRef]
) -> Focus:
    """The focus the PO set with the chips, into the thread's checkpoint; the next turn reads it. An object
    new to the focus is checked and given its card by `get_object`'s own fetcher; one it held keeps its card.
    Call it only between turns (the API refuses while one runs)."""
    current = await read_focus(context.checkpointer, thread_id)
    working = tuple(dict.fromkeys(working_set))[:MAX_WORKING_SET]
    wanted = replace(current, primary=primary, working_set=working)
    cards: list[Card] = []
    for ref in wanted.refs():
        if current.holds(ref):
            continue
        try:
            result = await fetch_object(ref, context.tools)
        except ToolError as e:
            raise FocusError(str(e)) from e
        cards.append(card_of(ref, result.data))
    focus = with_cards(wanted, cards)
    await _save(context, thread_id, focus)
    return focus


async def write_skill(
    context: AssistantContext,
    thread_id: str,
    skill: str | None,
    target: ObjectRef | None = None,
    *,
    pinned: bool = False,
) -> Focus:
    """Starts a skill (`skill`: its name) or leaves it (None) in the thread's checkpoint (ADR-091); the next
    turn binds its tools and loads its method. A skill starts unpinned unless `pinned` (rev 2 L6.4); leaving
    it drops the pin. `target`, the object the PO started it on, becomes the subject (checked and given its
    card like a chip's object). The skill's name is checked by the caller; call it only between turns (the
    API refuses while one runs)."""
    current = await read_focus(context.checkpointer, thread_id)
    if target is not None:
        current = await write_focus(context, thread_id, target, current.working_set)
    focus = replace(current, skill=skill).pinned_to(pinned)
    await _save(context, thread_id, focus)
    return focus


class NoSkill(LookupError):
    """A pin asked of a thread outside any skill: there is nothing to pin."""


async def write_pin(context: AssistantContext, thread_id: str, pinned: bool) -> Focus:
    """Pins the thread's skill, or unpins it (rev 2 L6.4): pinned, René never switches from it nor leaves it
    on its end event; it never refuses work. `NoSkill` outside a skill. Call it only between turns."""
    current = await read_focus(context.checkpointer, thread_id)
    if skill_named(current.skill) is None:
        raise NoSkill(f"no skill to pin in {thread_id}")
    focus = current.pinned_to(pinned)
    await _save(context, thread_id, focus)
    return focus


async def _save(context: AssistantContext, thread_id: str, focus: Focus) -> None:
    """The focus into the thread's checkpoint, as the last turn's `answer` node would have left it."""
    graph = compiled(context.checkpointer)
    await graph.aupdate_state(thread_config(thread_id), {"focus": focus.to_state()}, as_node="answer")
