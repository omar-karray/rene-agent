"""The `tools` node: runs the model's validated call, or code's own (TC.36), and keeps what it showed.

The result reaches the model inside `<donnees_outil>` (rule 11); its ids join `seen`, keyed by type; a chip
goes to the PO. A `ToolError` becomes the tool's answer. The same read twice in a turn returns a short note
instead of a second copy (ADR-072). Two guards follow customer words (rule 11): the focus moves only on what a
call chose before any customer text was read, and a write may name only what was shown before it.

Whether the PO asks for a change is the intent reader's reading of her message (`intent_kind`), never a
word list (ADR-112); what a write may name is bounded by provenance: a `search` over requests or themes reads
René's own titles, so what it shows may be written to, unless customer text was read before it (plan L2.5).

A call `read_intent` chose (`by_code`: a what-if's simulation, René's docs search) is code's, as a prefetch
is: its chip is marked `auto`, it takes none of the model's rounds, and the turn goes on to `answer`; when it
fails, back to the agent loop, the read's record saying why (ADR-106). The list a question is about (the
ranking, the bugs' triage: `prefetch` too) goes back to the agent loop either way, its data in the turn.
"""

import time
from collections.abc import Mapping, Sequence
from typing import Any, cast

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import BaseModel, ValidationError

from app.assistant.graph.binding import active_skill, bound_tools, turn_scope
from app.assistant.graph.events import result_message, tool_chip
from app.assistant.graph.state import WRITABLE_TYPES, AssistantState, Context
from app.assistant.memory.budget import Level
from app.assistant.memory.focus import Card, Focus, after_tool, card_of, focus_of, listed, ref_of, with_cards
from app.assistant.memory.history import current
from app.assistant.memory.results import ABRIDGED_NOTE, data_of, levels
from app.assistant.refs import REF_TYPES, ObjectRef, Refs, RefType, writes_external
from app.assistant.tools.result import ToolError, ToolResult, merge_refs
from app.assistant.tools.sets.toolset import ToolSet
from app.assistant.tools.tool import Tool
from app.assistant.tools.writes.story import NotAsked


