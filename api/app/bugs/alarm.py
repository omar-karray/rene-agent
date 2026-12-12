"""René raises the alarm (plan LB.5, ADR-123): a bug an analysis makes S1 gets its own line, « Attention :
FB-n signale un bug bloquant ; REQ-m passe en S1. » (the words are the chat's, `web/lib/i18n/bug-*.ts`).
Pure: code compares the severities before and after, never the model.

- A bug request is **newly S1** when its severity that counts is S1 now and was not before (a new bug request
  is « not before »). A PO's override counts as theirs: a bug they set to S2 raises nothing.
- The feedback named is the newest report triage counted (the highest id: ids follow arrival), the one that
  tipped it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.domain.vocabulary import Severity


@dataclass(frozen=True)
class Alarm:
    request_id: int
    feedback_id: int


@dataclass(frozen=True)
class SeverityNow:
    """A bug request's severity that counts now, and the reports triage counted (by feedback id)."""

    severity: Severity
    reports: Sequence[int]


def new_s1(before: Mapping[int, Severity], after: Mapping[int, SeverityNow]) -> list[Alarm]:
    """The bug requests that became S1 between two readings, in request order, each with the feedback that
    tipped it; a request with no counted report raises nothing (it has no feedback to name)."""
    return [
        Alarm(request_id, max(now.reports))
        for request_id, now in sorted(after.items())
        if now.severity == "S1" and before.get(request_id) != "S1" and now.reports
    ]
