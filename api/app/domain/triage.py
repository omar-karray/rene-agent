"""Bug triage (TT.4, signal #9, ADR-042): how severe a bug request is, from its reports. Pure code (hard
rule 1): no I/O, no model; `now` is passed in.

A request of kind `bug` (a theme's bug reports, from enough accounts or alone in their theme: ADR-037 as
amended by TU.8, `domain/requests.split_theme`) is never ranked by RICE: scoring sets it aside for triage
(`scoring.ExcludedCandidate`, reason `bug_triage`). Triage reads the same evidence and answers two questions,
each counted in **accounts**, never in messages (one loud account is one account):
- **bloquant**: at least `blocking_accounts` accounts sent a report at urgency 3, the extraction's own scale
  (ADR-030: 3 = something is broken or someone is waiting on it now);
- **large**: at least `large_accounts` accounts report it, or one of them is an enterprise account.

S1 = both, S2 = one of the two, S3 = neither. The thresholds are the PO's policy, in
`seed/world/strategy.yaml` (`triage:`), next to the scoring rules.

What counts: only the request's `bug` reports (a feature ask in an older bug request's evidence is not a bug
report); a report flagged `suspicious_instruction` (signal #7) is set aside and listed, as scoring does; a
report of no account (an author we could not match, ADR-027) is a report, not an account.

Recency is a fact, not a level: the first and last report and the trend (`trends.trend`: the last 14 days
against the 14 before, on the demo clock) are shown beside the severity, never folded into it. A bug nobody
mentioned for two weeks is not less broken; measured, a dormancy level would have flipped the invitations bug
within a day of `DEMO_NOW` (ADR-042).

Computed when read, never stored: nothing to bake.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.requests import BUG_MIN_ACCOUNTS
from app.domain.trends import Trend, trend
from app.domain.vocabulary import SEGMENTS, FeedbackKind, Segment

Severity = Literal["S1", "S2", "S3"]
URGENT = 3  # the top of extraction's urgency scale (1..3)


class TriageRules(BaseModel):
    """The PO's triage policy (`strategy.yaml` `triage:`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    blocking_accounts: int = Field(ge=1)  # accounts with an urgent report → bloquant
    large_accounts: int = Field(ge=1)  # accounts reporting it → large (one enterprise account suffices)
    # a theme's bug reports make a bug request of their own from this many accounts (TU.8, `split_theme`)
    bug_request_min_accounts: int = Field(default=BUG_MIN_ACCOUNTS, ge=1)


@dataclass(frozen=True)
class Report:
    """One feedback item in a bug request's evidence, as triage reads it."""

    feedback_id: int
    kind: FeedbackKind | None
    account_id: str | None  # None: an author of no account
    segment: Segment | None
    urgency: int | None  # 1..3, None when extraction left it out
    received_at: datetime
    suspicious: bool


@dataclass(frozen=True)
class Triage:
    severity: Severity
    blocking: bool
    large: bool
    blocking_accounts: tuple[str, ...]  # accounts with an urgent report, sorted
    account_count: int  # distinct reporting accounts
    accounts: dict[Segment, int]  # the same, per segment, in segment order
    counted: tuple[int, ...]  # the bug reports the criteria read, by feedback id
    suspicious: tuple[int, ...]  # reports set aside as instructions to an AI (signal #7)
    first: datetime | None  # earliest counted report; None when nothing counts
    last: datetime | None
    trend: Trend


def triage(reports: Iterable[Report], rules: TriageRules, now: datetime) -> Triage:
    """The severity of one bug request from its evidence; the same reports in any order, the same answer."""
    distinct = sorted({r.feedback_id: r for r in reports}.values(), key=lambda r: r.feedback_id)
    counted = [r for r in distinct if r.kind == "bug" and not r.suspicious]
    segment_of = {r.account_id: r.segment for r in counted if r.account_id is not None}
    urgent = tuple(sorted({r.account_id for r in counted if r.account_id and r.urgency == URGENT}))
    by_segment = {s: n for s in SEGMENTS if (n := sum(1 for seg in segment_of.values() if seg == s))}
    blocking = len(urgent) >= rules.blocking_accounts
    large = len(segment_of) >= rules.large_accounts or "enterprise" in by_segment
    dates = [r.received_at for r in counted]
    return Triage(
        severity="S1" if blocking and large else "S2" if blocking or large else "S3",
        blocking=blocking,
        large=large,
        blocking_accounts=urgent,
        account_count=len(segment_of),
        accounts=by_segment,
        counted=tuple(r.feedback_id for r in counted),
        suspicious=tuple(r.feedback_id for r in distinct if r.suspicious),
        first=min(dates, default=None),
        last=max(dates, default=None),
        trend=trend(dates, now),
    )


def sort_key(request_id: int, t: Triage) -> tuple[str, int, int]:
    """Most severe first, then the widest (most accounts), then the oldest request."""
    return (t.severity, -t.account_count, request_id)
