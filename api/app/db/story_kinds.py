"""Which rows of the `story` table a reader means: the PO's stories, or the bugs' sheets (0029, ADR-123).

A bug's sheet is a row of the story table of kind `bug`: it shares the story's statuses, guards and soft
delete, but it is never one of « the PO's stories ». So every reader that lists, counts or resolves stories
keeps `STORIES`, and the sheet's own store keeps `SHEETS`. The readers that mean every row say so where they
read: a request held by a live sheet as by a live story (`changes/store.py`, the `live_has_request` CHECK),
and the console's reset, which clears both.
"""

from app.db.models import Story, StoryKind

STORIES = Story.kind == StoryKind.STORY
SHEETS = Story.kind == StoryKind.BUG
