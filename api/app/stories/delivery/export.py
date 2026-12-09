"""The Markdown copy of a pushed story in storage, `exports/stories/story-<id>.md` (S2, v1's export kept):
best effort, a storage failure never undoes a push."""

from typing import Protocol

from app.stories.delivery.render import to_markdown
from app.stories.estimation.scale import Estimate
from app.stories.model import UserStory

EXPORT_PREFIX = "exports/stories"


class ExportSink(Protocol):
    async def put_best_effort(self, key: str, data: bytes, content_type: str = ...) -> bool: ...


async def export_story(
    exports: ExportSink, story_id: int, story: UserStory, estimate: Estimate | None, plane_ref: str | None
) -> str | None:
    """The key written, or None when storage refused it. The Plane reference closes the copy."""
    key = f"{EXPORT_PREFIX}/story-{story_id}.md"
    footer = f"\nPlane : {plane_ref or ''}\n"
    data = (to_markdown(story, estimate) + footer).encode()
    return key if await exports.put_best_effort(key, data, "text/markdown; charset=utf-8") else None
