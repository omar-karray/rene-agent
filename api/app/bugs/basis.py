"""What a bug sheet's draft reads (plan LB.2): the bug request, the needs shown, code's facts. Pure.

The request is read by the stories' own reader (`stories.basis.store.BasisStore`: the shown title, the needs
with their verbatim quotes, the centroid) and the needs are chosen by its rule (`select.shown_candidates`:
nearest the request's centre first, a flagged feedback's needs never shown, rule 11, at most 8): one way to
pick the evidence a draft reads, for a story and for a bug.

- **The kind is the request's**: `NotABug` iff the request is a feature (a feature gets a story).
- **No need left** (all flagged, or none): `NoNeedToShow`, as for a story: a sheet needs evidence (rule 5).
"""

from pydantic import BaseModel, ConfigDict, Field

from app.bugs.facts import BugFacts
from app.stories.basis.model import DraftNeed, RequestForDraft
from app.stories.basis.select import NoNeedToShow, shown_candidates


class NotABug(ValueError):
    """The request is a feature: it is ranked and gets a story, not a bug sheet."""


class BugInput(BaseModel):
    """What one draft reads, as the thread keeps it (JSON)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    request_id: int
    title: str  # model text written from customer words: delimited in the prompt
    description: str
    needs: tuple[DraftNeed, ...] = Field(min_length=1)  # shown, in order: the model cites `index = n`
    facts: BugFacts  # code's: written on the sheet, never shown to the model as a figure to repeat


def bug_input(request: RequestForDraft, facts: BugFacts) -> BugInput:
    """The request's draft input; `NotABug` for a feature, `NoNeedToShow` with no unflagged need."""
    if request.kind != "bug":
        raise NotABug(f"request {request.request_id} is a feature: it gets a story, not a bug sheet")
    shown = shown_candidates(request)
    if not shown:
        raise NoNeedToShow(
            f"request {request.request_id} has no need a bug sheet may rest on (none, or all flagged)"
        )
    return BugInput(
        request_id=request.request_id,
        title=request.title,
        description=request.description,
        needs=tuple(c.need for c in shown),
        facts=facts,
    )
