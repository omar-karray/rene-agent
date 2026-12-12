"""Builds what a turn sends the PO live and keeps in its thread: tool chips, status lines, the answer.

Events go out through `AssistantContext.emit`, sequenced by the API's hub; they carry names and ids only,
except the answer's own text. A chip is a tool call as the PO sees it; its data stays with the model.

An answer code wrote (a guided step, a question code asks, a fallback: no model) is kept in the model's
transcript marked as code's (`CODE_AUTHOR`), so the history gives it to the model as a note under the PO's
message, never as words René said (rev 2 rule 3, ADR-112): a model reading « C'est fait : la demande … est
créée » as its own line imitates it with no tool call (thread 99da089d).

A change of the thread's skill (`skills/switch.py`, rev 2 L6) is neither: a `skill` event and an entry in the
thread (`tell_skill`), never a message of the transcript.
"""

from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, ToolMessage

from app.assistant.graph.state import AssistantContext, AssistantState
from app.assistant.memory.history import CODE_AUTHOR
from app.assistant.skills.switch import SkillChange
from app.assistant.tools.result import ToolResult, labels_of
from app.assistant.tools.tool import render_result, without_seed_keys

PREFETCH_PREFIX = (
    "pre-"  # the call ids of what code fetched before the model (the eval: « resolved by code »)
)


def by_code(shown: dict[str, Any]) -> bool:
    """Whether an answer is code's: no model wrote it (the chat draws it without the model's chip)."""
    return shown.get("model") is None


async def say(
    ctx: AssistantContext, turn: int, shown: dict[str, Any], usage: dict[str, Any] | None
) -> AssistantState:
    """The turn's answer, sent to the PO and kept for the thread's reload; in the model's transcript, marked
    as code's when no model wrote it."""
    at = ctx.clock().isoformat(timespec="seconds")
    await ctx.emit({"type": "answer", "at": at, **shown})
    if usage is not None:
        await ctx.emit({"type": "usage", **usage})
    entry = {"kind": "answer", "turn": turn, "at": at, **shown, "usage": usage}
    said = AIMessage(shown["text"], name=CODE_AUTHOR) if by_code(shown) else AIMessage(shown["text"])
    return {"messages": [said], "entries": [entry]}


async def tell_skill(ctx: AssistantContext, turn: int, change: SkillChange) -> dict[str, Any]:
    """A change of the thread's skill, sent live (`skill` event); returns the thread's entry for it."""
    await ctx.emit(change.event())
    return change.entry(turn, ctx.clock().isoformat(timespec="seconds"))


def tool_chip(call_id: str, name: str, result: ToolResult, ms: int, error: str | None) -> dict[str, Any]:
    """A tool call as the PO sees it: its name, what it found (count and ids), its time, its refusal."""
    summary: dict[str, Any] = {"count": result.count, "ids": result.refs}
    if result.links:  # the pages the chips open (a backlog item in Plane): the PO's screen, not the model
        summary["links"] = result.links
    if labels := labels_of(result.data, result.refs):  # the words beside each key on the chips, read by code
        summary["labels"] = labels
    if result.filters is not None:  # the filters a count or a list ran with, shown in the row
        summary["filters"] = result.filters
    chip: dict[str, Any] = {"id": call_id, "name": name, "summary": summary, "ms": ms}
    if result.story_id is not None:
        chip["story_id"] = result.story_id
    if result.proposal_id is not None:
        chip["proposal_id"] = result.proposal_id
    if result.preview is not None:  # a priority proposal's moves, computed by code: its card shows them
        chip["preview"] = result.preview
    if result.story_line is not None:  # the line code writes under a story card (rev 2 layer 4b)
        chip["story_line"] = result.story_line
    if result.story_proposal is not None:  # René's card on a story: edit, reject, delete (rev 2 layer 4b)
        chip["story_proposal"] = result.story_proposal
    if result.bug_sheet_id is not None:  # a bug's sheet waiting for the PO (LB.2): its card
        chip["bug_sheet_id"] = result.bug_sheet_id
    if error is not None:
        chip["error"] = error
    return chip


def result_message(call_id: str, name: str, result: ToolResult, *, seed_keys: bool) -> ToolMessage:
    """A tool result as the model reads it, its data, refs and count kept in the artifact for code (which
    re-renders older results from it). `seed_keys`: the PO wrote a « BL-<n> » this turn, so the backlog
    items' seed keys stay; otherwise the model never sees them."""
    data = result.data if seed_keys else without_seed_keys(result.data)
    return ToolMessage(
        render_result(name, data),
        tool_call_id=call_id,
        name=name,
        artifact={"data": data, "refs": result.refs, "count": result.count},
    )


async def status(ctx: AssistantContext, phase: str, **more: Any) -> None:
    """Tells the PO what the turn is doing (`phase`), and first that it waits when another call holds the
    model."""
    if ctx.router.busy:  # another call holds the model: say so rather than look frozen
        await ctx.emit({"type": "status", "phase": "queued"})
    await ctx.emit({"type": "status", "phase": phase, **more})


def code_call_id() -> str:
    """The id of a call code makes itself (a prefetch, a typed decision): `pre-…`, so the eval tells it from
    the model's."""
    return f"{PREFETCH_PREFIX}{uuid4().hex[:12]}"
