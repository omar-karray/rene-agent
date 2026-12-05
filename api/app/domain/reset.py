"""Reset analysis (TC.9, ADR-049): what a reset clears and what it keeps, by scope. Pure: no I/O.

The feedback dataset is René's fixed input; everything he derives from it is disposable, and is rebuilt as
often as needed while models and prompts are being tried. A reset puts the pipeline back before Analysis:

- scope `grouping` clears what René grouped and built: his Plane work items (the approved stories he pushed,
  `external_source = po-copilot`), the scores (his and the PO's overrides of them), the stories, the evidence,
  the requests, the feedback ↔ theme links and the themes. His readings of each feedback (kind, urgency,
  sentiment, quote, needs, flag) stay, and so do their vectors: the next Analysis groups them again with no
  reading call.
- scope `reading` also clears the readings and the vectors, so the next Analysis reads every feedback again
  (one model call each). The vectors go with the readings because a feedback's vector is made from its text
  **and** the need the reading found (`analyze.feedback_vectors`, ADR-032): a vector without its reading would
  be stale, and `embed_feedback` writes a new one next to each new reading anyway.

Always kept: the feedback rows, the accounts, the run history and its model calls, the chat threads.

Names here are what the console's dialog shows; `app/console_reset.py` maps each one to its rows. The order of
`CLEARED_ALWAYS` is the deletion order (rows that point at others first).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, get_args

from pydantic import BaseModel

Scope = Literal["grouping", "reading"]
SCOPES: tuple[Scope, ...] = get_args(Scope)

# Plane first: if it cannot be reached, the reset stops before the database is touched (a pass that left
# René's stories in the backlog would match its new requests to them).
CLEARED_ALWAYS = (
    "plane work items",
    "scores",
    "stories",
    "evidence",
    "requests",
    "theme links",
    "themes",
)
READING = ("readings", "embeddings")  # columns of the feedback rows, cleared by scope `reading` only
KEPT_ALWAYS = ("feedback", "accounts", "runs", "model calls", "chat threads")


@dataclass(frozen=True)
class ResetPlan:
    scope: Scope
    clears: tuple[str, ...]  # in deletion order
    keeps: tuple[str, ...]
    readings: bool  # the feedback rows' readings and vectors are cleared


def plan(scope: Scope) -> ResetPlan:
    if scope == "grouping":
        return ResetPlan(scope, CLEARED_ALWAYS, (*KEPT_ALWAYS, *READING), readings=False)
    if scope == "reading":
        return ResetPlan(scope, (*CLEARED_ALWAYS, *READING), KEPT_ALWAYS, readings=True)
    raise ValueError(f"unknown reset scope {scope!r}: expected one of {SCOPES}")


class Line(BaseModel):
    what: str
    count: int | None  # None: unknown (Plane could not be read)


class ResetPreview(BaseModel):
    """The confirmation dialog's content (`GET /console/reset`): nothing is changed to build it."""

    scope: Scope
    clears: list[Line]
    keeps: list[Line]
    next_analysis: str  # what the next Analysis will cost, in plain words
    plane_error: str | None = None  # why the Plane count is unknown; the reset itself would stop there


def preview(chosen: ResetPlan, counts: Mapping[str, int | None], plane_error: str | None) -> ResetPreview:
    """`counts` by name, as the store counted them; a name it left out has no row."""

    def line(what: str) -> Line:
        if what == "plane work items" and plane_error is not None:
            return Line(what=what, count=None)
        return Line(what=what, count=counts.get(what) or 0)

    if chosen.readings:
        reread = counts.get("feedback") or 0
        cost = f"The next Analysis reads all {reread} feedback again: one model call each, then groups them."
    else:
        cost = "The next Analysis groups the kept readings again: no reading call, only naming and writing."
    return ResetPreview(
        scope=chosen.scope,
        clears=[line(w) for w in chosen.clears],
        keeps=[line(w) for w in chosen.keeps],
        next_analysis=cost,
        plane_error=plane_error,
    )
