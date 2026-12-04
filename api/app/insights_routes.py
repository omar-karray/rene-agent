"""`GET /insights/summary` (T7.1): the top of the Insights screen, the global view on one line, then what to
look at first.

Computed on read from the same functions as `GET /themes` (`catalog_routes.build_themes`) and `GET /triage`
(`triage_routes.build_triage`), on the same readers and the same demo clock, so the summary can never disagree
with the cards below it. No model call, nothing stored.

« À regarder » (`watch`) is ordered here, not in the browser: the rising themes first (most recent feedback
first), then the bugs at S1 and S2 in the triage's own order (most severe, then the widest). S3 bugs are on
their theme's card, not in the strip.
"""

from collections import Counter
from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.catalog_routes import Now, ThemeView, build_themes
from app.catalog_routes import Reader as CatalogReader
from app.catalog_routes import Rules as ScoringRulesDep
from app.domain.triage import Severity
from app.domain.vocabulary import Channel
from app.feedback_routes import Reader as FeedbackReader
from app.triage_routes import Reader as TriageReader
from app.triage_routes import Rules as TriageRulesDep
from app.triage_routes import TriageView, build_triage

router = APIRouter(tags=["insights"])

SEVERITIES: tuple[Severity, ...] = ("S1", "S2", "S3")
WATCHED: frozenset[Severity] = frozenset({"S1", "S2"})


class WatchItem(BaseModel):
    kind: Literal["spike", "bug"]
    label: str  # the theme's label or the bug request's title (generated, French)
    theme_id: int | None
    feature_request_id: int | None
    severity: Severity | None  # bugs only
    recent: int  # the last 14 days (demo clock): feedback for a spike, reports for a bug
    previous: int  # the 14 days before


class InsightsSummary(BaseModel):
    feedback_total: int
    by_channel: dict[Channel, int]
    themed: int  # distinct feedback in at least one theme
    themes: int
    spikes: int
    bugs: int  # bug requests in triage
    bugs_by_severity: dict[Severity, int]  # every level, 0 included
    blocking_bugs: int  # bugs whose « bloquant » criterion is met
    watch: list[WatchItem]
    as_of: datetime  # the demo clock the trends were computed at


def watch_list(themes: list[ThemeView], bugs: list[TriageView]) -> list[WatchItem]:
    rising = sorted((t for t in themes if t.trend.spike), key=lambda t: (-t.trend.recent, t.id))
    spikes = [
        WatchItem(
            kind="spike",
            label=t.label,
            theme_id=t.id,
            feature_request_id=t.feature_request.id if t.feature_request else None,
            severity=None,
            recent=t.trend.recent,
            previous=t.trend.previous,
        )
        for t in rising
    ]
    severe = [
        WatchItem(
            kind="bug",
            label=b.title,
            theme_id=b.theme_id,
            feature_request_id=b.feature_request_id,
            severity=b.severity,
            recent=b.trend.recent,
            previous=b.trend.previous,
        )
        for b in bugs  # already most severe first
        if b.severity in WATCHED
    ]
    return spikes + severe


def build_summary(
    by_channel: dict[Channel, int],
    themed: int,
    themes: list[ThemeView],
    bugs: list[TriageView],
    at: datetime,
) -> InsightsSummary:
    severities = Counter(b.severity for b in bugs)
    return InsightsSummary(
        feedback_total=sum(by_channel.values()),
        by_channel=by_channel,
        themed=themed,
        themes=len(themes),
        spikes=sum(1 for t in themes if t.trend.spike),
        bugs=len(bugs),
        bugs_by_severity={s: severities[s] for s in SEVERITIES},
        blocking_bugs=sum(1 for b in bugs if b.blocking.met),
        watch=watch_list(themes, bugs),
        as_of=at,
    )


@router.get("/insights/summary")
async def insights_summary(
    feedback: FeedbackReader,
    catalog: CatalogReader,
    triage: TriageReader,
    scoring_rules: ScoringRulesDep,
    triage_rules: TriageRulesDep,
    at: Now,
) -> InsightsSummary:
    """The counts above the theme cards and the API-ordered « À regarder » strip."""
    members = await catalog.members()
    themes = build_themes(
        await catalog.themes(), members, await catalog.features(), at, scoring_rules.confidence.neutral_band
    )
    bugs = build_triage(await triage.bugs(), await triage.reports(), triage_rules, at)
    themed = len({m.feedback_id for m in members})
    return build_summary(await feedback.channel_counts(), themed, themes, bugs, at)
