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

One more, the S1 alarm (rev 2 layer 4b, plan LB.5): an analysis run, or a guided step, that made a bug S1
tells it with its end (`run.finished`'s `alarms`, `runtime/outcome.s1_alarms`). It is heard by the person who
ran it, a run's though it is, and in the conversation that drove the step too: nothing there said it. A run's
end with no alarm stays the chat's notice (`activity/routes.notice_of`), never an « after » line.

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
    "run.finished",  # its S1 alarms only
    "change.applied",
    "change.undone",
    "proposal.decided",
    "story.drafted",
    "story.rejected",  # an old row's (before 0038): heard as it was told then
    "story.set_aside",  # ADR-127: « Laisser de côté », and « Reprendre »
    "story.taken_back",
    "story.pushed",
    "story.push_failed",
    "story.edited",
    "story.deleted",
    "story.restored",
)
TOLD_DECISIONS = frozenset({"rejected", "stale"})  # `proposal.decided` outcomes no other event tells


class S1Alarm(BaseModel):
    """A bug request a run made S1, and the report that tipped it, by key (« REQ-34 », « FB-29 »)."""

    request: str
    feedback: str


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
    # the layer 4b join: the card a change or a decision answered, so the chat does not repeat what the
    # card in its thread already says (`web/lib/chat-view.ts` `unheard`)
    proposal_id: int | None = Field(default=None, exclude_if=lambda p: p is None)
    # rev 2 layer 4b (LB.5): a run's end, the bug requests it made S1 (« Attention : FB-n signale … »)
    alarms: list[S1Alarm] = Field(default_factory=list, exclude_if=lambda a: not a)
    # ADR-127: a story's edit, the parts the PO changed (`stories.written_by.edited_fields`), for the line
    # « Noté : vous avez changé le titre de US-32. »
    fields: list[str] = Field(default_factory=list, exclude_if=lambda f: not f)
    # ADR-127: a story drafted again (a regenerate), « J'ai réécrit US-32 … »
    again: bool = Field(default=False, exclude_if=lambda a: not a)
    at: datetime


def alarms_of(event: Event) -> list[S1Alarm]:
    """A run end's S1 alarms, each kept only when both its keys are text; none for any other event."""
    raw = event.data.get("alarms") if event.type == "run.finished" else None
    if not isinstance(raw, list):
        return []
    return [
        S1Alarm(request=a["request"], feedback=a["feedback"])
        for a in raw
        if isinstance(a, dict) and isinstance(a.get("request"), str) and isinstance(a.get("feedback"), str)
    ]


def heard_of(event: Event, username: str, thread_id: str | None) -> Heard | None:
    """The event as the listening chat's « after » line, or None when it is not one (module note)."""
    if event.type == "run.finished":  # a run's end is heard for its S1 alarms only, by whoever ran it
        alarms = alarms_of(event)
        if not alarms or event.username != username:
            return None
        refs = [a.request for a in alarms]
        return Heard(id=event.id, type=event.type, refs=refs, kind="bug", alarms=alarms, at=event.at)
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
    proposal = event.data.get("proposal_id")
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
        proposal_id=proposal if isinstance(proposal, int) and not isinstance(proposal, bool) else None,
        fields=fields_of(event),
        again=event.type == "story.drafted" and event.data.get("again") is True,
        at=event.at,
    )


def fields_of(event: Event) -> list[str]:
    """A story edit's changed parts (codes: `title`, `description`, `criteria`, `points`), each kept only when
    it is text; none for any other event."""
    raw = event.data.get("fields") if event.type == "story.edited" else None
    return [f for f in raw if isinstance(f, str)] if isinstance(raw, list) else []


# ── What every open page refreshes on (owner, 2026-12-14: « the sync … needs to be perfect ») ─────────

# The facts whose rows the screens show: a change applied or undone, a story's row coming, going or changing.
CHANGED_TYPES: frozenset[ActivityType] = frozenset(
    {
        "change.applied",
        "change.undone",
        "story.drafted",
        "story.edited",
        "story.deleted",
        "story.restored",
        "story.set_aside",
        "story.taken_back",
        "story.pushed",
    }
)


class Changed(BaseModel):
    """A change the page refreshes on, whoever made it (the PO, René's card or his guided step, a run's
    writes, another person): keys and the operation only, never words (rule 11). The page's stream sends it
    for every such event its « after » line does not already carry."""

    id: int
    type: ActivityType
    actor: str
    operation: str | None = None
    refs: list[str]


def changed_of(event: Event) -> Changed | None:
    """The event as a page's refresh, or None when no screen's rows follow it."""
    if event.type not in CHANGED_TYPES:
        return None
    operation = event.data.get("operation")
    return Changed(
        id=event.id,
        type=event.type,
        actor=str(event.actor),
        operation=str(operation) if operation is not None else None,
        refs=list(event.refs),
    )
