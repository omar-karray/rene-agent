"""What the open chat hears of the PO's own actions elsewhere (rev 2 layer 2, L7.2, ADR-115 (6)): the events
the activity stream turns into René's « after » line, outside a turn.

The feed is the one source (ADR-117 (4)): each event is written by the server in the fact's own transaction
(a push from the Stories page, a rename on a page, a card decided on the Flux panel), never reported by the
web, which could lose or forge it. Pure: no I/O. `heard_of` keeps an event when:

- it is one of `HEARD_TYPES`, done by the person whose chat listens (`username`), by their hand (`po`) or
  through René's card they accepted (`rene`); a run's or the system's are not theirs (a batch's drafts, the
  backlog's diffs: the run-end notices and the next turn's catch-up tell those);
- it happened outside this conversation (`thread_id`): what the conversation did, it said already;
- it tells something on its own: a card applied is told by its `change.applied`, so `proposal.decided` is
  heard only ignored or stale (a card done « déjà fait par vous » is told by the page's change); a story's
  approval by its send (`story.pushed` or `story.push_failed`, which always follows it).

`Heard` carries keys, codes and outcomes only, never a title or customer text (rule 11): the web writes the
line from them, in French or English (`web/lib/i18n/`), the model never sees it. A reload of the conversation
reads them again on this same rule, at their place between the messages (`assistant/after_lines.py`); René's
next turn reads the same events as notes (`assistant/memory/activity.py`).
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain.activity import Event
from app.domain.vocabulary import ActivityType

HEARD_TYPES: tuple[ActivityType, ...] = (
    "change.applied",
    "change.undone",
    "proposal.decided",
    "story.drafted",
    "story.rejected",
    "story.pushed",
    "story.push_failed",
    "story.edited",
    "story.deleted",
    "story.restored",
)
TOLD_DECISIONS = frozenset({"rejected", "stale"})  # `proposal.decided` outcomes no other event tells


class Heard(BaseModel):
    """One event as the chat's « after » line needs it."""

    id: int  # the event's: the stream's `Last-Event-ID`
    type: ActivityType
    refs: list[str]  # the typed keys it names (« US-7 », « REQ-34 »)
    operation: str | None = None  # a change's or a card's operation (`rename`, `place`, …)
    status: str | None = None  # a card's outcome (`rejected`, `stale`)
    proposed: bool = False  # a change René proposed and the PO accepted
    plane_ref: str | None = None  # a sent story's work item (« CAD-12 »)
    # Rev 2 layer 4b: a bug's sheet tells the story events with `data.kind = bug`, its request as its key;
    # its send keeps the priority it went with (S1 → urgent …), for the line « … (priorité urgente) ».
    kind: Literal["story", "bug"] = "story"
    priority: str | None = None
    # rev 2 layer 4b: a change's keys, counts, choice and priority codes (`changes.service.told_detail`), for
    # its « C'est fait : … » line; None for an event that kept none
    detail: dict[str, Any] | None = Field(default=None, exclude_if=lambda d: d is None)
    at: datetime


def heard_of(event: Event, username: str, thread_id: str | None) -> Heard | None:
    """The event as the listening chat's « after » line, or None when it is not one (module note)."""
    if event.type not in HEARD_TYPES or event.username != username or event.actor not in ("po", "rene"):
        return None
    if thread_id is not None and event.thread_id == thread_id:
        return None
    status = event.data.get("status")
    if event.type == "proposal.decided" and status not in TOLD_DECISIONS:
        return None
    operation = event.data.get("operation")
    plane_ref = event.data.get("plane_ref")
    priority = event.data.get("priority")
    return Heard(
        id=event.id,
        type=event.type,
        refs=list(event.refs),
        operation=str(operation) if operation is not None else None,
        status=str(status) if status is not None else None,
        proposed=event.type == "change.applied" and "proposal_id" in event.data,
        plane_ref=str(plane_ref) if plane_ref else None,
        kind="bug" if event.data.get("kind") == "bug" else "story",
        priority=str(priority) if priority else None,
        detail=detail if isinstance(detail := event.data.get("detail"), dict) else None,
        at=event.at,
    )
