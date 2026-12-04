"""`GET /feed` (T7.6): every customer feedback, newest first, as the left column of the Flux page.

- Keyset pagination on `(received_at, id)`, newest first: `limit` rows (30 by default, 100 at most) and an
  opaque `next_cursor` for the next ones. A keyset rather than an offset: new feedback arriving while the PO
  scrolls neither repeats nor skips a row.
- Filters, all optional and combined: `channel` and `kind` (repeatable), `days` (the last N days on the demo
  clock, `DEMO_NOW`, rule 13), `q` (text search), `backlog_item` (a Plane work item id: only the feedback
  behind it, `app/backlog_links.py`). `total` counts the rows matching the filters.
- `q` is a case-insensitive substring search (`ILIKE`, `%` and `_` escaped) over the stored text, which starts
  with the mail's subject or the ticket's title. Proportionate: a few hundred rows scan in well under a
  millisecond, and a substring finds what the PO typed exactly, ids and product words (« Gantt », « CSV »)
  included, where French full-text search would need a stemming configuration, an index and a migration, and
  stems a partial word away. Accents must match (no `unaccent` extension in the database).

Each row: the channel, the date, the account (name and segment: the company, never a person; no author field
is selected), a short excerpt, René's reading as extraction stored it (kind, urgency, sentiment, the needs it
read, the flags), its themes, its request and the work items it leads to (`backlog_refs`, each with why).
Nothing calls a model; every count is code. Text is customer data, returned as data (rule 11): the page shows
it as plain text. A flagged feedback (`suspicious_instruction`) is excerpted from its start, as the side sheet
does, and its needs are not returned: they were kept out of naming and scoring.

The work items come from the cached Plane snapshot, waited on at most `PLANE_WAIT_S`: without it the feed
still answers, with the links our database holds (`backlog: "unavailable"`).
"""

import base64
import binascii
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, Select, func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.backlog_links import BacklogIndex, BacklogRef, LinkReader, get_link_reader
from app.backlog_routes import get_snapshot_cache
from app.backlog_snapshot import SnapshotCache
from app.catalog_routes import Now, Rules, excerpt
from app.db.models import Account, Evidence, FeatureRequest, Feedback, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.scoring import sentiment_class
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.feedback_routes import RequestLink, SentimentView, ThemeLink

router = APIRouter(tags=["feed"])

DEFAULT_LIMIT = 30
MAX_LIMIT = 100
MAX_DAYS = 366
MAX_QUERY_CHARS = 200
PLANE_WAIT_S = 3.0  # the feed's patience with a cold Plane snapshot; a warm one answers at once


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class AccountRow(_Row):
    id: str
    name: str  # the customer company, never a person
    segment: Segment


class FeedRow(_Row):
    id: int
    channel: Channel
    received_at: datetime
    text: str
    key_quote: str | None
    kind: FeedbackKind | None
    urgency: int | None
    sentiment: float | None
    needs: tuple[str, ...]  # what extraction read as asked for (`feedback.feature_requests`)
    suspicious: bool
    internal_author: bool
    analysed: bool
    account: AccountRow | None


@dataclass(frozen=True)
class Cursor:
    received_at: datetime
    id: int

    def encode(self) -> str:
        raw = f"{self.received_at.isoformat()}|{self.id}".encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    @classmethod
    def decode(cls, token: str) -> "Cursor":
        """Raises ValueError for anything this API did not hand out."""
        try:
            raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
            at, fid = raw.split("|")
            received_at, feedback_id = datetime.fromisoformat(at), int(fid)
        except (binascii.Error, UnicodeDecodeError, ValueError) as e:
            raise ValueError("invalid cursor") from e
        if received_at.tzinfo is None:
            raise ValueError("invalid cursor")
        return cls(received_at, feedback_id)


@dataclass(frozen=True)
class FeedFilters:
    channels: tuple[Channel, ...] = ()
    kinds: tuple[FeedbackKind, ...] = ()
    since: datetime | None = None
    q: str | None = None
    ids: frozenset[int] | None = None  # the feedback behind a work item; None: no such filter


