"""Who wrote a story's title (lead's note, 2026-12-14; `app/changes/written_by.py` is the model for requests,
themes and needs). A story has no change log: the PO's edit at the review (`edit_story`) replaces its whole
text, and its trace is the activity feed's `story.edited`. That event now says which parts the edit changed
(`data.fields`, `edited_fields`): « title », « description » (the persona, the sentence, the lists),
« criteria », or « points » when the PO set points other than the stored ones (ADR-127: René's estimate stays
beside them, `story.estimate`).

`title_by` is « po » while the title shown is one the PO edited after the run that drafted the current text
(a new draft writes René's title again); None otherwise: René's words. One `EXISTS` per story, read in the
statement that already reads the story (the list, the detail), never per row in Python.
"""

from collections.abc import Sequence
from typing import Literal

from sqlalchemy import ColumnElement, SQLColumnExpression, cast, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import JSONB

from app.db.models import ActivityEvent, ActivityType, Run
from app.domain.vocabulary import WrittenBy
from app.stories.model import UserStory

StoryField = Literal["title", "description", "criteria", "points"]

# The parts of a story the PO's edit can change, in the order the event lists them; each part's fields.
PARTS: Sequence[tuple[StoryField, tuple[str, ...]]] = (
    ("title", ("title",)),
    (
        "description",
        ("persona_id", "as_a", "i_want", "so_that", "out_of_scope", "dependencies", "open_questions"),
    ),
    ("criteria", ("acceptance_criteria",)),
)


def edited_fields(
    before: UserStory, after: UserStory, points_before: int | None = None, points: int | None = None
) -> list[StoryField]:
    """The parts the edit changed, in their fixed order, « points » last when the PO's `points` (None: not
    given) differ from the stored ones; [] when the PO saved the same story."""
    parts: list[StoryField] = [
        part for part, names in PARTS if any(getattr(before, n) != getattr(after, n) for n in names)
    ]
    return [*parts, "points"] if points is not None and points != points_before else parts


def title_by(edited_by_po: bool) -> WrittenBy | None:
    """The PO's title while their edit stands; René's draft otherwise (None, as the analysis's own words)."""
    return "po" if edited_by_po else None


def title_by_po(
    story_id: SQLColumnExpression[int], drafted_run_id: SQLColumnExpression[int | None] | None
) -> ColumnElement[bool]:
    """True when a `story.edited` of this story changed its title after the run that drafted the text shown
    (at any time, for a story with no drafting run: `drafted_run_id` None, or NULL in the row)."""
    edit = ActivityEvent
    since = []
    if drafted_run_id is not None:
        drafted = select(Run.started_at).where(Run.id == drafted_run_id).scalar_subquery()
        since.append(or_(drafted_run_id.is_(None), edit.at > drafted))
    return exists().where(
        edit.type == ActivityType.STORY_EDITED,
        edit.refs.op("@>")(func.jsonb_build_array(func.concat("US-", story_id))),
        edit.data["fields"].op("@>")(cast(literal('["title"]'), JSONB)),
        *since,
    )
