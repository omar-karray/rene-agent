"""The shapes of what a story draft reads (S1 fills the code that builds them; review §8.1).

- `RequestForDraft` is the request as the store reads it: its needs with their vectors, the request centroid
  (`request.centroid`, migration 0014) to order them, the theme's problems, the backlog match, the ranking.
- `StoryInput` is what the draft step reads and the thread's state keeps (JSON, no vector): the needs shown,
  in order, numbered from 1, and the theme's problems, numbered from 1. It replaces v1's `StoryRequest`.
- `CitedNeed` is a need a story cites as its page shows it (« Pourquoi »): René's statement, the customer's
  quotes, the feedback's channel and the account it came from.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.vocabulary import Channel, Resolution, Segment
from app.stories.model import NeedRef


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DraftNeed(_Frozen):
    """One need a draft may read: René's statement, the customer's verbatim quotes, where it came from."""

    ref: NeedRef
    statement: str  # model text: delimited like customer text
    quotes: tuple[str, ...]  # verbatim, verified by the reading stage
    module: str | None = None
    channel: Channel
    segment: Segment | None = None  # None: the sender matched no account
    resolution: Resolution | None = None
    flagged: bool = False  # its feedback is `suspicious_instruction`: never shown, never cited


class NeedCandidate(_Frozen):
    """A need as the store reads it, with its vector for the ordering (not kept in the thread's state)."""

    need: DraftNeed
    vector: tuple[float, ...] | None = None  # None: not embedded yet (ordered last, by key)
    section_ids: tuple[int, ...] = ()  # the wiki sections its grounding cites


class BacklogLink(_Frozen):
    """The Plane work item a request matched: a story of it is drafted as its child (D5, decision 11)."""

    work_item_id: str
    ref: str  # « CAD-7 »


class RequestForDraft(_Frozen):
    request_id: int
    kind: Literal["feature", "bug"]
    title: str  # the shown title (`po_title` when the PO set one)
    description: str
    centroid: tuple[float, ...] | None = None
    needs: tuple[NeedCandidate, ...] = ()
    theme_id: int | None = None
    problems: tuple[str, ...] = ()  # the theme's `user_problems` (1 to 4), as stored
    sections: dict[int, str] = {}  # section id → heading, for the needs' cited sections
    backlog: BacklogLink | None = None
    ranking_run_id: int | None = None
    rank: int | None = None


class StoryInput(_Frozen):
    """What one draft reads, as the thread keeps it."""

    request_id: int
    title: str
    description: str
    needs: tuple[DraftNeed, ...] = Field(min_length=1)  # shown, in order: the model cites `index = n`
    problems: tuple[str, ...] = ()  # numbered from 1 in the prompt; the model names one or none
    headings: tuple[str, ...] = ()  # grounding's cited sections for `known_limit` / `defect` needs (trusted)
    theme_id: int | None = None
    backlog: BacklogLink | None = None
    ranking_run_id: int | None = None
    rank: int | None = None


class CitedNeed(_Frozen):
    """A need a story cites, read back for its page: the row's id, its words, where it came from."""

    need_id: int
    ref: NeedRef
    statement: str  # model text
    quotes: tuple[str, ...]  # the customer's, verbatim
    module: str | None = None
    channel: Channel
    account_id: str | None = None  # None: the sender matched no account
    account_name: str | None = None
    segment: Segment | None = None
