"""One feedback and short lists of them, for the side sheet every « #123 » opens (T7.1).

- `GET /feedback/{id}`: the feedback as the PO needs it to judge it: the customer's whole text (capped),
  what extraction read in it (kind, urgency, sentiment, key quote, language, the `suspicious_instruction`
  flag), the account it comes from (name, segment, plan, ARR = 12 x MRR, computed here), whether Cadenza
  staff relayed it (TT.3), its themes and its requests (one per need it has placed: a list), and where it
  came from (the channel's
  reference and, once the shape is checked on the running instance, a link: `app/core/links.py`). Also the
  needs extraction wrote (`needs`, as the model worded them), whether it was analysed, and which `analyze`
  run extracted it (`generated_by`, the « IA » chip): a row keeps only its `processed_at`, so the run is
  found by time, `provenance.extraction_provenance`, and left unnamed when time cannot tell. Since analysis
  v2, `reading` holds its needs one by one (`analysis/views.ReadingView`): each one's kind, statement,
  quotes, module and request, what grounding found (`resolution`: exists, known_limit, shipped, defect, new;
  null until grounded), the wiki sections the verdict cites (`cited`, knowledge section ids) and its reason;
  `mixed` when open needs of both kinds. Null for a feedback read before v2 (no need row).
- `GET /feedback?theme=&ids=`: light rows, newest first: a theme's members (« Voir les N retours ») or the
  ids an evidence list cites (at most 50). One filter at least: the list is always bounded by what the PO
  opened.

The author is never read: no author name or e-mail column is selected, and no view has an author field. The
text is the customer's own words, signature included (fictional data); it is shown to the PO, never sent to a
model from here. A flagged text is returned whole with its flag: the PO must see what was said to the AI.
"""

from collections.abc import Sequence
from datetime import datetime
from typing import Annotated, Any, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, TypeAdapter
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import need_views
from app.analysis.views import NeedView, ReadingView
from app.changes.asides import read_asides
from app.changes.shown import request_title, theme_label
from app.changes.written_by import read_written
from app.core.links import source_url
from app.core.settings import Settings, get_settings
from app.db.models import (
    Account,
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    Run,
    Theme,
    feedback_theme,
)
from app.db.session import get_sessionmaker
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.prioritization.rules.scoring import SentimentClass, sentiment_class
from app.screens.catalog import RequestKind, Rules, excerpt
from app.screens.provenance import GeneratedBy, RunRow, extraction_provenance, select_runs

router = APIRouter(tags=["feedback"])

TEXT_CHARS = 4_000  # the dataset's longest text is 1 534 characters: a cap, not a cut in practice
MAX_IDS = 50  # an evidence list is far shorter; the bound keeps the query small whatever is asked
MONTHS_PER_YEAR = 12
_CHANNEL_COUNTS = TypeAdapter(dict[Channel, int])


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class AccountRow(_Row):
    id: str
    name: str  # the customer company, never a person
    segment: Segment
    plan: str
    mrr: int  # whole euros a month


class FeedbackRow(_Row):
    """One feedback: what the sheet shows, never its author."""

    id: int
    channel: Channel
    source_ref: str
    received_at: datetime
    text: str
    key_quote: str | None
    kind: FeedbackKind | None
    urgency: int | None
    sentiment: float | None
    language: str | None
    suspicious: bool
    internal_author: bool  # Cadenza staff relaying a customer (TT.3, ADR-040)
    account: AccountRow | None  # None: a sender of no known account (ADR-027)
    needs: list[str] | None = None  # `feature_requests`, as extraction wrote them; None: not analysed
    processed_at: datetime | None = None  # when extraction saved it (the demo clock); None: not analysed


class ThemeLink(_Row):
    id: int
    label: str


class RequestLink(_Row):
    id: int
    title: str
    kind: RequestKind


