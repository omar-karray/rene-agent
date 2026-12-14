"""The `agent` node: one model call with the bound tools (`LLMRouter.tool_turn`, native tool calling).

The tools bound are those the router's reading needs (`binding.bound_tools`: a question, the read tools; a
change or a read that does not hold, the write tools too; inside a skill the PO started, the skill's list,
ADR-091, ADR-112), never `tool_choice` (LM Studio ignores it); the run records them (`stats.bound`). A
message code reads as a what-if (`hints.asks_what_if`, her words only), or that `read_intent` read as one
without a path of its own (TC.36), is offered `simulate_ranking` alone in its first round, when that tool is
bound: a small model otherwise reads the
method and computes the move itself, which the answer check refuses (golden 2026-12-08, ADR-099 amended);
its other tools come back once a round has run. Only the first call of a message is kept, validated with
the tool's Pydantic model; an unknown tool or invalid arguments get one retry per turn through an error tool
message, in French, naming the field missing or unknown and the fields accepted (`args.invalid_args`); each
refused call is kept for the run's stats (`refused_calls`, ADR-100). A message with no tool call ends the
loop and its text is never shown (rule 2); with nothing read yet this turn, the model is reminded once which
tool answers what.
"""

from collections.abc import Mapping
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError

from app.assistant.graph.binding import active_skill, bound_scope, bound_tools, turn_scope
from app.assistant.graph.events import status
from app.assistant.graph.hints import asks_what_if
from app.assistant.graph.state import AssistantState, Context
from app.assistant.memory.history import current
from app.assistant.tools.args import invalid_args
from app.assistant.tools.tool import Tool, render_result
from app.assistant.views import log_budget, tool_view

MAX_ROUNDS = 4  # tool rounds per message; then the answer is written with what was found
MAX_INVALID = 1  # invalid tool calls retried per message
MAX_TOOL_TURNS = MAX_ROUNDS + MAX_INVALID + 1  # model calls in tool turns per message, whatever happens


WHAT_IF_TOOL = "simulate_ranking"


def reads_what_if(state: AssistantState) -> bool:
    """Whether the message is a what-if: code's rule says so, or `read_intent` read one whose own path did not
    hold (no supposition read, a request not designated: TC.36). Not once code ran the simulation itself
    this turn and it was refused: the model reads why, with every tool."""
    simulated = any(
        isinstance(m, ToolMessage) and m.name == WHAT_IF_TOOL for m in current(state.get("messages", []))
    )
    read = (state.get("intent") or {}).get("kind") == "what_if"
    return not simulated and (read or asks_what_if(state.get("question", "")))


def steered(bound: Mapping[str, Tool], state: AssistantState) -> Mapping[str, Tool]:
    """The tools offered this round: `simulate_ranking` alone in the first round of a what-if, when bound
    (a skill without it keeps its own); else every bound tool."""
    if state.get("rounds", 0) == 0 and WHAT_IF_TOOL in bound and reads_what_if(state):
        return {WHAT_IF_TOOL: bound[WHAT_IF_TOOL]}
    return bound


def _call_error(call: Mapping[str, Any], bound: Mapping[str, Tool]) -> str | None:
    """Why a call cannot run (an unknown tool, invalid arguments), in the model's words; None if it can."""
    tool = bound.get(call["name"])
    if tool is None:
        return f"outil inconnu : {call['name']!r} ; outils : {', '.join(bound)}"
    try:
        tool.spec.args.model_validate(call["args"])
    except ValidationError as e:
        return f"arguments invalides pour {call['name']} : {invalid_args(tool.spec.args, e)}"[:600]
    return None


async def agent(state: AssistantState, runtime: Context) -> AssistantState:
    """The `agent` node: one tool turn of the model, routed to `tools`, back to `agent`, or to `answer`."""
    ctx = runtime.context
    if state.get("rounds", 0) >= MAX_ROUNDS or state.get("tool_turns", 0) >= MAX_TOOL_TURNS:
        return {"next": "answer"}
    await status(ctx, "thinking")
    skill = active_skill(state, ctx.toolset)  # inside a skill, its tools (ADR-091)
    binding = bound_tools(ctx.toolset, ctx.writes, skill, turn_scope(state))  # by the router's read
    bound = steered(binding, state)
    view, report = tool_view(
        state, ctx.demo_now, ctx.budget, bound=binding, toolset=ctx.toolset, skill=skill, po_name=ctx.po_name
    )
    log_budget(report, ctx.run_id)
    turn = await ctx.router.tool_turn(view, tuple(t.spec for t in bound.values()))
    counted: AssistantState = {
        **({"steered": WHAT_IF_TOOL} if len(bound) == 1 and WHAT_IF_TOOL in bound else {}),
        "bound": {"scope": bound_scope(ctx.toolset, binding), "tools": list(binding)},
        "tool_turns": state.get("tool_turns", 0) + 1,
        "recovered": state.get("recovered", 0) + turn.recovered,  # calls written as text (ADR-121 quirk)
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
    kept = {"name": call["name"], "args": call["args"], "error": error}  # the run's record (ADR-100)
    return {
        **counted,
        "messages": [asked, refused],
        "invalid": invalid,
        "refused_calls": [*state.get("refused_calls", []), kept],
        "next": "agent" if invalid <= MAX_INVALID else "answer",
    }
