"""Home's « Depuis votre dernière visite » (TT.7) and the weekly digest (T8.3): one `News`, two outputs.

- `GET /home/since[?ts=]`: what changed since the last visit, `DEMO_NOW` - 7 d unless `ts` (ISO 8601 with an
  offset) says otherwise: the feedback received per channel and per account, the themes born in the window,
  the rising themes, the S1 / S2 bugs with their first report, and the last runs' totals. No model call,
  nothing stored, nothing to bake.
- `POST /digest/send[?ts=]`: the same `News` rendered as a mail (`app/screens/digest.py`) and sent through
  Mailpit's SMTP to a fictional `.test` address (`DIGEST_TO`). It writes one mail in Mailpit, which `make
  demo-reset` restores: never bake after a send.

Computed on read from the same functions as `GET /themes` (`screens.catalog.build_themes`) and `GET /triage`
(`screens.triage.build_triage`), on the same readers and the same demo clock, so Home never disagrees with
Insights. The windows read the feedback dates only; run, score and story rows carry the database's real clock
and are shown as totals (`domain/news.py`, review item 10).
"""

from collections import defaultdict
from datetime import datetime
from typing import Annotated, Any, Protocol
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.connectors.smtp import MailSender, SmtpError, SmtpSender
from app.core.settings import Settings, get_settings
from app.db.models import (
    Account,
    CustomerRequest,
    Feedback,
    RequestKind,
    Run,
    Score,
    ScoreSource,
    Story,
    Theme,
)
from app.db.session import get_sessionmaker
from app.db.story_kinds import STORIES
from app.domain.news import (
    STORY_STATUSES,
    Arrival,
    BugFacts,
    LastRuns,
    News,
    RunStamp,
    ThemeFacts,
    build_news,
    last_visit,
)
from app.prioritization.rules.scoring import ScoringRules
from app.prioritization.rules.triage import TriageRules
from app.screens.catalog import CatalogReader, Now, build_themes
from app.screens.catalog import Reader as CatalogDep
from app.screens.catalog import Rules as ScoringRulesDep
from app.screens.digest import Links, check_recipient, message, render
from app.screens.triage import Reader as TriageDep
from app.screens.triage import Rules as TriageRulesDep
from app.screens.triage import TriageReader, build_triage

router = APIRouter(tags=["home"])

TS_HELP = "the last visit, ISO 8601 with an offset; default: the demo clock minus 7 days"
Since = Annotated[datetime | None, Query(alias="ts", description=TS_HELP)]


# ── Reader ──────────────────────────────────────────────────────────────────────────────────────────


class HomeReader(Protocol):
    async def arrivals(self, since: datetime) -> list[Arrival]:
        """The feedback received from `since` on (no upper bound), never its author or its text."""
        ...

    async def last_runs(self) -> LastRuns:
        """The last analysis and prioritize runs and today's totals: not windowed."""
        ...


class SqlHomeReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def arrivals(self, since: datetime) -> list[Arrival]:
        query = (
            select(
                Feedback.id,
                Feedback.channel,
                Feedback.account_id,
                Account.name,
                Account.segment,
                Feedback.received_at,
                Feedback.suspicious_instruction,
            )
            .outerjoin(Account, Account.id == Feedback.account_id)
            .where(Feedback.received_at >= since)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [  # channel and segment validated against the vocabulary (the columns' StrEnums)
                Arrival.model_validate(
                    {
                        "feedback_id": i,
                        "channel": channel,
                        "account_id": account,
                        "account_name": name,
                        "segment": segment,
                        "received_at": at,
                        "suspicious": bool(flag),
                    }
                )
                for i, channel, account, name, segment, at, flag in rows
            ]

    async def last_runs(self) -> LastRuns:
        async with self._sessions() as session:
            analysis = await session.scalar(
                select(Run)
                .where(Run.graph == "analyze", Run.finished_at.is_not(None))
                .order_by(Run.id.desc())
                .limit(1)
            )
            # the run the ranking reads (`SqlScores.latest`): the last one that saved agent scores
            agent = (Score.source == ScoreSource.AGENT, Score.run_id.is_not(None))
            scored = await session.scalar(select(func.max(Score.run_id)).where(*agent))
            prioritize = await session.get(Run, scored) if scored is not None else None
            ranked = await session.scalar(
                select(func.count()).select_from(Score).where(*agent, Score.run_id == scored)
            )
            themes = await session.scalar(select(func.count()).select_from(Theme))
            kinds = await _counts(session, CustomerRequest.kind)
            # live stories (ADR-114), a bug's sheet apart (ADR-123)
            statuses = await _counts(session, Story.status, STORIES, Story.deleted_at.is_(None))
        return LastRuns(
            analysis=_stamp(analysis),
            themes=themes or 0,
            requests=kinds.get(RequestKind.FEATURE.value, 0),
            bugs=kinds.get(RequestKind.BUG.value, 0),
            prioritize=_stamp(prioritize),
            ranked=ranked or 0,
            stories={s: statuses.get(s, 0) for s in STORY_STATUSES},
        )


async def _counts(session: AsyncSession, column: Any, *where: Any) -> dict[str, int]:
    """Rows per value of a closed-vocabulary column, keyed by the value, among the rows `where` keeps."""
    rows = (await session.execute(select(column, func.count()).where(*where).group_by(column))).tuples()
    return {str(value): n for value, n in rows}


def _stamp(run: Run | None) -> RunStamp | None:
    return RunStamp(run_id=run.id, finished_at=run.finished_at or run.started_at) if run else None


def get_home_reader() -> HomeReader:
    return SqlHomeReader(get_sessionmaker())


HomeDep = Annotated[HomeReader, Depends(get_home_reader)]


def get_mail_sender(settings: Annotated[Settings, Depends(get_settings)]) -> MailSender:
    """Mailpit's SMTP (the tests override this with a fake)."""
    return SmtpSender(settings.smtp_host, settings.smtp_port)


# ── Assembly ────────────────────────────────────────────────────────────────────────────────────────


async def collect_news(
    home: HomeReader,
    catalog: CatalogReader,
    triage: TriageReader,
    scoring_rules: ScoringRules,
    triage_rules: TriageRules,
    at: datetime,
    since: datetime | None,
) -> News:
    """Reads once and builds `News`: the themes and bugs as Insights computes them, on the same clock."""
    start = since or last_visit(at)
    if start.tzinfo is None:  # refused before any read: a naive time cannot be placed on the demo clock
        raise HTTPException(status_code=422, detail="ts needs an offset, e.g. 2026-11-27T09:00:00+01:00")
    members = await catalog.members()
    themes = build_themes(
        await catalog.themes(), members, await catalog.requests(), at, scoring_rules.confidence.neutral_band
    )
    dates: dict[int, dict[int, datetime]] = defaultdict(dict)  # theme → distinct feedback → date
    for m in members:
        dates[m.theme_id][m.feedback_id] = m.received_at
    theme_facts = [
        ThemeFacts(
            theme_id=t.id,
            label=t.label,
            request_id=t.requests[0].id if t.requests else None,
            dates=tuple(dates[t.id].values()),
            recent=t.trend.recent,
            previous=t.trend.previous,
            spike=t.trend.spike,
        )
        for t in themes
    ]
    reports = await triage.reports()
    report_dates = {(r.request_id, r.feedback_id): r.received_at for r in reports}
    bug_facts = [
        BugFacts(
            request_id=b.request_id,
            title=b.title,
            theme_id=b.theme_id,
            severity=b.severity,
            accounts=b.large.accounts,
            report_dates=tuple(report_dates[(b.request_id, f)] for f in b.reports),
        )
        for b in build_triage(await triage.bugs(), reports, triage_rules, at)
    ]
    return build_news(
        await home.arrivals(start), theme_facts, bug_facts, await home.last_runs(), since=start, at=at
    )


@router.get("/home/since")
async def home_since(
    home: HomeDep,
    catalog: CatalogDep,
    triage: TriageDep,
    scoring_rules: ScoringRulesDep,
    triage_rules: TriageRulesDep,
    at: Now,
    since: Since = None,
) -> News:
    """What changed since the last visit (default: the demo clock minus 7 days). No model call."""
    return await collect_news(home, catalog, triage, scoring_rules, triage_rules, at, since)


class DigestSent(BaseModel):
    to: str
    subject: str
    message_id: str
    since: datetime
    until: datetime
    mailbox_url: str  # Mailpit's inbox, as a browser opens it


@router.post("/digest/send")
async def send_digest(
    home: HomeDep,
    catalog: CatalogDep,
    triage: TriageDep,
    scoring_rules: ScoringRulesDep,
    triage_rules: TriageRulesDep,
    at: Now,
    settings: Annotated[Settings, Depends(get_settings)],
    sender: Annotated[MailSender, Depends(get_mail_sender)],
    since: Since = None,
) -> DigestSent:
    """Sends Home's news as a mail to the PO's fictional address, through Mailpit. 502 when SMTP fails."""
    try:
        check_recipient(settings.digest_to, settings.support_inbox)
    except ValueError as e:  # a setting that would mail a real address or feed ingest: refused, not sent
        raise HTTPException(status_code=500, detail=str(e)) from e
    news = await collect_news(home, catalog, triage, scoring_rules, triage_rules, at, since)
    digest = render(news, Links.under(settings.web_public_url), ZoneInfo(settings.demo_timezone))
    mail = message(digest, sender=settings.digest_from, to=settings.digest_to, at=at)
    try:
        await sender.send(mail)
    except SmtpError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
    return DigestSent(
        to=settings.digest_to,
        subject=digest.subject,
        message_id=str(mail["Message-ID"]),
        since=news.since,
        until=news.until,
        mailbox_url=settings.mailpit_public_url,
    )