class FeedbackReader(Protocol):
    async def feedback(
        self, *, ids: Sequence[int] | None = None, theme: int | None = None
    ) -> list[FeedbackRow]:
        """The feedback matching every filter given, in any order."""
        ...

    async def themes_of(self, feedback_id: int) -> list[ThemeLink]: ...

    async def requests_of(self, feedback_id: int) -> list[RequestLink]: ...

    async def needs_of(self, feedback_id: int) -> list[NeedView]:
        """Its needs (analysis v2), in reading order; empty when read before v2 or not read."""
        ...

    async def channel_counts(self) -> dict[Channel, int]:
        """Every feedback stored, per channel (Insights' summary)."""
        ...

    async def analyze_runs(self) -> list[RunRow]:
        """Every `analyze` run: what an extraction is placed among (a handful, one per analysis)."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class AccountView(BaseModel):
    id: str
    name: str
    segment: Segment
    plan: str
    arr: int  # annual recurring revenue: 12 x MRR, whole euros


class SentimentView(BaseModel):
    value: float  # -1..1, as extraction read it
    side: SentimentClass  # on the scoring band (`neutral_band`), as Insights counts it


class SourceView(BaseModel):
    ref: str  # the channel's own id: Message-ID, Plane intake or comment id
    url: str | None  # its page in Mailpit or Plane; None while the URL shape is unchecked (app/core/links.py)


class FeedbackItem(BaseModel):
    """A light row of a list: enough to pick the one to open."""

    id: int
    channel: Channel
    received_at: datetime
    quote: str  # the key quote, or the start of the text (the start of the text when flagged)
    kind: FeedbackKind | None
    urgency: int | None
    sentiment: SentimentView | None
    suspicious_instruction: bool
    internal_author: bool
    account: AccountView | None


class FeedbackDetail(BaseModel):
    id: int
    channel: Channel
    received_at: datetime
    text: str  # whole, up to TEXT_CHARS
    truncated: bool
    key_quote: str | None
    kind: FeedbackKind | None
    urgency: int | None
    sentiment: SentimentView | None
    language: str | None
    suspicious_instruction: bool
    internal_author: bool
    account: AccountView | None
    themes: list[ThemeLink]
    requests: list[RequestLink]
    source: SourceView
    needs: list[str]  # the needs extraction read in it, as the model wrote them; [] when not analysed
    analysed: bool  # extraction has read it
    generated_by: GeneratedBy | None  # the run that extracted it; None: not analysed, or not knowable
    reading: ReadingView | None = None  # its needs one by one, grounded (v2); None: no need row


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def account_view(row: AccountRow | None) -> AccountView | None:
    if row is None:
        return None
    return AccountView(
        id=row.id, name=row.name, segment=row.segment, plan=row.plan, arr=MONTHS_PER_YEAR * row.mrr
    )


def _sentiment(value: float | None, neutral_band: float) -> SentimentView | None:
    return None if value is None else SentimentView(value=value, side=sentiment_class(value, neutral_band))


def item_view(row: FeedbackRow, neutral_band: float) -> FeedbackItem:
    return FeedbackItem(
        id=row.id,
        channel=row.channel,
        received_at=row.received_at,
        quote=excerpt(row.text) if row.suspicious or not row.key_quote else row.key_quote,
        kind=row.kind,
        urgency=row.urgency,
        sentiment=_sentiment(row.sentiment, neutral_band),
        suspicious_instruction=row.suspicious,
        internal_author=row.internal_author,
        account=account_view(row.account),
    )


def newest_first(rows: Sequence[FeedbackRow]) -> list[FeedbackRow]:
    return sorted(rows, key=lambda r: (r.received_at, r.id), reverse=True)


def detail_view(
    row: FeedbackRow,
    themes: Sequence[ThemeLink],
    requests: Sequence[RequestLink],
    neutral_band: float,
    settings: Settings,
    extracted_by: GeneratedBy | None = None,
    needs: Sequence[NeedView] = (),
) -> FeedbackDetail:
    """The sheet's view. A flagged feedback keeps its needs: the PO sees what René read in it (the text is
    shown whole too); only models never read its words."""
    truncated = len(row.text) > TEXT_CHARS
    return FeedbackDetail(
        id=row.id,
        channel=row.channel,
        received_at=row.received_at,
        text=f"{row.text[:TEXT_CHARS].rstrip()}…" if truncated else row.text,
        truncated=truncated,
        key_quote=row.key_quote,
        kind=row.kind,
        urgency=row.urgency,
        sentiment=_sentiment(row.sentiment, neutral_band),
        language=row.language,
        suspicious_instruction=row.suspicious,
        internal_author=row.internal_author,
        account=account_view(row.account),
        themes=sorted(themes, key=lambda t: t.id),
        requests=sorted(requests, key=lambda r: r.id),
        source=SourceView(ref=row.source_ref, url=source_url(row.channel, row.source_ref, settings)),
        needs=list(row.needs or []),
        analysed=row.processed_at is not None,
        generated_by=extracted_by,
        reading=ReadingView.of(list(needs)) if needs else None,
    )


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


def _feedback_query() -> Select[*tuple[Any, ...]]:
    """Every column the views need and no author column (`Feedback.author` is never selected)."""
    return select(
        Feedback.id,
        Feedback.channel,
        Feedback.source_ref,
        Feedback.received_at,
        Feedback.raw_text,
        Feedback.key_quote,
        Feedback.kind,
        Feedback.urgency,
        Feedback.sentiment,
        Feedback.language,
        Feedback.suspicious_instruction,
        Feedback.internal_author,
        Account.id,
        Account.name,
        Account.segment,
        Account.plan,
        Account.mrr,
        Feedback.feature_requests,
        Feedback.processed_at,
    ).outerjoin(Account, Account.id == Feedback.account_id)


class SqlFeedbackReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def feedback(
        self, *, ids: Sequence[int] | None = None, theme: int | None = None
    ) -> list[FeedbackRow]:
        query = _feedback_query()
        if ids is not None:
            query = query.where(Feedback.id.in_(ids))
        if theme is not None:
            query = query.join(feedback_theme, feedback_theme.c.feedback_id == Feedback.id).where(
                feedback_theme.c.theme_id == theme
            )
        async with self._sessions() as session:
            rows: Sequence[Any] = (await session.execute(query)).all()  # 19 columns: past SQLAlchemy's typing
            return [
                FeedbackRow.model_validate(  # channel, kind and segment validated against the vocabulary
                    {
                        "id": i,
                        "channel": channel,
                        "source_ref": ref,
                        "received_at": at,
                        "text": text,
                        "key_quote": quote,
                        "kind": kind,
                        "urgency": urgency,
                        "sentiment": sentiment,
                        "language": language,
                        "suspicious": bool(flag),
                        "internal_author": bool(internal),
                        "account": None
                        if account is None
                        else {"id": account, "name": name, "segment": segment, "plan": plan, "mrr": mrr},
                        "needs": needs,
                        "processed_at": processed_at,
                    }
                )
                for (
                    i,
                    channel,
                    ref,
                    at,
                    text,
                    quote,
                    kind,
                    urgency,
                    sentiment,
                    language,
                    flag,
                    internal,
                    account,
                    name,
                    segment,
                    plan,
                    mrr,
                    needs,
                    processed_at,
                ) in rows
            ]

    async def themes_of(self, feedback_id: int) -> list[ThemeLink]:
        query = (
            select(Theme.id, theme_label())
            .join(feedback_theme, feedback_theme.c.theme_id == Theme.id)
            .where(feedback_theme.c.feedback_id == feedback_id)
        )
        async with self._sessions() as session:
            return [ThemeLink(id=i, label=label) for i, label in (await session.execute(query)).tuples()]

    async def requests_of(self, feedback_id: int) -> list[RequestLink]:
        query = (
            select(CustomerRequest.id, request_title(), CustomerRequest.kind)
            .join(Evidence, Evidence.request_id == CustomerRequest.id)
            .where(Evidence.feedback_id == feedback_id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query.order_by(CustomerRequest.id))).tuples()
            return [
                RequestLink.model_validate({"id": i, "title": title, "kind": kind}) for i, title, kind in rows
            ]

    async def needs_of(self, feedback_id: int) -> list[NeedView]:
        async with self._sessions() as session:
            # who wrote each sentence shown, and who set each need aside and why, from the change log
            ids = await session.execute(
                select(FeedbackNeed.id).where(FeedbackNeed.feedback_id == feedback_id)
            )
            asides = await read_asides(session, list(ids.scalars()))
            written = await read_written(session)
            return await need_views(session, feedback_ids=[feedback_id], written=written, asides=asides)

    async def channel_counts(self) -> dict[Channel, int]:
        query = select(Feedback.channel, func.count()).group_by(Feedback.channel)
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return _CHANNEL_COUNTS.validate_python({str(c): n for c, n in rows})  # the column's StrEnum

    async def analyze_runs(self) -> list[RunRow]:
        return await select_runs(self._sessions, Run.graph == "analyze")


def get_feedback_reader() -> FeedbackReader:
    return SqlFeedbackReader(get_sessionmaker())


Reader = Annotated[FeedbackReader, Depends(get_feedback_reader)]


@router.get("/feedback")
async def list_feedback(
    reader: Reader,
    rules: Rules,
    theme: int | None = None,
    ids: Annotated[list[int] | None, Query(max_length=MAX_IDS)] = None,
) -> list[FeedbackItem]:
    """A theme's members or the cited ids (`?ids=1&ids=2`), newest first; one filter at least."""
    if theme is None and not ids:
        raise HTTPException(status_code=422, detail="give a theme or feedback ids")
    rows = await reader.feedback(ids=ids, theme=theme)
    band = rules.confidence.neutral_band
    return [item_view(row, band) for row in newest_first(rows)]


@router.get("/feedback/{feedback_id}")
async def get_feedback(
    feedback_id: int, reader: Reader, rules: Rules, settings: Annotated[Settings, Depends(get_settings)]
) -> FeedbackDetail:
    """One feedback, whole, with its account, its themes, its request, its source and its extraction."""
    rows = await reader.feedback(ids=[feedback_id])
    if not rows:
        raise HTTPException(status_code=404, detail=f"feedback {feedback_id} does not exist")
    row = rows[0]
    themes = await reader.themes_of(feedback_id)
    requests = await reader.requests_of(feedback_id)
    needs = await reader.needs_of(feedback_id)
    extracted_by = None
    if row.processed_at is not None:
        extracted_by = extraction_provenance(row.processed_at, await reader.analyze_runs(), settings.demo_now)
    return detail_view(row, themes, requests, rules.confidence.neutral_band, settings, extracted_by, needs)