class FeedReader(Protocol):
    async def page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        """Up to `limit` rows matching the filters, newest first, strictly after the cursor."""
        ...

    async def count(self, filters: FeedFilters) -> int: ...

    async def themes_of(self, ids: Sequence[int]) -> dict[int, list[ThemeLink]]: ...

    async def requests_of(self, ids: Sequence[int]) -> dict[int, RequestLink]:
        """One request at most per feedback (an evidence row is unique per feedback, migration 0008)."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class FeedAccount(BaseModel):
    id: str
    name: str
    segment: Segment


class Reading(BaseModel):
    """What René read in the feedback at extraction, as stored (AI-produced)."""

    analysed: bool  # False: not analysed yet, every field below is empty
    kind: FeedbackKind | None
    urgency: int | None  # 1..3
    sentiment: SentimentView | None
    needs: list[str]  # empty for a flagged feedback
    key_quote: str | None
    suspicious_instruction: bool


class FeedItem(BaseModel):
    id: int
    channel: Channel
    received_at: datetime
    account: FeedAccount | None  # None: a sender of no known account
    internal_author: bool  # Cadenza staff relaying a customer
    excerpt: str  # plain text, never markup
    reading: Reading
    themes: list[ThemeLink]
    request: RequestLink | None
    backlog_refs: list[BacklogRef]


class FeedPage(BaseModel):
    items: list[FeedItem]
    next_cursor: str | None  # None: the last page
    total: int  # rows matching the filters, all pages
    backlog: Literal["ok", "unavailable"]  # unavailable: comment and intake links to Plane are missing


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def feed_item(
    row: FeedRow,
    themes: Sequence[ThemeLink],
    request: RequestLink | None,
    refs: Sequence[BacklogRef],
    neutral_band: float,
) -> FeedItem:
    flagged = row.suspicious
    return FeedItem(
        id=row.id,
        channel=row.channel,
        received_at=row.received_at,
        account=None if row.account is None else FeedAccount(**row.account.model_dump()),
        internal_author=row.internal_author,
        excerpt=excerpt(row.text),
        reading=Reading(
            analysed=row.analysed,
            kind=row.kind,
            urgency=row.urgency,
            sentiment=None
            if row.sentiment is None
            else SentimentView(value=row.sentiment, side=sentiment_class(row.sentiment, neutral_band)),
            needs=[] if flagged else list(row.needs),
            key_quote=None if flagged else row.key_quote,
            suspicious_instruction=flagged,
        ),
        themes=sorted(themes, key=lambda t: t.id),
        request=request,
        backlog_refs=list(refs),
    )


def like_pattern(q: str) -> str:
    """`q` as an ILIKE substring pattern, its wildcards taken literally (escape character `\\`)."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


def _conditions(filters: FeedFilters) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.channels:
        conditions.append(Feedback.channel.in_(filters.channels))
    if filters.kinds:
        conditions.append(Feedback.kind.in_(filters.kinds))
    if filters.since is not None:
        conditions.append(Feedback.received_at >= filters.since)
    if filters.q:
        conditions.append(Feedback.raw_text.ilike(like_pattern(filters.q), escape="\\"))
    if filters.ids is not None:
        conditions.append(Feedback.id.in_(sorted(filters.ids)))
    return conditions


def feed_query(filters: FeedFilters, after: Cursor | None, limit: int) -> Select[*tuple[Any, ...]]:
    """The page's columns, and no author column (`Feedback.author` is never selected)."""
    query: Select[*tuple[Any, ...]] = (
        select(
            Feedback.id,
            Feedback.channel,
            Feedback.received_at,
            Feedback.raw_text,
            Feedback.key_quote,
            Feedback.kind,
            Feedback.urgency,
            Feedback.sentiment,
            Feedback.feature_requests,
            Feedback.suspicious_instruction,
            Feedback.internal_author,
            Feedback.processed_at,
            Account.id,
            Account.name,
            Account.segment,
        )
        .outerjoin(Account, Account.id == Feedback.account_id)
        .where(*_conditions(filters))
        .order_by(Feedback.received_at.desc(), Feedback.id.desc())
        .limit(limit)
    )
    if after is not None:
        query = query.where(tuple_(Feedback.received_at, Feedback.id) < tuple_(after.received_at, after.id))
    return query


def count_query(filters: FeedFilters) -> Select[Any]:
    return select(func.count()).select_from(Feedback).where(*_conditions(filters))


class SqlFeedReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        async with self._sessions() as session:
            rows: Sequence[Any] = (await session.execute(feed_query(filters, after, limit))).all()
        return [
            FeedRow.model_validate(  # channel, kind and segment validated against the vocabulary
                {
                    "id": i,
                    "channel": str(channel),
                    "received_at": at,
                    "text": text,
                    "key_quote": quote,
                    "kind": None if kind is None else str(kind),
                    "urgency": urgency,
                    "sentiment": sentiment,
                    "needs": tuple(needs or ()),
                    "suspicious": bool(flag),
                    "internal_author": bool(internal),
                    "analysed": processed is not None,
                    "account": None
                    if account is None
                    else {"id": account, "name": name, "segment": str(segment)},
                }
            )
            for (
                i,
                channel,
                at,
                text,
                quote,
                kind,
                urgency,
                sentiment,
                needs,
                flag,
                internal,
                processed,
                account,
                name,
                segment,
            ) in rows
        ]

    async def count(self, filters: FeedFilters) -> int:
        async with self._sessions() as session:
            return int((await session.execute(count_query(filters))).scalar_one())

    async def themes_of(self, ids: Sequence[int]) -> dict[int, list[ThemeLink]]:
        query = (
            select(feedback_theme.c.feedback_id, Theme.id, Theme.label)
            .join(Theme, Theme.id == feedback_theme.c.theme_id)
            .where(feedback_theme.c.feedback_id.in_(ids))
        )
        found: dict[int, list[ThemeLink]] = defaultdict(list)
        async with self._sessions() as session:
            for fid, tid, label in (await session.execute(query)).tuples():
                found[fid].append(ThemeLink(id=tid, label=label))
        return dict(found)

    async def requests_of(self, ids: Sequence[int]) -> dict[int, RequestLink]:
        query = (
            select(Evidence.feedback_id, FeatureRequest.id, FeatureRequest.title, FeatureRequest.kind)
            .join(FeatureRequest, FeatureRequest.id == Evidence.feature_request_id)
            .where(Evidence.feedback_id.in_(ids))
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return {
            fid: RequestLink.model_validate({"id": rid, "title": title, "kind": str(kind)})
            for fid, rid, title, kind in rows
        }


def get_feed_reader() -> FeedReader:
    return SqlFeedReader(get_sessionmaker())


Reader = Annotated[FeedReader, Depends(get_feed_reader)]
Links = Annotated[LinkReader, Depends(get_link_reader)]
Cache = Annotated[SnapshotCache, Depends(get_snapshot_cache)]


@router.get("/feed")
async def feed(
    reader: Reader,
    links: Links,
    cache: Cache,
    rules: Rules,
    at: Now,
    channel: Annotated[list[Channel] | None, Query()] = None,
    kind: Annotated[list[FeedbackKind] | None, Query()] = None,
    days: Annotated[int | None, Query(ge=1, le=MAX_DAYS)] = None,
    q: Annotated[str | None, Query(max_length=MAX_QUERY_CHARS)] = None,
    backlog_item: Annotated[str | None, Query(max_length=64)] = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> FeedPage:
    """Every feedback, newest first, with René's reading and the work items it leads to."""
    try:
        after = Cursor.decode(cursor) if cursor else None
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    snapshot = await cache.within(PLANE_WAIT_S)
    index = BacklogIndex(snapshot, await links.link_rows())
    filters = FeedFilters(
        channels=tuple(channel or ()),
        kinds=tuple(kind or ()),
        since=at - timedelta(days=days) if days else None,
        q=(q or "").strip() or None,
        ids=frozenset(index.feedback_of(backlog_item)) if backlog_item else None,
    )
    backlog: Literal["ok", "unavailable"] = "ok" if snapshot is not None else "unavailable"
    if filters.ids is not None and not filters.ids:
        return FeedPage(items=[], next_cursor=None, total=0, backlog=backlog)
    rows = await reader.page(filters, after, limit + 1)  # one more says whether a next page exists
    shown = rows[:limit]
    ids = [r.id for r in shown]
    themes = await reader.themes_of(ids) if ids else {}
    requests = await reader.requests_of(ids) if ids else {}
    band = rules.confidence.neutral_band
    items = [feed_item(r, themes.get(r.id, []), requests.get(r.id), index.refs_of(r.id), band) for r in shown]
    last = shown[-1] if shown and len(rows) > limit else None
    return FeedPage(
        items=items,
        next_cursor=Cursor(last.received_at, last.id).encode() if last else None,
        total=await reader.count(filters),
        backlog=backlog,
    )
