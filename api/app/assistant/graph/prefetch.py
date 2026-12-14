"""Reads the objects the PO named or pointed at, by code, before the model's first call (ADR-054).

Each object is read with the bound set's reader (`get_object` in v1, `get_items` in v2) and kept as a call and
its result, the pair the model's own call makes, so the answer, its check and the chips read them alike. A
prefetch takes no tool round and no model call; an object that does not exist, or a reader that fails, is a
note the model reads, never a failed turn.
"""

import logging
import time
from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage, AnyMessage

from app.assistant.graph.events import code_call_id, result_message, tool_chip
from app.assistant.graph.state import AssistantContext
from app.assistant.graph.tool_call import returned
from app.assistant.memory.focus import Card
from app.assistant.refs import ObjectRef, Refs
from app.assistant.tools.result import ToolError, ToolResult, merge_refs

log = logging.getLogger(__name__)


async def prefetch(
    ctx: AssistantContext, named: Sequence[ObjectRef], turn: int, *, seed_keys: bool
) -> tuple[list[AnyMessage], list[dict[str, Any]], Refs, list[Card]]:
    """The objects the PO named or pointed at, fetched by code before the model's first turn: per object a
    call of the tool set's reader (`get_object` in v1, `get_items` in v2; id `pre-…`) and its result, its
    chip marked `auto` (« trouvé par René »), its focus card. A refusal (no such object) or a reader that
    fails is the result's `erreur`, which the model reads; the turn goes on. `seed_keys`: whether the PO wrote
    a « BL-<n> » (`result_message`)."""
    tool = ctx.toolset.read_tool
    messages: list[AnyMessage] = []
    entries: list[dict[str, Any]] = []
    found: Refs = {}
    cards: list[Card] = []
    for ref in named:
        call_id = code_call_id()
        args = ctx.toolset.read_args(ref)
        await ctx.emit({"type": "tool_call", "id": call_id, "name": tool.name, "args": args, "auto": True})
        started = time.perf_counter()
        error: str | None = None
        try:
            parsed = tool.spec.args.model_validate(args)
            result = await tool.run(parsed, ctx.tools)
        except ToolError as e:
            error = str(e)
        except Exception:  # a reader failed (the database, Plane): a note for the model, never a failed turn
            log.exception("prefetch of %s failed", ref)
            error = f"{ref} : lecture impossible pour le moment"
        if error is not None:
            result = ToolResult(data={"erreur": error})
        else:
            cards.extend(returned(tool, parsed, result)[1])
        ms = round((time.perf_counter() - started) * 1000)
        chip = {**tool_chip(call_id, tool.name, result, ms, error), "auto": True}
        await ctx.emit({"type": "tool_result", **chip})
        messages.append(AIMessage("", tool_calls=[{"name": tool.name, "args": args, "id": call_id}]))
        messages.append(result_message(call_id, tool.name, result, seed_keys=seed_keys))
        entries.append({"kind": "tool", "turn": turn, "args": args, **chip})
        found = merge_refs(found, result.refs)
    return messages, entries, found, cards


async def fresh_cards(ctx: AssistantContext, refs: Sequence[ObjectRef]) -> list[Card]:
    """The focus cards of objects changed since the PO's last message, read again by code with the set's
    reader (René logic 1): no call in the transcript and no chip, the card only, so the focus block and the
    labels beside the keys say what the object is now. An object gone, or a failed reader, keeps its card."""
    tool = ctx.toolset.read_tool
    cards: list[Card] = []
    for ref in refs:
        try:
            parsed = tool.spec.args.model_validate(ctx.toolset.read_args(ref))
            result = await tool.run(parsed, ctx.tools)
        except ToolError:
            continue
        except Exception:  # the database, Plane: the old card stays, the turn goes on
            log.exception("fresh card of %s failed", ref)
            continue
        cards.extend(returned(tool, parsed, result)[1])
    return cards
