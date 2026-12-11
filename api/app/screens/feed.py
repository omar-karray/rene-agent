"""`GET /feed` (T7.6): every customer feedback, newest first, as the left column of the Flux page.

- Keyset pagination on `(received_at, id)`, newest first: `limit` rows (30 by default, 100 at most) and an
  opaque `next_cursor` for the next ones. A keyset rather than an offset: new feedback arriving while the PO
  scrolls neither repeats nor skips a row.
- Filters, all optional and combined: `channel` and `kind` (repeatable), `days` (the last N days on the demo
  clock, `DEMO_NOW`, rule 13), `q` (text search), `backlog_item` (a Plane work item id: only the feedback
  behind it, `app/backlog/links.py`). `total` counts the rows matching the filters.
- René's `count_feedback` (TU.4 lane A3) counts with these same conditions, plus a theme, a segment and an
  account the page does not offer yet: `count_query` is the statement `total` runs, `grouped_count_query`
  splits it by channel, kind, segment or account (`list_accounts`, lane B3), `accounts_count_query` counts the
  distinct accounts. Every count is SQL (`count`, `group by`), never rows fetched and counted in Python.
- `q` is a case-insensitive substring search (`ILIKE`, `%` and `_` escaped) over the stored text, which starts
  with the mail's subject or the ticket's title. Proportionate: a few hundred rows scan in well under a
  millisecond, and a substring finds what the PO typed exactly, ids and product words (« Gantt », « CSV »)
  included, where French full-text search would need a stemming configuration, an index and a migration, and
  stems a partial word away. Accents must match (no `unaccent` extension in the database).

Each row: the channel, the date, the account (name and segment: the company, never a person; no author field
is selected), a short excerpt, René's reading as extraction stored it (kind, urgency, sentiment, the needs it
read, the flags), its themes, its requests and the work items it leads to (`backlog_refs`, each with why).
Since rev 2 also where it stands in the analysis (`status`: nouveau, partiel, analysé, hors analyse, derived
by `analysis.guided.states` from the same facts the guided queue reads, ADR-113) and, while another person's
guided session analyses it, that person (`claimed_by`, ADR-116; never the reader's own claim).

Kinds since analysis v2 (ADR-057, `domain/needs.py`): a feedback holds needs, each a feature or a bug, and
counts under every kind it carries: its own `kind` and each open need's (`feedback_kinds`; a need the
documentation answers, `exists` or `shipped`, is not one). So `kind=bug` lists a feedback whose second need
is a defect, its reading says `mixed` when it asks and reports at once, and the split by kind René reads
(`grouped_count_query`) puts such a feedback in both groups, as the filter does: the groups then add up to
more than the total. A feedback backs one request per need it has placed (`requests`, a list).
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
from sqlalchemy import ColumnElement, Select, func, literal_column, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from app.activity.scope import acting_user
from app.analysis.guided.claims import SqlClaimStore
from app.analysis.guided.facts import facts_in
from app.analysis.guided.states import feedback_status
from app.analysis.need_reader import counts_under, facts_of, kind_rows
from app.backlog.links import BacklogIndex, BacklogRef, LinkReader, get_link_reader
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import PLANE_WAIT_S, SnapshotCache
from app.changes.shown import request_title, theme_label
from app.db.models import Account, CustomerRequest, Evidence, Feedback, FeedbackNeed, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.needs import NeedFacts, feedback_kinds, is_mixed
from app.domain.vocabulary import Channel, FeedbackKind, FeedbackStatus, Resolution, Segment
from app.prioritization.rules.scoring import sentiment_class
from app.screens.catalog import Now, Rules, excerpt
from app.screens.feedback import RequestLink, SentimentView, ThemeLink

router = APIRouter(tags=["feed"])

DEFAULT_LIMIT = 30
MAX_LIMIT = 100
MAX_DAYS = 366
MAX_QUERY_CHARS = 200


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
    need_facts: tuple[NeedFacts, ...] = ()  # each need's kind and grounding (v2): its kinds, `mixed`
    status: FeedbackStatus  # where it stands in the analysis (`analysis.guided.states`, ADR-113)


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
    theme_id: int | None = None  # the feedback a theme holds (`feedback_theme`)
    segment: Segment | None = None  # its account's segment: a feedback of no account is in none
    account_id: str | None = None  # ACC-05
    resolution: Resolution | None = (
        None  # René's counts: holding a need grounding resolved so (`known_limit`)
    )
    subject: str | None = None  # René's count by subject: every word in the text, French stems (lane E3b)


def period_start(at: datetime, days: int | None) -> datetime | None:
    """« The last N days » on the demo clock (rule 13): Flux's period, and René's counts'. None: no period."""
    return at - timedelta(days=days) if days else None


CountGroup = Literal["channel", "kind", "segment", "account"]  # account: René's `list_accounts` (lane B3)


@dataclass(frozen=True)
class FeedCount:
    """Feedback counted by SQL under the feed's filters."""

    total: int  # what `/feed` calls `total` for the same filters
    accounts: int  # distinct accounts among them (a feedback of no account is not counted)
    groups: tuple[tuple[str | None, int], ...] = ()  # (channel, kind or segment; count), largest first