async def tool_call(state: AssistantState, runtime: Context) -> AssistantState:
    """The `tools` node: runs the pending call, sends its chip, updates `seen`, `writable` and the focus."""
    ctx = runtime.context
    call = state["pending"]
    assert call is not None  # `agent` sends only a validated call here
    skill = active_skill(state, ctx.toolset)
    tool = bound_tools(ctx.toolset, ctx.writes, skill, turn_scope(state))[call["name"]]
    args = tool.spec.args.model_validate(call["args"])
    shown_args = args.model_dump(mode="json", exclude_none=True)
    by_code = bool(call.get("by_code"))  # `read_intent` chose it, not the model (TC.36)
    auto = {"auto": True} if by_code else {}
    await ctx.emit({"type": "tool_call", "id": call["id"], "name": tool.name, "args": shown_args, **auto})
    await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name})

    async def on_step(step: str) -> None:
        await ctx.emit({"type": "status", "phase": "tool", "tool": tool.name, "step": step})

    writable = state.get("writable", {})
    focus = focus_of(state)
    env = ctx.tools.with_turn(
        writable=writable,
        drafted=state.get("drafted", False),
        on_step=on_step,
        focus=focus,
        activity_from=state.get("activity_from"),
        intent=intent_kind(state),
        skill=None if skill is None else skill.name,
        proposed=state.get("proposed", False),
        confirmed_story=state.get("confirmed_draft"),
    )
    started = time.perf_counter()
    error: str | None = None
    offered: int | None = None  # René's draft offer, recorded by code (owner rule C)
    # The same read again in this turn: a short note, not a second copy (ADR-072), since a model may re-read
    # the same objects several times at a high token cost. Its data is still in the view, whole or abridged.
    repeated = read_before(state, tool, args, ctx.toolset, *results_room(state, ctx.budget.results))
    try:
        result = repeated if repeated is not None else await tool.run(args, env)
    except ToolError as e:
        error = str(e)
        result = ToolResult(data={"erreur": error})
        if isinstance(e, NotAsked):
            offered = e.request_id
    ms = round((time.perf_counter() - started) * 1000)
    # Two guards, two questions (rule 11). The working set: was this call chosen before any customer words
    # were read (then the list it returned is René's « last list »)? A write: has nothing of this turn,
    # this call's own result included, shown customer words (then what it showed may be written to)? A
    # repeated read reads nothing: it changes neither.
    trusted = not state.get("customer_read", False)
    customer_read = not trusted or (tool.reads_customer_text(args) and repeated is None)
    if error is None and repeated is None:
        named = [ref_of(r) for r in state.get("named", [])]
        focus = moved(focus, tool, args, result, trusted=trusted, named=named)
    chip = {**tool_chip(call["id"], tool.name, result, ms, error), **auto}
    await ctx.emit({"type": "tool_result", **chip})
    answer = result_message(call["id"], tool.name, result, seed_keys=writes_external(state["question"]))
    return {
        **(_after_code(state, call, error) if by_code else {"next": "agent"}),
        "messages": [answer],
        "entries": [{"kind": "tool", "turn": state["turn"], "args": shown_args, **chip}],
        "seen": cast(dict[str, list[int]], result.refs),
        "rounds": state.get("rounds", 0) + (0 if by_code else 1),  # code's call takes none of the model's
        "drafted": state.get("drafted", False)
        or result.story_id is not None
        or result.bug_sheet_id is not None,
        # René's card on a story is a proposal too: one change at a time (rev 2 layer 4b)
        "proposed": state.get("proposed", False)
        or result.proposal_id is not None
        or result.story_proposal is not None,
        **_offer(offered, result, state),
        "writable": writable if customer_read or repeated else _grown(writable, result.refs),
        "customer_read": customer_read,
        "pending": None,
        "focus": focus.to_state(),
    }


def _offer(refused_for: int | None, result: ToolResult, state: AssistantState) -> AssistantState:
    """René's story offer after this call, recorded by code (owner rule C, rev 2 L5.2): the request a
    `draft_story` refusal offered a story for; or, a waiting draft handed back, another story for its request
    (code's line under the card offers it); else the offer as it stood."""
    if refused_for is not None:
        return {"offered_draft": refused_for, "offered_another": False}
    line = result.story_line
    if line is not None and line.get("line") == "waiting":
        return {"offered_draft": int(line["request_id"]), "offered_another": True}
    return {
        "offered_draft": state.get("offered_draft"),
        "offered_another": state.get("offered_another", False),
    }


def intent_kind(state: AssistantState) -> str | None:
    """What the PO's message asks, as `read_intent` read it (its `kind`); None when it was not read (inside a
    skill she started, the router off): the tools' guard then lets the bound tools decide (ADR-112)."""
    intent = state.get("intent")
    kind = intent.get("kind") if intent else None
    return kind if isinstance(kind, str) else None


def _after_code(state: AssistantState, call: Mapping[str, Any], error: str | None) -> AssistantState:
    """Where the turn goes after code's own call. A prefetch (the list a question is about): the agent loop,
    with the data there (no no-tool reminder) when it was read. Otherwise the answer, written from its result;
    when the tool refused (a request not in the plan, a bug, a change that changes nothing), the agent loop,
    the read's record saying why."""
    if call.get("prefetch"):
        return {"next": "agent", "prefetched": state.get("prefetched", False) or error is None}
    if error is None:
        return {"next": "answer"}
    refused = f"{call['name']} refused: {error}"[:300]
    intent = {**(state.get("intent") or {}), "route": "agent", "fallback": refused}
    return {"next": "agent", "intent": intent}


