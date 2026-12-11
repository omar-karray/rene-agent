"""René's « after » lines kept in the conversation (rev 2 layer 2, L7.2; owner's decision of 2026-12-11).

The open chat hears the PO's own actions elsewhere live (`GET /activity/stream?thread=`, `activity/heard.py`);
a reload must show the same lines at their place. The thread's checkpoint does not store them: the feed is the
one record (ADR-117 (4)) and the web never writes one back. So reading a thread
(`GET /assistant/threads/{id}`) reads them again from the feed, on the stream's own rule (`heard_of`: the
same person, outside this conversation, the same kinds), since the conversation was created, and lays them
between the messages:

- each line goes after the turn running or last ended when it happened (a turn starts at its message's `at`),
  as the live chat shows it once René's turn is over; before the first message when it came earlier;
- an entry `{kind: "after", turn, at, heard}`: `turn` is the turn it follows (0: none), `heard` the stream's
  own `Heard`, so the web writes the line with the same code, in French or English, and drops a live line it
  already shows (the same event id).

Only René's window hears the PO: a console conversation (the bench) gets none. The lines are a courtesy of
the reload: when the feed cannot be read, the thread is served without them.
"""

import logging
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from app.activity.heard import HEARD_TYPES, Heard, heard_of
from app.activity.log import ActivityLog, ActivityQuery
from app.assistant.threads import ThreadSummary

log = logging.getLogger(__name__)

HISTORY_HEARD_MAX = 200  # the newest lines a reload shows: a long-lived conversation keeps its recent ones


async def heard_since(activity: ActivityLog, owner: str, thread_id: str, since: datetime) -> list[Heard]:
    """What the stream would have told this conversation since `since`, oldest first."""
    window = ActivityQuery(since=since, usernames=(owner,), types=HEARD_TYPES, limit=HISTORY_HEARD_MAX)
    found = await activity.query(window)  # newest first
    return [told for event in reversed(found) if (told := heard_of(event, owner, thread_id)) is not None]


def _start(entry: dict[str, Any]) -> datetime | None:
    """When a turn started: its message's time; None for any other entry, or a message without one."""
    at = entry.get("at")
    if entry.get("kind") != "user" or not isinstance(at, str):
        return None
    try:
        return datetime.fromisoformat(at)
    except ValueError:
        return None


def interleave(entries: Sequence[dict[str, Any]], heard: Sequence[Heard]) -> list[dict[str, Any]]:
    """The entries with each heard line after the turn it happened in or after (module note). Pure."""
    starts = [(turn_start, entry["turn"]) for entry in entries if (turn_start := _start(entry)) is not None]

    def follows(told: Heard) -> int:
        """The turn whose message is the last one sent before the line happened; 0: none."""
        return max((turn for start, turn in starts if start <= told.at), default=0)

    waiting = [
        {
            "kind": "after",
            "turn": follows(told),
            "at": told.at.isoformat(),
            "heard": told.model_dump(mode="json"),
        }
        for told in heard
    ]
    out: list[dict[str, Any]] = []
    for entry in entries:
        if _start(entry) is not None:  # a turn starts: the lines of the turns before it go first
            out += [line for line in waiting if line["turn"] < entry["turn"]]
            waiting = [line for line in waiting if line["turn"] >= entry["turn"]]
        out.append(entry)
    return out + waiting


async def with_after_lines(
    entries: list[dict[str, Any]],
    *,
    activity: ActivityLog,
    thread: ThreadSummary | None,
    owner: str,
) -> list[dict[str, Any]]:
    """The thread's entries as a reload shows them: René's « after » lines at their place (module note)."""
    if not entries or thread is None or thread.origin == "console":
        return entries
    try:
        heard = await heard_since(activity, owner, thread.id, thread.created_at)
    except Exception:  # the feed is a courtesy here: the conversation itself still reads
        log.warning("after lines of %s not read", thread.id, exc_info=True)
        return entries
    return interleave(entries, heard)
