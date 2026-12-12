"""Holds what a tool call may use: the ports and this turn's facts (what the PO asks, what a write may name,
the focus, the activity mark).
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, tzinfo
from typing import TYPE_CHECKING

from app.activity.log import ActivityLog
from app.assistant.memory.focus import NO_FOCUS, Focus
from app.assistant.tools.ports import AssistantData, OnStep, Proposals, StoryDrafts

if TYPE_CHECKING:  # the bug sheet's port lives with its tool, which imports this module
    from app.assistant.tools.writes.bug_sheet import BugSheets

# The objects a write may name, by type: a request (a story, a proposal), a theme, a feedback (its needs).
Writable = Mapping[str, frozenset[int]]

CHANGE = "change"  # the intent reader's kind for « she asks to change something » (`assistant/intent.py`)


@dataclass(frozen=True)
class ToolEnv:
    """What a tool call may use: the readers, the stories, the proposals, and this turn's facts."""

    data: AssistantData
    drafts: StoryDrafts
    changes: Proposals | None = None  # None: René proposes no change (`ASSISTANT_WRITES` off)
    thread_id: str | None = None  # the conversation, set per turn: where a proposal is shown
    # What the PO's message of this turn asks, as the intent reader read it (ADR-106, ADR-112): its kind
    # (`what_if`, `docs`, `change`, `question`), read from her words alone, never from a tool's data (rule
    # 11). None: not read (inside a skill she started, the router off): the bound tools decide.
    intent: str | None = None
    # The request the PO's short « oui » asked a story for, René having offered one on the turn before
    # (recorded by code, `state.offered_draft`): a story for that request only, whatever key the model types.
    confirmed_story: int | None = None
    # The skill the PO started (`skills/`, a command or a button, never the model): its own proposal tools
    # are bound only inside it.
    skill: str | None = None
    proposed: bool = False  # a proposal already ran in this turn: one change at a time
    # What a write may name: named by the PO (her message, the screen's selection), in the conversation
    # before this turn, or shown by a tool before this turn read any customer text, so a quote cannot choose
    # the target (rule 11). By type: `request`, `theme`, `feedback` (a need is named by its feedback).
    writable: Writable = field(default_factory=dict)
    drafted: bool = False  # a draft_story already ran in this turn
    on_step: OnStep | None = None
    # What the PO and René are talking about when the call is made (`memory/focus.py`, ADR-061): a guard asks
    # `env.focus.holds(ref)`.
    focus: Focus = field(default_factory=Focus)
    # What happened (ADR-064): the feed `get_activity` reads (None: not available, a tool test), the PO's time
    # zone its times are shown in, and the last event the conversation had seen before this turn (« since my
    # last message »; None: a new conversation).
    activity: ActivityLog | None = None
    activity_zone: tzinfo = UTC
    activity_from: int | None = None
    # Rev 2 layer 4b (LB.2): a bug's sheet, drafted for the PO's card; None: not available (a tool test).
    bug_sheets: "BugSheets | None" = None

    @property
    def draftable(self) -> frozenset[int]:
        """The requests a story may be drafted for."""
        return self.writable.get("request", frozenset())

    @property
    def asks_change(self) -> bool:
        """Whether the PO asks for a change this turn (ADR-112): the intent reader read one, or her message
        was not read (inside a skill she started, the router off), and then the bound tools decide. Never a
        word list: what a write may name is bounded by provenance (`writable`), not by her wording."""
        return self.intent is None or self.intent == CHANGE

    def with_turn(
        self,
        *,
        writable: Mapping[str, Iterable[int]],
        drafted: bool,
        on_step: OnStep,
        focus: Focus = NO_FOCUS,  # the graph always passes the turn's; a tool test may leave it empty
        activity_from: int | None = None,
        intent: str | None = None,
        skill: str | None = None,
        proposed: bool = False,
        confirmed_story: int | None = None,
    ) -> "ToolEnv":
        """This environment with one turn's facts set."""
        return replace(
            self,
            intent=intent,
            confirmed_story=confirmed_story,
            skill=skill,
            proposed=proposed,
            writable={kind: frozenset(ids) for kind, ids in writable.items()},
            drafted=drafted,
            on_step=on_step,
            focus=focus,
            activity_from=activity_from,
        )
