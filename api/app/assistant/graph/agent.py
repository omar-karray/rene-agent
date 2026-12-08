"""The `agent` node: one model call with the bound tools (`LLMRouter.tool_turn`, native tool calling).

The set's tools are bound (inside a skill the PO started, the skill's alone, ADR-091), never `tool_choice`
(LM Studio ignores it). Only the first call of a message is kept, validated with the tool's Pydantic
model; an unknown tool or invalid arguments get one retry per turn through an error tool message. A
message with no tool call ends the loop and its text is never shown (rule 2); with nothing read yet this
turn, the model is reminded once which tool answers what.
"""

from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError

from app.assistant.graph.binding import active_skill, bound_tools
from app.assistant.graph.events import status
from app.assistant.graph.state import AssistantState, Context
from app.assistant.tools.tool import Tool, render_result
from app.assistant.views import log_budget, tool_view

MAX_ROUNDS = 4  # tool rounds per message; then the answer is written with what was found
MAX_INVALID = 1  # invalid tool calls retried per message
MAX_TOOL_TURNS = MAX_ROUNDS + MAX_INVALID + 1  # model calls in tool turns per message, whatever happens


def _call_error(call: Mapping[str, Any], bound: Mapping[str, Tool]) -> str | None:
    """Why a call cannot run (an unknown tool, invalid arguments), in the model's words; None if it can."""
    tool = bound.get(call["name"])
    if tool is None:
        return f"outil inconnu : {call['name']!r} ; outils : {', '.join(bound)}"
    try:
        tool.spec.args.model_validate(call["args"])
    except ValidationError as e:
        return f"arguments invalides pour {call['name']} : {e}"[:600]
    return None


async def agent(state: AssistantState, runtime: Context) -> AssistantState:
    """The `agent` node: one tool turn of the model, routed to `tools`, back to `agent`, or to `answer`."""
    ctx = runtime.context
    if state.get("rounds", 0) >= MAX_ROUNDS or state.get("tool_turns", 0) >= MAX_TOOL_TURNS:
        return {"next": "answer"}
    await status(ctx, "thinking")
    skill = active_skill(state, ctx.toolset)  # inside a skill, its tools alone (ADR-091)
    bound = bound_tools(ctx.toolset, ctx.writes, skill)
    view, report = tool_view(
        state, ctx.demo_now, ctx.budget, writes=ctx.writes, toolset=ctx.toolset, skill=skill
    )
    log_budget(report, ctx.run_id)
    turn = await ctx.router.tool_turn(view, tuple(t.spec for t in bound.values()))
    counted: AssistantState = {
        "tool_turns": state.get("tool_turns", 0) + 1,
        "spent": [*state.get("spent", []), turn.tokens],
        "budget_log": [*state.get("budget_log", []), report],
    }
    if not turn.message.tool_calls:  # its text is never shown (rule 2)
        if state.get("rounds", 0) == 0 and not state.get("nudged") and not state.get("prefetched"):
            # Nothing found yet this turn: a small model sometimes answers from nowhere. Remind it once which
            # tool answers what; a second « no tool » is taken as meant. After a prefetch the data is there:
            # no reminder, unless all it read is context (`CONTEXT_TYPES`: a module named in passing does not
            # say what the wiki or the offers say of it).
            return {**counted, "nudged": True, "next": "agent"}
        return {**counted, "next": "answer"}
    first = turn.message.tool_calls[0]  # one tool per round: the others are dropped, never run
    call: dict[str, Any] = {
        "name": first["name"],
        "args": first["args"],
        "id": first.get("id") or f"call-{uuid4().hex[:12]}",
    }
    asked = AIMessage("", tool_calls=[call])  # the transcript keeps the call alone, without any text
    error = _call_error(call, bound)
    if error is None:
        return {**counted, "messages": [asked], "pending": call, "next": "tools"}
    refused = ToolMessage(
        render_result(call["name"], {"erreur": error}),
        tool_call_id=call["id"],
        name=call["name"],
        artifact={"data": {}, "refs": {}, "count": 0},
    )
    invalid = state.get("invalid", 0) + 1
    return {
        **counted,
        "messages": [asked, refused],
        "invalid": invalid,
        "next": "agent" if invalid <= MAX_INVALID else "answer",
    }