def results_room(state: AssistantState, budget: int) -> tuple[int, int | None]:
    """The tokens this turn's results were held to in the agent's last view (its window may leave less than
    the results `budget`), and the window's room for them when it shortened the newest: what `read_before`
    reads the forms with. The budget, and no window, before any agent call."""
    views = [r for r in state.get("budget_log", []) if r.get("call") == "agent"]
    kept = views[-1].get("kept", {}) if views else {}
    limit, ceiling = kept.get("results_limit"), kept.get("results_ceiling")
    return (limit if isinstance(limit, int) else budget), (ceiling if isinstance(ceiling, int) else None)


ALREADY_READ = (
    "{keys} : déjà lu dans ce message avec les mêmes arguments, ses données sont plus haut{how} ; "
    "réponds avec elles, sans le relire"
)
HOW_SENT: dict[Level, str] = {
    "whole": "",
    "abridged": f" ({ABRIDGED_NOTE})",
    "keys": "",
    "cut": " (coupé à ses premières lignes pour la fenêtre du modèle : relis les autres par morceaux)",
}


def read_before(
    state: AssistantState,
    tool: Tool,
    args: BaseModel,
    toolset: ToolSet,
    limit: int,
    ceiling: int | None = None,
) -> ToolResult | None:
    """A note instead of a second read (ADR-072): when this call is the set's reader (`get_object`,
    `get_items`) with the same arguments as a read of this turn (the prefetch's included) that succeeded and
    that the view still sends whole or abridged. None: the call runs."""
    if tool.name != toolset.read_tool.name:
        return None
    turn = current(state.get("messages", []))
    calls = {c["id"]: c for m in turn if isinstance(m, AIMessage) for c in m.tool_calls}
    results = [m for m in turn if isinstance(m, ToolMessage)]
    wanted = args.model_dump()
    for result, level in zip(results, levels(results, limit, ceiling), strict=True):
        call = calls.get(result.tool_call_id)
        data = data_of(result)
        if call is None or call["name"] != tool.name or "erreur" in data or level == "keys":
            continue
        try:
            same = tool.spec.args.model_validate(call["args"]).model_dump() == wanted
        except ValidationError:
            continue
        if same:
            objects = [r for r in tool.subjects(args, ToolResult(data=data)) if r.type in REF_TYPES]
            refs = merge_refs(*({cast(RefType, r.type): [cast(int, r.id)]} for r in objects))
            keys = ", ".join(map(str, objects)) or "cet objet"
            note = ALREADY_READ.format(keys=keys, how=HOW_SENT[level])
            return ToolResult(data={"note": note}, refs=refs, count=len(objects))
    return None


def _grown(writable: Mapping[str, list[int]], refs: Refs) -> dict[str, list[int]]:
    """What a write may name, with what a tool showed before any customer words were read this turn."""
    return {
        kind: list(dict.fromkeys([*writable.get(kind, []), *refs.get(kind, [])])) for kind in WRITABLE_TYPES
    }


def moved(
    focus: Focus,
    tool: Tool,
    args: BaseModel,
    result: ToolResult,
    *,
    trusted: bool,
    named: Sequence[ObjectRef],
) -> Focus:
    """The focus after a call: `after_tool` on the objects the tool returned (not their relations, nor what a
    list only mentions), with their cards (`returned`: a re-read subject gets its fresh card). The subject
    never moves here: it is the PO's (ADR-061)."""
    subjects, cards = returned(tool, args, result)
    return with_cards(after_tool(focus, subjects, trusted=trusted, named=named), cards)


def returned(tool: Tool, args: BaseModel, result: ToolResult) -> tuple[list[ObjectRef], list[Card]]:
    """The objects a call returned and their cards from its data: `get_object`'s view; a list's rows (a v2
    tool's items, `get_items`' included), in order; none for an object a tool acted on (it keeps the card it
    had). One rule for the focus after the model's call and for the prefetch's cards."""
    subjects = tool.subjects(args, result)
    if tool.returns == "argument":
        return subjects, [card_of(ref, result.data) for ref in subjects]
    if tool.returns == "target":
        return subjects, []
    cards = listed(subjects, result.data)
    return [card.ref for card in cards], cards
