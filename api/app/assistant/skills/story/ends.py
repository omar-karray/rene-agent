"""When « Rédiger les stories » ends by itself (rev 2 layer 4b, map §1.3 and §5.1 F): the story it worked on,
or the bug's sheet (ADR-123), was sent to Plane, set aside or deleted. Pure: the caller reads where each one
stands (`graph/story_turn.py`).

The PO decides a story or a sheet on its card, outside René's turn (its own routes; the send stays their
click, hard rule 4), so code sees the outcome at their next message: the stories and sheets the conversation
watched (those that waited for the PO at the last message, and those the last turn drafted or showed) are
read again, and the skill ends when one of them reached an end and none of them still waits (« une autre »,
« régénère »: one still waits, the skill stays). The newest ended row names the end: a sheet is a row of the
story table (one id space), and it ends on its own events (`bug_*`), so the exit line says « la fiche du
bug », never « la story ».
"""

from collections.abc import Collection, Iterator, Mapping, Sequence
from typing import Literal, Protocol

from app.assistant.skills.model import EndEvent

# Where a watched story stands: still to decide (`open`: waiting, being written, or approved with its send to
# retry), or one of the three ends.
# `set_aside`: « Laisser de côté » (ADR-127, 0038; `rejected` before, still read as it). Its ends are the ones
# the skill's file declares (`ends_on`, SKILL.md v4): `story_set_aside`, `bug_set_aside`.
Outcome = Literal["open", "pushed", "set_aside", "deleted"]
END_OF: Mapping[Outcome, EndEvent] = {
    "pushed": "story_pushed",
    "set_aside": "story_set_aside",
    "deleted": "story_deleted",
}
SHEET_END_OF: Mapping[Outcome, EndEvent] = {
    "pushed": "bug_pushed",
    "set_aside": "bug_set_aside",
    "deleted": "bug_deleted",
}


class Decided(Protocol):
    """A story's card or a sheet's (`tools.ports.StoryCard`, `writes.bug_sheet.BugSheetCard`), as an end
    reads it: both share the story's statuses."""

    @property
    def status(self) -> str: ...


def outcome_of(card: Decided | None) -> Outcome:
    """A watched story's or sheet's outcome from its card: None is one the PO deleted (it was watched, so it
    existed); sent, set aside; anything else is still open."""
    if card is None:
        return "deleted"
    if card.status == "pushed":
        return "pushed"
    if card.status in ("set_aside", "rejected"):  # `rejected`: a row no migration reached (0038)
        return "set_aside"
    return "open"


def story_end(
    watched: Sequence[int], outcomes: Mapping[int, Outcome], sheets: Collection[int] = frozenset()
) -> tuple[EndEvent, int] | None:
    """The end event and the row that names it: the newest watched story or sheet (`sheets`: the watched ids
    that are sheets) that ended, when none of them is still open; None otherwise (nothing watched, nothing
    ended, or one still waits)."""
    if not watched or any(outcomes.get(s, "open") == "open" for s in watched):
        return None
    newest = max(watched)
    ends = SHEET_END_OF if newest in sheets else END_OF
    return ends[outcomes[newest]], newest


def watched_after(waiting: Sequence[int], entries: Sequence[Mapping[str, object]], turn: int) -> list[int]:
    """The stories to read again at turn `turn`: those that waited at the last message, and those the last
    turn's tool chips drafted, showed or proposed on (`story_id`, `story_proposal`), oldest first."""
    shown: list[int] = []
    for entry in _last_turn_chips(entries, turn):
        story = entry.get("story_id")
        proposal = entry.get("story_proposal")
        if isinstance(proposal, Mapping):
            story = proposal.get("story_id", story)
        if isinstance(story, int):
            shown.append(story)
    return sorted(set(waiting) | set(shown))


def sheets_watched_after(
    waiting: Sequence[int], entries: Sequence[Mapping[str, object]], turn: int
) -> list[int]:
    """The bugs' sheets to read again at turn `turn`: those that waited at the last message, and those the
    last turn's `draft_bug_sheet` chips showed (`bug_sheet_id`), oldest first."""
    shown = {
        sheet for e in _last_turn_chips(entries, turn) if isinstance(sheet := e.get("bug_sheet_id"), int)
    }
    return sorted(set(waiting) | shown)


def _last_turn_chips(entries: Sequence[Mapping[str, object]], turn: int) -> Iterator[Mapping[str, object]]:
    """The tool chips of the turn before `turn` that did not fail."""
    for entry in entries:
        if entry.get("kind") == "tool" and entry.get("turn") == turn - 1 and not entry.get("error"):
            yield entry