class FeedReader(Protocol):
    async def page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        """Up to `limit` rows matching the filters, newest first, strictly after the cursor."""
        ...

    async def count(self, filters: FeedFilters) -> int: ...

    async def themes_of(self, ids: Sequence[int]) -> dict[int, list[ThemeLink]]: ...

    async def requests_of(self, ids: Sequence[int]) -> dict[int, list[RequestLink]]:
        """Each feedback's requests, by id: one per need it has placed (v2, migration 0014)."""
        ...

    async def claimed(self, ids: Sequence[int], at: datetime) -> dict[int, str]:
        """The feedback among `ids` a person's guided session analyses now: id → that person (ADR-116)."""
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
    # Every kind it counts under: its own, then its open needs' (`kind=` matches any).
    kinds: list[FeedbackKind]
    mixed: bool  # open needs of both kinds: a feature asked and a defect reported at once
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
    # Where it stands in the analysis, by code (rev 2, ADR-113): nouveau, partiel, analysé, hors analyse
    status: FeedbackStatus
    # Another person's guided session analyses it now (ADR-116): their name; None: free, or the reader's own
    claimed_by: str | None = None
    themes: list[ThemeLink]
    requests: list[RequestLink]  # by id; empty: none yet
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
    requests: Sequence[RequestLink],
    refs: Sequence[BacklogRef],
    neutral_band: float,
    claimed_by: str | None = None,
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
            kinds=list(feedback_kinds(row.kind, row.need_facts)),
            mixed=is_mixed(row.need_facts),
            urgency=row.urgency,
            sentiment=None
            if row.sentiment is None
            else SentimentView(value=row.sentiment, side=sentiment_class(row.sentiment, neutral_band)),
            needs=[] if flagged else list(row.needs),
            key_quote=None if flagged else row.key_quote,
            suspicious_instruction=flagged,
        ),
        status=row.status,
        claimed_by=claimed_by,
        themes=sorted(themes, key=lambda t: t.id),
        requests=sorted(requests, key=lambda r: r.id),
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
        conditions.append(counts_under(filters.kinds))  # its own kind, or an open need's
    if filters.since is not None:
        conditions.append(Feedback.received_at >= filters.since)
    if filters.q:
        conditions.append(Feedback.raw_text.ilike(like_pattern(filters.q), escape="\\"))
    if filters.ids is not None:
        conditions.append(Feedback.id.in_(sorted(filters.ids)))
    if filters.theme_id is not None:
        members = select(feedback_theme.c.feedback_id).where(feedback_theme.c.theme_id == filters.theme_id)
        conditions.append(Feedback.id.in_(members))
    if filters.segment is not None:
        # A subquery rather than a join: the conditions stay the same for the page, which joins the account
        # itself, and for the counts, which do not.
        of_segment = select(Account.id).where(Account.segment == filters.segment)
        conditions.append(Feedback.account_id.in_(of_segment))
    if filters.account_id is not None:
        conditions.append(Feedback.account_id == filters.account_id)
    if filters.resolution is not None:
        resolved = select(FeedbackNeed.feedback_id).where(FeedbackNeed.resolution == filters.resolution)
        conditions.append(Feedback.id.in_(resolved))
    if filters.subject:
        conditions.append(mentions(filters.subject))
    return conditions


def mentions(subject: str) -> ColumnElement[bool]:
    """The feedback whose text holds every word of `subject`, by Postgres French full text (lane E3b,
    ADR-076): stems and stop words of the `french` configuration, so « exporter », « exports » and « export »
    are one word, « l' » and « les » none. Exact and repeatable, unlike a search by meaning, which has no
    natural cutoff. No index: the text is stemmed per row at query time (a few hundred rows, a few ms); a GIN
    index on the same expression would serve it unchanged if the table grows."""
    french: ColumnElement[Any] = literal_column("'french'::regconfig")  # a constant, never a parameter
    return func.to_tsvector(french, Feedback.raw_text).op("@@")(func.plainto_tsquery(french, subject))


def ids_query(filters: FeedFilters) -> Select[Any]:
    """The ids of the feedback `count_query` counts: what a count's leads group by theme or request."""
    return select(Feedback.id).where(*_conditions(filters))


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


def accounts_count_query(filters: FeedFilters) -> Select[Any]:
    """The distinct accounts among the feedback `count_query` counts (NULL, no account, is not counted)."""
    distinct = func.count(Feedback.account_id.distinct())
    return select(distinct).select_from(Feedback).where(*_conditions(filters))


GROUP_COLUMNS: dict[CountGroup, InstrumentedAttribute[Any]] = {
    "channel": Feedback.channel,
    "kind": Feedback.kind,
    "segment": Account.segment,
    "account": Feedback.account_id,
}


