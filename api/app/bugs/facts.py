"""What code knows of a bug and writes beside René's words (plan LB.1 to LB.3, ADR-123). Pure.

- **Severity**: code's triage (`prioritization/rules/triage.py`, S1 to S3 counted in accounts) and the PO's
  override beside it (`request.po_severity`, LB.1); the one that counts is theirs when they set one.
- **Priority in Plane** (LB.3): S1 → urgent, S2 → high, S3 → medium, from the severity that counts.
- **Accounts**: the accounts that reported it, as triage counts them (one loud account is one account); the
  ones René lists when the bug is fixed (LB.6).

Read once per need (`facts_store.SqlBugFacts`), never stored on the request: computed on read, like
`/triage`.
"""

from collections.abc import Mapping
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.connectors.plane import Priority
from app.domain.vocabulary import BugStatus, Severity

PRIORITY_OF: Mapping[Severity, Priority] = {"S1": "urgent", "S2": "high", "S3": "medium"}


class BugFacts(BaseModel):
    """A bug request's facts now: code's severity, the PO's, their status, the reporting accounts."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    severity: Severity  # code's triage now
    override: Severity | None = None  # the PO's (`request.po_severity`, LB.1), their note in the change log
    status: BugStatus = "to_triage"  # the PO's decision before sending; NULL reads « à trier »
    accounts: tuple[str, ...] = ()  # the reporting accounts, sorted
    reports: tuple[int, ...] = ()  # the bug reports triage counted, by feedback id
    # When each counted report arrived: a report after a fix reopens it.
    reported_at: tuple[datetime, ...] = ()

    @property
    def effective(self) -> Severity:
        """The severity that counts: the PO's when they set one, else code's."""
        return self.override or self.severity

    @property
    def priority(self) -> Priority:
        """The work item's priority in Plane."""
        return PRIORITY_OF[self.effective]
