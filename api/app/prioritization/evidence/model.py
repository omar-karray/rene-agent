"""A request as prioritization reads it (review D3, §7.3 « Read »): its needs are the unit, not whole
feedback.

A need carries René's statement, its verified quotes, its grounding verdict and the titles of the wiki
sections the verdict cites (our own documentation: trusted, rendered by code apart from the customer's words,
in a `<documentation>` block). Its feedback brings the account, segment, channel, sentiment and flags the
factors count (`NeedEvidence`). A need
whose feedback is flagged `suspicious_instruction` is kept for the PO's eyes, never scored and never shown to
a model (hard rule 11, signal #7).
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.prioritization.rules.factors import NeedEvidence


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RequestNeed(_Frozen):
    """One need behind a request: the factors' evidence and what the model may read of it."""

    evidence: (
        NeedEvidence  # need id, feedback id, account, segment, channel, kind, sentiment, flags, resolution
    )
    statement: str  # René's words (model text: delimited like customer text)
    quotes: tuple[str, ...]  # the customer's verbatim words, verified by the reading stage
    module: str | None = None
    cited_sections: tuple[str, ...] = ()  # titles of the wiki sections grounding cites (trusted)
    received_at: datetime | None = None  # its feedback's date: the trend the ceiling is proposed with


class RequestSource(_Frozen):
    """One request to prioritise, as the store reads it now."""

    request_id: int
    kind: Literal["feature", "bug"]
    title: str  # the shown title (`po_title` when the PO set one)
    description: str = ""
    theme_id: int | None = None
    theme_label: str | None = None  # the theme's shown label (`po_label` when the PO set one): the roll-up's
    backlog_ref: str | None = None  # the work item it matched (« CAD-7 »); None: new
    needs: tuple[RequestNeed, ...] = ()  # in need id order; flagged ones included (never scored)
    unattributed: tuple[int, ...] = ()  # feedback with no account: listed, not scored
    story_points: dict[int, int] = {}  # approved or pushed stories → their points (Effort, decision 17)