def grouped_count_query(filters: FeedFilters, by: CountGroup) -> Select[Any]:
    """`count_query` split by channel, kind or segment, largest first (a feedback not analysed yet has no
    kind, one of no account no segment: their group is NULL). The channel, segment and account groups add up
    to its total; the kind groups count each feedback under every kind it carries (`kind_rows`, as the `kind`
    filter matches it), so a mixed feedback is in two groups."""
    n = func.count()
    if by == "kind":
        rows = kind_rows(_conditions(filters))
        return select(rows.c.kind, n).group_by(rows.c.kind).order_by(n.desc(), rows.c.kind)
    column = GROUP_COLUMNS[by]
    query = select(column, n).select_from(Feedback)
    if by == "segment":
        query = query.outerjoin(Account, Account.id == Feedback.account_id)
    return query.where(*_conditions(filters)).group_by(column).order_by(n.desc(), column)


class SqlFeedReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        async with self._sessions() as session:
            rows: Sequence[Any] = (await session.execute(feed_query(filters, after, limit))).all()
            ids = [row[0] for row in rows]
            needs_of = await _need_facts(session, ids) if rows else {}
            states = {f.id: feedback_status(f) for f in await facts_in(session, ids)} if rows else {}
        return [
            FeedRow.model_validate(  # channel, kind and segment validated against the vocabulary
                {
                    "need_facts": needs_of.get(i, ()),
                    "status": states.get(i, "new"),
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

    async def claimed(self, ids: Sequence[int], at: datetime) -> dict[int, str]:
        return await SqlClaimStore(self._sessions).holders(ids, at) if ids else {}

    async def count(self, filters: FeedFilters) -> int:
        async with self._sessions() as session:
            return int((await session.execute(count_query(filters))).scalar_one())

    async def tally(self, filters: FeedFilters, by: CountGroup | None) -> FeedCount:
        """René's `count_feedback`: the total `/feed` shows for these filters (its own `count_query`), the
        distinct accounts, and the split by `by`; `count` statements only, no row fetched."""
        async with self._sessions() as session:
            total = int((await session.execute(count_query(filters))).scalar_one())
            accounts = int((await session.execute(accounts_count_query(filters))).scalar_one())
            rows = (await session.execute(grouped_count_query(filters, by))).tuples().all() if by else []
        return FeedCount(total, accounts, tuple((None if g is None else str(g), int(n)) for g, n in rows))

    async def accounts(self) -> list[AccountRow]:
        """The accounts a feed can be filtered on: the company, never a person (no contact is stored here)."""
        query = select(Account.id, Account.name, Account.segment).order_by(Account.id)
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        return [AccountRow.model_validate({"id": i, "name": n, "segment": str(s)}) for i, n, s in rows]

    async def themes_of(self, ids: Sequence[int]) -> dict[int, list[ThemeLink]]:
        query = (
            select(feedback_theme.c.feedback_id, Theme.id, theme_label())
            .join(Theme, Theme.id == feedback_theme.c.theme_id)
            .where(feedback_theme.c.feedback_id.in_(ids))
        )
        found: dict[int, list[ThemeLink]] = defaultdict(list)
        async with self._sessions() as session:
            for fid, tid, label in (await session.execute(query)).tuples():
                found[fid].append(ThemeLink(id=tid, label=label))
        return dict(found)

    async def requests_of(self, ids: Sequence[int]) -> dict[int, list[RequestLink]]:
        query = (
            select(Evidence.feedback_id, CustomerRequest.id, request_title(), CustomerRequest.kind)
            .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
            .where(Evidence.feedback_id.in_(ids))
            .order_by(Evidence.feedback_id, CustomerRequest.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples().all()
        found: dict[int, list[RequestLink]] = defaultdict(list)
        for fid, rid, title, kind in rows:
            found[fid].append(RequestLink.model_validate({"id": rid, "title": title, "kind": str(kind)}))
        return dict(found)


async def _need_facts(session: AsyncSession, ids: Sequence[int]) -> dict[int, tuple[NeedFacts, ...]]:
    """Each feedback's needs, kind and grounding, in reading order (none for a feedback of no need)."""
    query = (
        select(FeedbackNeed.feedback_id, FeedbackNeed.kind, FeedbackNeed.resolution)
        .where(FeedbackNeed.feedback_id.in_(ids))
        .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
    )
    found: dict[int, list[NeedFacts]] = defaultdict(list)
    for fid, kind, resolution in (await session.execute(query)).tuples():
        found[fid].append(facts_of(kind, resolution))
    return {fid: tuple(needs) for fid, needs in found.items()}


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
        since=period_start(at, days),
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
    me = acting_user()
    others = {i: who for i, who in (await reader.claimed(ids, at)).items() if who != me}
    band = rules.confidence.neutral_band
    items = [
        feed_item(
            r, themes.get(r.id, []), requests.get(r.id, []), index.refs_of(r.id), band, others.get(r.id)
        )
        for r in shown
    ]
    last = shown[-1] if shown and len(rows) > limit else None
    return FeedPage(
        items=items,
        next_cursor=Cursor(last.received_at, last.id).encode() if last else None,
        total=await reader.count(filters),
        backlog=backlog,
    )
