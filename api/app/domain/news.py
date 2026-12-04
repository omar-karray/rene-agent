"""What changed since the PO's last visit (TT.7): Home's « Depuis votre dernière visite » and the weekly
digest (T8.3) read the same `News`. Pure code (hard rule 1): every count, window and order is computed here.

Two clocks, kept apart (review item 10, ADR-022):
- the window reads ONLY the feedback's own dates, on the demo clock: `since` is the last visit, `DEMO_NOW`
  - 7 d by default, and an item counts as new from `since` on (half-open, no upper bound: an item stamped
  after the demo clock, a live injection, is new too, as in `domain/trends.py`);
- run, score and story rows carry the database's real `now()` (`app/db/runs.py`): they are shown as the last
  run's totals (`LastRuns`), passed through whole, never windowed. Comparing them with the demo clock would
  make the answer change with the real day.

So the same data and the same `DEMO_NOW` give the same `News` on any real day. No ranking moves and no
"time saved" figure (owner, 2026-12-04): Home shows what changed, not an estimate.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.domain.triage import Severity
from app.domain.vocabulary import CHANNELS, Channel, Segment

LAST_VISIT = timedelta(days=7)  # the last visit is fixed (owner, 2026-12-04): no visit table
TOP_ACCOUNTS = 5
WATCHED: frozenset[Severity] = frozenset({"S1", "S2"})  # as Insights' « À regarder »

StoryStatus = Literal["draft", "approved", "pushed", "rejected"]
STORY_STATUSES: tuple[StoryStatus, ...] = ("draft", "approved", "pushed", "rejected")


def last_visit(at: datetime) -> datetime:
    """The default `since`: a week before the demo clock."""
    return at - LAST_VISIT


# ── Inputs ──────────────────────────────────────────────────────────────────────────────────────────


class Arrival(BaseModel):
    """One feedback received: what the counts need, never its author or its text."""

    model_config = ConfigDict(frozen=True)

    feedback_id: int
    channel: Channel
    account_id: str | None  # None: a sender of no known account (ADR-027)
    account_name: str | None  # the customer company, never a person
    segment: Segment | None
    received_at: datetime
    suspicious: bool  # flagged as instructions to an AI (signal #7): counted, never quoted


@dataclass(frozen=True)
class ThemeFacts:
    theme_id: int
    label: str  # generated from customer text (French)
    feature_request_id: int | None
    dates: tuple[datetime, ...]  # its distinct members' `received_at`
    recent: int  # the trend on the demo clock (`domain/trends.py`)
    previous: int
    spike: bool


@dataclass(frozen=True)
class BugFacts:
    feature_request_id: int
    title: str
    theme_id: int | None
    severity: Severity
    accounts: int  # distinct reporting accounts
    report_dates: tuple[datetime, ...]  # the reports triage counts (flagged ones set aside)


# ── Output ──────────────────────────────────────────────────────────────────────────────────────────


class AccountCount(BaseModel):
    account_id: str
    name: str
    segment: Segment | None
    feedback: int


class Arrivals(BaseModel):
    total: int
    by_channel: dict[Channel, int]  # every channel, 0 included
    accounts: int  # distinct known accounts
    top_accounts: list[AccountCount]  # most feedback first, then the account id; at most 5
    unattributed: int  # feedback of no known account
    flagged: int  # flagged as instructions to an AI: a count only, their text is never shown here
    feedback_ids: list[int]  # newest first: the evidence (rule 5), opened in the side sheet


class NewTheme(BaseModel):
    theme_id: int
    label: str
    feature_request_id: int | None
    size: int
    new_feedback: int  # members received since the last visit
    first_feedback_at: datetime


class Spike(BaseModel):
    theme_id: int
    label: str
    feature_request_id: int | None
    recent: int  # the last 14 days (demo clock)
    previous: int  # the 14 days before


class BugNews(BaseModel):
    feature_request_id: int
    title: str
    theme_id: int | None
    severity: Severity
    accounts: int
    first_report: datetime | None
    new: bool  # first reported since the last visit
    new_reports: int  # reports received since the last visit


class RunStamp(BaseModel):
    run_id: int
    finished_at: datetime  # the database's real clock: shown as is, never compared with the demo clock


class LastRuns(BaseModel):
    """Totals as the last runs left them; not windowed (their rows carry the real clock)."""

    analysis: RunStamp | None
    themes: int
    requests: int  # feature requests
    bugs: int  # bug requests
    prioritize: RunStamp | None
    ranked: int  # requests the last prioritize run scored
    stories: dict[StoryStatus, int]  # every status, 0 included


class News(BaseModel):
    since: datetime  # the last visit
    until: datetime  # the demo clock
    arrivals: Arrivals
    new_themes: list[NewTheme]  # largest first
    spikes: list[Spike]  # the largest rise first
    bugs: list[BugNews]  # S1 and S2, in the triage's order (most severe, then the widest)
    last_runs: LastRuns


# ── Assembly ────────────────────────────────────────────────────────────────────────────────────────


def _since(dates: Iterable[datetime], since: datetime) -> int:
    return sum(1 for d in dates if d >= since)


def arrivals(items: Iterable[Arrival], since: datetime) -> Arrivals:
    new = sorted((i for i in items if i.received_at >= since), key=lambda i: (i.received_at, i.feedback_id))
    new.reverse()  # newest first
    channels = Counter(i.channel for i in new)
    per_account = Counter(i.account_id for i in new if i.account_id is not None)
    first_of = {i.account_id: i for i in reversed(new) if i.account_id is not None}
    top = sorted(per_account.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_ACCOUNTS]
    return Arrivals(
        total=len(new),
        by_channel={c: channels[c] for c in CHANNELS},
        accounts=len(per_account),
        top_accounts=[
            AccountCount(
                account_id=account,
                name=first_of[account].account_name or account,
                segment=first_of[account].segment,
                feedback=count,
            )
            for account, count in top
        ],
        unattributed=sum(1 for i in new if i.account_id is None),
        flagged=sum(1 for i in new if i.suspicious),
        feedback_ids=[i.feedback_id for i in new],
    )


def _new_themes(themes: Sequence[ThemeFacts], since: datetime) -> list[NewTheme]:
    born = [
        NewTheme(
            theme_id=t.theme_id,
            label=t.label,
            feature_request_id=t.feature_request_id,
            size=len(t.dates),
            new_feedback=_since(t.dates, since),
            first_feedback_at=min(t.dates),
        )
        for t in themes
        if t.dates and min(t.dates) >= since
    ]
    return sorted(born, key=lambda t: (-t.size, t.theme_id))


def _spikes(themes: Sequence[ThemeFacts]) -> list[Spike]:
    rising = sorted((t for t in themes if t.spike), key=lambda t: (-t.recent, t.theme_id))
    return [
        Spike(
            theme_id=t.theme_id,
            label=t.label,
            feature_request_id=t.feature_request_id,
            recent=t.recent,
            previous=t.previous,
        )
        for t in rising
    ]


def _bugs(bugs: Sequence[BugFacts], since: datetime) -> list[BugNews]:
    out = []
    for b in bugs:  # already in the triage's order
        if b.severity not in WATCHED:
            continue
        first = min(b.report_dates) if b.report_dates else None
        out.append(
            BugNews(
                feature_request_id=b.feature_request_id,
                title=b.title,
                theme_id=b.theme_id,
                severity=b.severity,
                accounts=b.accounts,
                first_report=first,
                new=first is not None and first >= since,
                new_reports=_since(b.report_dates, since),
            )
        )
    return out


def build_news(
    items: Iterable[Arrival],
    themes: Sequence[ThemeFacts],
    bugs: Sequence[BugFacts],
    last_runs: LastRuns,
    *,
    since: datetime,
    at: datetime,
) -> News:
    """What changed since `since` (the feedback windows) and the last runs' totals (never windowed)."""
    if since.tzinfo is None or at.tzinfo is None:
        raise ValueError("since and at need an offset, e.g. 2026-11-27T09:00:00+01:00")
    return News(
        since=since,
        until=at,
        arrivals=arrivals(items, since),
        new_themes=_new_themes(themes, since),
        spikes=_spikes(themes),
        bugs=_bugs(bugs, since),
        last_runs=last_runs,
    )
