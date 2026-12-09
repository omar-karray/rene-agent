"""Which unread feedback a reading run reads, and the context a comment needs. Pure.

- A run reads every unread feedback by default. The lead's live checks read a **sample**: given ids (`--ids`),
  and/or a stratified sample of `limit` items (`stratified`): channels interleaved in a seeded order, each
  step taking the next item of the channel with the smallest share already taken, so any `limit` holds every
  channel in proportion and a smaller sample is a prefix of a larger one (runs compare). Fixed seed: the same
  data gives the same sample.
- A Plane comment often names no subject of its own (« Pareil chez nous ») : its subject is the work item it
  sits under. `with_parent_titles` gives each comment the title of that work item, found by its comment id in
  the backlog (`BacklogItem.comment_ids`); the reading shows it as delimited context, never as the customer's
  words (a quote from it is refused).
"""

import random
from collections import Counter
from collections.abc import Collection, Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from app.analysis.requests.match import BacklogItem
from app.domain.vocabulary import Channel

SAMPLE_SEED = 20261203  # the scenario seed, as the reading eval's (`evals/run.py`)


@dataclass(frozen=True)
class UnreadFeedback:
    """A feedback as the reading reads it: its text as ingest stored it, and a comment's parent title."""

    id: int
    channel: Channel
    text: str  # `feedback.raw_text`: subject or ticket title, blank line, body
    source_ref: str = ""  # the channel's own id: a Plane comment's id for a comment
    parent_title: str | None = None  # a comment's work item title, when the backlog could be read


class Sampled(Protocol):
    """What a sample is drawn from: a feedback by its id and channel (the reading's and the grounding's)."""

    @property
    def id(self) -> int: ...

    @property
    def channel(self) -> Channel: ...


@dataclass(frozen=True)
class Selection:
    """What a run reads: everything unread (the default), given ids, a stratified sample, or both."""

    ids: tuple[int, ...] = ()  # only these feedback
    limit: int | None = None  # at most this many, stratified by channel
    again: bool = False  # read the given ids even if already read (their needs are replaced); ids only

    def __post_init__(self) -> None:
        if self.again and not self.ids:
            raise ValueError("reading again needs the feedback ids to read")
        if self.limit is not None and self.limit < 1:
            raise ValueError("limit must be at least 1")


def stratified[Item: Sampled](items: Sequence[Item], limit: int, seed: int = SAMPLE_SEED) -> list[Item]:
    """`limit` items, channels interleaved in proportion (see the module's note); in id order within a
    channel after a seeded shuffle."""
    rng = random.Random(seed)
    queues: dict[str, list[Item]] = {}
    for item in sorted(items, key=lambda i: i.id):
        queues.setdefault(item.channel, []).append(item)
    for channel in sorted(queues):
        rng.shuffle(queues[channel])
    sizes = {c: len(q) for c, q in queues.items()}
    taken = Counter[str]()
    picked: list[Item] = []
    while len(picked) < min(limit, len(items)):
        channel = min((c for c in queues if taken[c] < sizes[c]), key=lambda c: (taken[c] / sizes[c], c))
        picked.append(queues[channel][taken[channel]])
        taken[channel] += 1
    return picked


def selected[Item: Sampled](items: Sequence[Item], selection: Selection) -> list[Item]:
    """The items of `items` the selection keeps, in `items`' order."""
    kept = [i for i in items if not selection.ids or i.id in set(selection.ids)]
    if selection.limit is None:
        return kept
    sample = {i.id for i in stratified(kept, selection.limit)}
    return [i for i in kept if i.id in sample]


def needs_parent_titles(items: Collection[UnreadFeedback]) -> bool:
    return any(i.channel == "comment" for i in items)


def with_parent_titles(
    items: Sequence[UnreadFeedback], backlog: Sequence[BacklogItem]
) -> list[UnreadFeedback]:
    """Each comment with the title of the work item it sits under, when the backlog holds its comment id."""
    title_of = {comment: item.title for item in backlog for comment in item.comment_ids}
    return [
        replace(i, parent_title=title_of.get(i.source_ref)) if i.channel == "comment" else i for i in items
    ]
