"""Writes each turn's activity digest (ADR-064): what happened since the PO's last message.

Each conversation remembers the last activity event it has seen (`activity_mark`, in its checkpoint). Each
turn reads the events after it, leaves out those of this very conversation, reads the rows of the runs they
name, writes at most five French lines (`domain.activity.digest`), then moves the mark. The lines reach the
model as the `<activite>` block, trusted data written by code beside the screen and the focus. A new
conversation starts at the newest event: no digest of the whole history. A feed that cannot be read never
fails the turn.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from app.activity.log import ActivityLog
from app.assistant.refs import KEYED, Refs
from app.assistant.tools.result import merge_refs
from app.domain.activity import (
    DIGEST_LINES,
    RUN_EVENTS,
    Event,
    RunReport,
    digest,
)
from app.domain.keys import find_keys

log = logging.getLogger(__name__)


DIGEST_EVENTS = 200  # the newest events after the mark a digest reads; older ones count in « et N autres »


EMPTY = "(aucun)"  # no feed in this context (a test without one)
# The two blocks with no line point at `get_activity` only for a question about what happened: a bare
# pointer on every first message sends models to `get_activity` before an unrelated question (ADR-075).
NEW_THREAD = (
    "(début de la conversation : rien à signaler ici ; get_activity seulement si la PO demande l'activité de "
    "René, un traitement ou une période)"
)
NOTHING = (
    "(rien de nouveau depuis le dernier message de la PO ; si elle demande une autre période ou le dernier "
    "traitement d'un genre : get_activity)"
)
UNREADABLE = "(activité illisible pour le moment)"
HEADER = "depuis le dernier message de la PO :"


async def runs_named(activity: ActivityLog, events: Sequence[Event]) -> dict[int, RunReport]:
    """The rows of the runs the events name (none: no query)."""
    ids = {e.run_id for e in events if e.type in RUN_EVENTS and e.run_id is not None}
    return await activity.runs(ids) if ids else {}


# ── The digest ──────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Awareness:
    """What `prepare` learns about the activity: the block, what it names, and where the conversation is."""

    block: str  # the `<activite>` block's text
    refs: Refs  # the objects its lines name by key: an answer may cite them
    mark: int | None  # the newest event the conversation has now seen; None: no feed
    since: int | None  # the mark before this turn (`get_activity`'s « last_message »); None: a new one


def keys_named(text: str) -> Refs:
    """The citable objects a text names by key, a run's key included (ADR-072)."""
    parts: list[Refs] = [{k.type: [k.id]} for _, _, k in find_keys(text) if k.type in KEYED]
    return merge_refs(*parts)  # KEYED ⊂ KeyType: a citable key's type is a RefType


def block_of(lines: Sequence[str]) -> str:
    """The `<activite>` block for the digest's lines, or `NOTHING` when there is none."""
    return "\n".join([HEADER, *(f"- {line}" for line in lines)]) if lines else NOTHING


async def catch_up(
    activity: ActivityLog | None, mark: int | None, thread_id: str | None, *, new_thread: bool
) -> Awareness:
    """The turn's digest and the conversation's new mark. A feed that cannot be read never fails the turn:
    the block says so and the mark stays, so the next turn tells what this one could not."""
    if activity is None:
        return Awareness(EMPTY, {}, mark, mark)
    try:
        if new_thread or mark is None:
            return Awareness(NEW_THREAD, {}, await activity.latest_id(), None)
        events = await activity.after(mark, DIGEST_EVENTS)
        told = [e for e in events if thread_id is None or e.thread_id != thread_id]
        runs = await runs_named(activity, told)
    except Exception as e:  # the database is down: the chat still answers
        log.warning("assistant: activity digest skipped (%s: %s)", type(e).__name__, e)
        return Awareness(UNREADABLE, {}, mark, mark)
    newest = events[0].id if events else mark
    block = block_of(digest(told, runs, DIGEST_LINES))
    return Awareness(block, keys_named(block), newest, mark)
