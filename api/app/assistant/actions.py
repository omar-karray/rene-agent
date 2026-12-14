"""The actions René's router names (rev 2 L6.2, owner 2026-12-11): one closed list in product words, read
for a `change` only, and code's check of each against the objects the PO named. Pure: no I/O, no model.

The router (`intent.py`, prompt `read_intent.md` v9) says which action a change asks, so code can load the
skill that does it (`skills/switch.py`, each skill's `loads_on`) and, for an analysis, open the guided session
itself. The list is what code acts on, nothing more:

    analyse, reanalyse                      load « Analyser les retours »; code opens the session
    merge, move, delete_request, cleanup,   load « Organiser les demandes »
      create_theme, merge_theme,
      delete_theme
    rename, create_request, exclude,        base proposals (ADR-112): bound in every turn, load nothing
      include
    draft_story, edit_story,                load « Rédiger les stories » (rev 2 layer 4b); a « oui » to René's
      set_aside_story, delete_story         offer drafts by code (`graph/read_intent.py`); « laisser de
                                            côté » (ADR-127) was `reject_story` before read_intent v9
    unclear                                 any other change (a priority, a need placed or corrected, a bug's
                                            status), or one whose action cannot be told: loads nothing

**Code checks the read** (`fit_action`): an action is kept only when every object the PO named or pointed at
in the message is of a type it acts on, and the action has the objects it needs (`ACTION_OBJECTS`); else it is
`unclear`. « analyse REQ-12 » cannot be an analysis: René reads feedback, not requests.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal, get_args

IntentAction = Literal[
    "analyse",
    "reanalyse",
    "create_request",
    "exclude",
    "include",
    "merge",
    "move",
    "rename",
    "delete_request",
    "create_theme",
    "merge_theme",
    "delete_theme",
    "cleanup",
    "draft_story",
    "edit_story",
    "set_aside_story",
    "delete_story",
    "unclear",
]
INTENT_ACTIONS: tuple[IntentAction, ...] = get_args(IntentAction)
UNCLEAR: Final[IntentAction] = "unclear"
# The actions code hands to the guided analysis (`graph/read_intent.py`): « analyse FB-n » opens the session.
GUIDED_ACTIONS: frozenset[IntentAction] = frozenset({"analyse", "reanalyse"})
# The story skill's own (rev 2 layer 4b, `skills/story/SKILL.md`).
STORY_ACTIONS: frozenset[IntentAction] = frozenset(
    {"draft_story", "edit_story", "set_aside_story", "delete_story"}
)


@dataclass(frozen=True)
class Acts:
    """What an action acts on: the types its objects may be, and whether it needs one named."""

    on: frozenset[str]
    needs_one: bool = False


_FEEDBACK = frozenset({"feedback"})
_REQUESTS = frozenset({"request"})
_THEMES = frozenset({"theme"})
_BACKLOG = frozenset({"request", "theme"})
_STORIES = frozenset({"story"})

ACTION_OBJECTS: Final[Mapping[IntentAction, Acts]] = MappingProxyType(
    {
        "analyse": Acts(_FEEDBACK),  # « lance l'analyse »: nothing named, the session's queue
        "reanalyse": Acts(_FEEDBACK, needs_one=True),
        "create_request": Acts(frozenset({"feedback", "need"})),
        "exclude": Acts(_FEEDBACK, needs_one=True),
        "include": Acts(_FEEDBACK, needs_one=True),
        "merge": Acts(_REQUESTS, needs_one=True),  # the other one may be the subject
        "move": Acts(_BACKLOG, needs_one=True),
        "rename": Acts(_BACKLOG),
        "delete_request": Acts(_REQUESTS, needs_one=True),
        "create_theme": Acts(_REQUESTS),
        "merge_theme": Acts(_THEMES, needs_one=True),
        "delete_theme": Acts(_THEMES, needs_one=True),
        "cleanup": Acts(_BACKLOG),  # « fais le ménage »: the whole backlog, or one theme
        "draft_story": Acts(_REQUESTS),
        "edit_story": Acts(_STORIES),
        "set_aside_story": Acts(_STORIES),
        "delete_story": Acts(_STORIES),
    }
)


def fit_action(action: IntentAction, named: Collection[str]) -> IntentAction:
    """The action as code keeps it: itself when the objects the PO named fit it (their types, the one it
    needs), else `unclear`."""
    acts = ACTION_OBJECTS.get(action)
    if acts is None:
        return UNCLEAR
    types = frozenset(named)
    if not types <= acts.on or (acts.needs_one and not types):
        return UNCLEAR
    return action
