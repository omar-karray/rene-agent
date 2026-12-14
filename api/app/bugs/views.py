"""What the bug sheet API answers and takes (plan LB.2 to LB.6): the PO's decision, a sheet as the card shows
it, and an invocation's outcome."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.bugs.facts import BugFacts
from app.bugs.model import BugSheet, SheetEdit
from app.connectors.plane import Priority
from app.domain.vocabulary import BugLife, Severity
from app.screens.provenance import GeneratedBy
from app.stories.store import Status

SheetAction = Literal["approve", "set_aside", "take_back", "regenerate", "edit"]


class SheetDecision(BaseModel):
    """The PO's decision at the review (the stories' rule, ADR-127): `approve` (sent to Plane, with their
    words when given), `set_aside` (« Laisser de côté »: kept and editable), `take_back` (« Reprendre »: it
    waits again), `regenerate` (a new draft, waits again), or `edit` (their words saved, the sheet stays
    where it was). Which status takes which is the runner's rule (`runner.ACTIONS`)."""

    model_config = ConfigDict(extra="forbid")

    action: SheetAction
    sheet: SheetEdit | None = None


class SendPreview(BaseModel):
    """Exactly what Plane would receive if the PO approved the sheet now."""

    name: str
    description_html: str
    labels: list[str]
    priority: Priority
    external_id: str


class LifeView(BaseModel):
    """Its life once sent (LB.4), read from the Plane mirror; the accounts to tell once fixed (LB.6)."""

    stage: BugLife
    fixed_at: datetime | None = None
    new_reports: int = 0
    accounts: list[str] = []  # the reporting accounts: whom the PO may tell it is fixed


class SheetOutcome(BaseModel):
    """One invocation of the graph: where the sheet stands after it."""

    run_id: int
    sheet_id: int
    request_id: int
    status: Status
    waiting: bool  # a draft paused at the PO's review (a set-aside sheet waits for « Reprendre », not this)
    sheet: BugSheet
    plane_issue_id: str | None = None
    plane_ref: str | None = None  # « CAD-12 », once sent
    priority: Priority | None = None  # sent with
    push_error: str | None = None


class SheetView(BaseModel):
    """`GET /bugs/sheets/{id}`: the sheet as stored, code's facts now, and what is sent or would be."""

    sheet_id: int
    request_id: int | None
    status: Status
    waiting: bool
    sheet: BugSheet
    facts: BugFacts | None  # None: the request is gone or no longer a bug
    preview: SendPreview | None = None  # while it waits
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    plane_url: str | None = None
    push_error: str | None = None
    life: LifeView | None = None  # once sent, when Plane can be read
    generated_by: GeneratedBy | None = None
    deleted_at: datetime | None = None


class SheetListItem(BaseModel):
    """A row of `GET /bugs/sheets`: what the Stories list shows of a bug sheet, beside the stories (same
    views: `waiting` and a failed send are « Pour vous »). `severity` is code's triage when drafted,
    `severity_po` the PO's now; `life` once sent and the mirror can be read."""

    sheet_id: int
    request_id: int
    title: str
    status: Status
    waiting: bool
    push_error: str | None = None
    drafted_at: datetime | None = None
    request_title: str | None = None
    severity: Severity | None = None
    severity_po: Severity | None = None
    accounts: int = 0
    plane_issue_id: str | None = None
    plane_ref: str | None = None
    life: LifeView | None = None


class SheetDeletion(BaseModel):
    sheet_id: int
    request_id: int | None
    status: Status
    deleted_at: datetime | None
