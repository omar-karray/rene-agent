"""Reset analysis (TC.9, ADR-049): what a reset clears and what it keeps, by scope. Pure: no I/O.

The feedback dataset is René's fixed input; everything he derives from it is disposable, and is rebuilt as
often as needed while models and prompts are being tried. A reset puts the pipeline back before Analysis:

- scope `grouping` clears what René grouped and built: his Plane work items (the approved stories he pushed,
  `external_source = po-copilot`), the scores (his and the PO's overrides of them), the stories, the evidence,
  the needs' links to requests (`feedback_need.request_id` set back to NULL: every need is open again), the
  requests, the feedback ↔ theme links and the themes. His readings of each feedback (kind, urgency,
  sentiment, quote, needs, flag) stay, and so do their vectors and each need's grounding (`resolution`,
  `grounding`: what the documentation says of a need is a reading-side fact, ADR-059): the next Analysis
  groups them again with no reading and no grounding call.
- scope `reading` also clears the readings: the needs found in each feedback (`feedback_need` rows, with their
  vectors and their grounding), the feedback columns the reading wrote, and the feedback vectors, so the next
  Analysis reads every feedback again (one model call each) and grounds every need again. The vectors go with
  the readings because a vector is made from what the reading found (a need's statement and quotes, ADR-057;
  before v2 the feedback's need, ADR-032): a vector without its reading would be stale.

Always kept: the feedback rows, the accounts, the run history and its model calls, the chat threads.

**What the PO shaped is kept too (ADR-065)**, at either scope, unless the reset forgets their decisions (the
dialog's checkbox, off by default): the themes and requests they shaped keep their ids, texts and needs, a
theme its requests, a need they set aside (« Sans suite » or « Plus tard ») stays aside, a reading they
corrected and a feedback holding a kept need keep their reading, and a feedback « hors analyse » stays out.
Forgetting clears those six facts (`PO_DECISIONS`) first, then the reset clears everything, as before.
Which rows that is, in SQL: `app/changes/keep.py`.

Names here are what the console's dialog shows; `app/console/reset.py` maps each one to its rows. The order of
`CLEARED_ALWAYS` is the deletion order (rows that point at others first); the PO's facts, when forgotten, are
cleared before anything else.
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
    "need links",  # `feedback_need.request_id`, set back to NULL: the needs stay, open again
    "requests",
    "theme links",
    "themes",
)
# Cleared by scope `reading` only: the needs (rows), then the columns of the feedback rows.
READING = ("needs", "readings", "embeddings")
KEPT_ALWAYS = ("feedback", "accounts", "runs", "model calls", "chat threads")
# What the PO shaped (ADR-065): kept by default, its rows with it; cleared (the facts first) when the reset
# forgets their decisions.
PO_DECISIONS = (
    "PO-kept themes",
    "PO-kept requests",
    "not-a-request needs",
    "later needs",
    "frozen readings",
    "out-of-analysis feedback",
)


@dataclass(frozen=True)
class ResetPlan:
    scope: Scope
    clears: tuple[str, ...]  # in deletion order
    keeps: tuple[str, ...]
    readings: bool  # the needs, and the feedback rows' readings and vectors, are cleared
    forget_po: bool = False  # the PO's decisions are cleared too: nothing they shaped is kept


def plan(scope: Scope, *, forget_po: bool = False) -> ResetPlan:
    if scope not in SCOPES:
        raise ValueError(f"unknown reset scope {scope!r}: expected one of {SCOPES}")
    readings = scope == "reading"
    clears = (*CLEARED_ALWAYS, *READING) if readings else CLEARED_ALWAYS
    keeps = KEPT_ALWAYS if readings else (*KEPT_ALWAYS, *READING)
    if forget_po:
        return ResetPlan(scope, (*PO_DECISIONS, *clears), keeps, readings, forget_po=True)
    return ResetPlan(scope, clears, (*PO_DECISIONS, *keeps), readings)


class Line(BaseModel):
    what: str
    count: int | None  # None: unknown (Plane could not be read)


class ResetPreview(BaseModel):
    """The confirmation dialog's content (`GET /console/reset`): nothing is changed to build it."""

    scope: Scope
    forget_po: bool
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
        reread = (counts.get("feedback") or 0) - (
            0 if chosen.forget_po else counts.get("frozen readings") or 0
        )
        cost = f"The next Analysis reads {reread} feedback again: one model call each, then groups them."
    else:
        cost = "The next Analysis groups the kept readings again: no reading call, only naming and writing."
    if not chosen.forget_po:
        cost += " What the PO shaped stays as they left it; new needs may join their requests."
    return ResetPreview(
        scope=chosen.scope,
        forget_po=chosen.forget_po,
        clears=[line(w) for w in chosen.clears],
        keeps=[line(w) for w in chosen.keeps],
        next_analysis=cost,
        plane_error=plane_error,
    )
