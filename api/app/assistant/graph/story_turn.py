"""The story parts of a turn (rev 2 layer 4b, plan L5.1 and L5.5): what code does itself around René's
stories, with no model call. Three hooks, one per node that needs it:

- `watch` (`prepare`): the stories and bugs' sheets the conversation watches are read again; when « Rédiger
  les stories » is active and its story or sheet was sent, rejected or deleted on its card since the PO's last
  message, code ends the skill with its exit line (`skills/story/ends.py`, unless pinned:
  `switch.end_skill`);
- `take_offer` (`read_intent`): the PO's short « oui » to René's story offer (`confirmed_draft`, read by
  `prepare`) is code's own `draft_story` call on the offered request, another story when the offer was for
  one (`confirmed_another`): no model round, no read of the intent, the key never retyped (ADR-112 (2)). The
  story skill loads on it as on any draft (`load_skill`, its entry line on the request);
- `code_answer` (`answer`): after code's own draft, code writes the answer too, the card's line
  (`skills/story/lines.py`): « La story US-s est prête : elle attend votre validation. »

Node names and state keys are part of stored checkpoints: these hooks add keys, never rename one.
"""

from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AIMessage

from app.assistant.answers.answer import wire
from app.assistant.graph.binding import active_skill, bound_tools
from app.assistant.graph.events import code_call_id, tell_skill
from app.assistant.graph.state import AssistantContext, AssistantState
from app.assistant.memory.focus import Focus, focus_of
from app.assistant.refs import ObjectRef
from app.assistant.skills.registry import skill_named
from app.assistant.skills.story.ends import (
    Outcome,
    outcome_of,
    sheets_watched_after,
    story_end,
    watched_after,
)
from app.assistant.skills.story.lines import story_line_text
from app.assistant.skills.switch import end_skill, load_skill
from app.assistant.tools.ports import StoryCard
from app.assistant.tools.writes.bug_sheet import BugSheetCard

STORY_SKILL = "story"  # « Rédiger les stories » (`skills/story/SKILL.md`)
DRAFT_TOOL = "draft_story"
WATCHED_MAX = 5  # the stories a conversation watches at once, and the sheets: its last few
Card = StoryCard | BugSheetCard  # one row of the story table, as its card reads it (ADR-123)


@dataclass(frozen=True)
class StillOpen:
    """The stories and sheets still open after a watch: read again at the PO's next message."""

    stories: list[int]
    sheets: list[int]

    def state(self) -> AssistantState:
        return {"stories_waiting": self.stories, "sheets_waiting": self.sheets}


async def watch(
    ctx: AssistantContext, state: AssistantState, focus: Focus, turn: int
) -> tuple[Focus, list[dict[str, Any]], StillOpen]:
    """The focus after the story skill's end (if its story or sheet ended since the PO's last message), the
    thread's entry for that end, and the stories and sheets still open to watch next time."""
    entries = state.get("entries", [])
    stories = watched_after(state.get("stories_waiting", []), entries, turn)[-WATCHED_MAX:]
    sheets = sheets_watched_after(state.get("sheets_waiting", []), entries, turn)[-WATCHED_MAX:]
    cards = {story: await ctx.tools.drafts.card(story) for story in stories} | await _sheet_cards(ctx, sheets)
    outcomes: dict[int, Outcome] = {row: outcome_of(card) for row, card in cards.items()}
    still_open = StillOpen(
        stories=[s for s in stories if outcomes[s] == "open"],
        sheets=[s for s in sheets if s in cards and outcomes[s] == "open"],
    )
    ended = story_end(list(cards), outcomes, sheets=sheets) if focus.skill == STORY_SKILL else None
    if ended is None:
        return focus, [], still_open
    event, row = ended
    left, change = end_skill(focus, event, await _end_ref(ctx, cards[row], row, is_sheet=row in sheets))
    if change is None:  # pinned: the PO stays in the skill
        return focus, [], still_open
    return left, [await tell_skill(ctx, turn, change)], still_open


async def _sheet_cards(ctx: AssistantContext, sheets: list[int]) -> dict[int, Card | None]:
    """The watched sheets' cards; none when this context drafts no sheet (a tool test)."""
    port = ctx.tools.bug_sheets
    return {} if port is None else {sheet: await port.card(sheet) for sheet in sheets}


async def _end_ref(ctx: AssistantContext, card: Card | None, row: int, *, is_sheet: bool) -> str | None:
    """The key an end names: the Plane item it was sent as (« CAD-4 »), once the backlog snapshot holds it;
    otherwise a story's own key, or a sheet's bug request (its key, ADR-123 (7)); None for a deleted sheet."""
    sent = await _sent_as(ctx, card.plane_issue_id) if card is not None and card.status == "pushed" else None
    if sent is not None:
        return sent
    if not is_sheet:
        return str(ObjectRef("story", row))
    return None if card is None else str(ObjectRef("request", card.request_id))


async def _sent_as(ctx: AssistantContext, item_id: str | None) -> str | None:
    """A sent story's Plane key (« CAD-4 »), from the backlog snapshot; None when it does not hold it yet."""
    if item_id is None:
        return None
    return (await ctx.tools.data.work_item_refs([item_id])).get(item_id)


async def take_offer(ctx: AssistantContext, state: AssistantState) -> AssistantState | None:
    """Code's own `draft_story` call on the request the PO's « oui » confirmed, with the story skill loaded
    (its entry line on the request; a pinned skill stays, René says so); None when no offer was confirmed,
    or when the turn's skill (pinned elsewhere) does not bind `draft_story`: then René answers as usual."""
    request = state.get("confirmed_draft")
    if request is None:
        return None
    key = str(ObjectRef("request", request))
    focus, change = load_skill(focus_of(state), skill_named(STORY_SKILL), subject=key)
    skill = active_skill({"focus": focus.to_state()}, ctx.toolset)
    if DRAFT_TOOL not in bound_tools(ctx.toolset, ctx.writes, skill, "reads+writes"):
        return None
    args = {"request": key, **({"autre": True} if state.get("confirmed_another") else {})}
    call: dict[str, Any] = {"name": DRAFT_TOOL, "args": args, "id": code_call_id()}
    out: AssistantState = {
        "messages": [AIMessage("", tool_calls=[call])],
        "pending": {**call, "by_code": True},
        "next": "tools",
        "focus": focus.to_state(),
    }
    if change is not None:
        out["entries"] = [await tell_skill(ctx, state["turn"], change)]
    return out


def code_answer(state: AssistantState) -> dict[str, Any] | None:
    """Code's answer after its own draft (`take_offer`): the card's line, with the story and its request as
    refs and the line's data for the chat; None for any other turn (the model answers)."""
    turn = state.get("turn")
    drafted = [
        e
        for e in state.get("entries", [])
        if e.get("kind") == "tool" and e.get("turn") == turn and e.get("name") == DRAFT_TOOL
    ]
    last = drafted[-1] if drafted else None
    if last is None or not last.get("auto") or last.get("error") or last.get("story_line") is None:
        return None
    line = last["story_line"]
    refs = [ObjectRef("story", line["story_id"]), ObjectRef("request", line["request_id"])]
    return {
        "text": story_line_text(line),
        "refs": [wire(r).model_dump() for r in refs],
        "provider": None,
        "model": None,
        "seconds": None,
        "fallback": False,
        "story_line": line,  # the chat writes the same line in French or English from it
    }
