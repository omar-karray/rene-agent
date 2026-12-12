"""A draft runs in a fresh context (its own root graph, never a subgraph of the caller's run), carrying only
who asked and the conversation it was asked in (rev 2 layer 4b): the draft René writes in a chat turn is
recorded in that conversation, so its own « after » lines leave it out."""

import asyncio
from typing import cast

from app.activity.scope import act_as, acting_user, current_run, current_thread, enter_run, enter_thread
from app.stories.inflight import InFlight
from app.stories.views import StoryOutcome


def test_a_draft_carries_the_acting_user_and_the_conversation_never_the_run() -> None:
    seen: dict[str, object] = {}

    async def start() -> StoryOutcome:
        seen.update(user=acting_user(), thread=current_thread(), run=current_run())
        return cast(StoryOutcome, None)

    async def chat_turn() -> None:
        act_as("po")
        enter_thread("thread-1")
        enter_run(42)
        await InFlight().draft_once(12, start)

    asyncio.run(chat_turn())
    assert seen == {"user": "po", "thread": "thread-1", "run": None}


def test_a_draft_asked_outside_a_conversation_belongs_to_none() -> None:
    seen: dict[str, object] = {}

    async def start() -> StoryOutcome:
        seen["thread"] = current_thread()
        return cast(StoryOutcome, None)

    asyncio.run(InFlight().draft_once(12, start))
    assert seen == {"thread": None}
