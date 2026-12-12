"""When « Rédiger les stories » ends by itself (rev 2 layer 4b, map §1.3 and §5.1 F): the story it worked on
was sent to Plane, rejected or deleted. Pure: the caller reads where each story stands
(`graph/story_turn.py`).

The PO decides a story on its card, outside René's turn (the story's own routes; the send stays their click,
hard rule 4), so code sees the outcome at their next message: the stories the conversation watched (those
that waited for the PO at the last message, and those the last turn drafted or showed) are read again, and
the skill ends when one of them reached an end and none of them still waits (« une autre », « régénère »:
a story still waits, the skill stays). The newest ended story names the end.
"""

from collections.abc import Mapping, Sequence
from typing import Literal

from app.assistant.skills.model import EndEvent
from app.assistant.tools.ports import StoryCard

# Where a watched story stands: still to decide (`open`: waiting, being written, or approved with its send to
# retry), or one of the three ends.
Outcome = Literal["open", "pushed", "rejected", "deleted"]
END_OF: Mapping[Outcome, EndEvent] = {
    "pushed": "story_pushed",
    "rejected": "story_rejected",
    "deleted": "story_deleted",
}


def outcome_of(card: StoryCard | None) -> Outcome:
    """A watched story's outcome from its card: None is a story the PO deleted (it was watched, so it
    existed); sent, rejected; anything else is still open."""
    if card is None:
        return "deleted"
    if card.status == "pushed":
        return "pushed"
    if card.status == "rejected":
        return "rejected"
    return "open"


def story_end(watched: Sequence[int], outcomes: Mapping[int, Outcome]) -> tuple[EndEvent, int] | None:
    """The end event and the story that names it: the newest watched story that ended, when none of them is
    still open; None otherwise (nothing watched, nothing ended, or a story still waits)."""
    if not watched or any(outcomes.get(s, "open") == "open" for s in watched):
        return None
    newest = max(watched)
    return END_OF[outcomes[newest]], newest


def watched_after(waiting: Sequence[int], entries: Sequence[Mapping[str, object]], turn: int) -> list[int]:
    """The stories to read again at turn `turn`: those that waited at the last message, and those the last
    turn's tool chips drafted, showed or proposed on (`story_id`, `story_proposal`), oldest first."""
    shown: list[int] = []
    for entry in entries:
        if entry.get("kind") != "tool" or entry.get("turn") != turn - 1 or entry.get("error"):
            continue
        story = entry.get("story_id")
        proposal = entry.get("story_proposal")
        if isinstance(proposal, Mapping):
            story = proposal.get("story_id", story)
        if isinstance(story, int):
            shown.append(story)
    return sorted(set(waiting) | set(shown))
