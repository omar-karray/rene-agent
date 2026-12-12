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
more than the total. A feedback backs one request per need it has placed (`requests`, a list). Each need
comes typed (`FeedNeed`), so the row can say which need went where: its sentence (the PO's if they corrected
it), its state by the guided analysis's own rule (`states.need_status`: placed, open, later, excluded),
grounding's verdict and the request it is in. The page's needs are one statement (`feed_needs_query`), never
one per row.
Nothing calls a model; every count is code. Text is customer data, returned as data (rule 11): the page shows
it as plain text. A flagged feedback (`suspicious_instruction`) is excerpted from its start, as the side sheet
does, and its needs are not returned: they were kept out of naming and scoring.

The work items come from the cached Plane snapshot, waited on at most `PLANE_WAIT_S`: without it the feed
still answers, with the links our database holds (`backlog: "unavailable"`).

**Flux as the PO's inbox** (design-2/flux/spec.md § 3 and § 6). Each row also says whether the acting person
has opened it (`seen`, `app/screens/seen.py`), and the page says what time it is on the demo clock (`now`), so
« il y a 2 h » is counted against `DEMO_NOW`, not the browser's clock. More filters, combined with the ones
above and counted by `total` under the same conditions:
- `view`: the inbox's quick views, « À lire » (`to_read`: not opened by the acting person), « Non analysés »
  (`unanalysed`: never read, a need to decide, or one « plus tard »; « hors analyse » is not), « Analysés »,
  « Signalés » (`flagged`: `suspicious_instruction`), « Tous » (`all`);
- `analysis` (repeatable): René's state, `unread`, `pending`, `partial`, `analysed`, `excluded`, by the SQL
  twin of `analysis.guided.states` (`facts.analysis_condition`), so pages and counts never diverge;
- `kind=mixed` beside the kinds (open needs of both kinds); `segment` (repeatable), `theme`, `account`;
- `flagged`, `seen`, `linked` (backs a request: an `evidence` row), `in_plane` (leads to a work item: the
  `BacklogIndex` ids, so it degrades with `backlog: "unavailable"`), `s1` (behind a bug request code triages
  S1: `screens.triage`, computed in Python, then `Feedback.id IN (...)`).

`GET /feed/counts` counts the views and every facet of the « Filtres » menu under the same filters, the view
left out (the web asks it once per filter change, not per view): `count(*) FILTER (WHERE ...)` per value, one
statement per facet, never rows counted in Python. A facet is counted without its own filter, so checking
« E-mail » still shows how many « Ticket Intake » there are.
"""

import base64
import binascii
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import ColumnElement, Select, func, literal_column, not_, or_, select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute

from app.activity.scope import acting_user
from app.analysis.guided.claims import SqlClaimStore
from app.analysis.guided.facts import analysis_condition, facts_in
from app.analysis.guided.states import NeedFacts as Standing
from app.analysis.guided.states import feedback_status, need_status
from app.analysis.need_reader import counts_under, facts_of, holds_mixed, kind_rows
from app.backlog.links import BacklogIndex, BacklogRef, LinkReader, get_link_reader
from app.backlog.routes import get_snapshot_cache
from app.backlog.snapshot import PLANE_WAIT_S, SnapshotCache
from app.changes.shown import request_title, theme_label
from app.changes.written_by import Written, read_written, written_by
from app.db.models import Account, CustomerRequest, Evidence, Feedback, FeedbackNeed, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.changes import need_key, shown
from app.domain.needs import NeedFacts, feedback_kinds, is_mixed
from app.domain.vocabulary import (
    ANALYSIS_STATES,
    CHANNELS,
    FEEDBACK_KINDS,
    SEGMENTS,
    AnalysisState,
    Channel,
    FeedbackKind,
    FeedbackStatus,
    NeedKind,
    NeedStatus,
    Resolution,
    Segment,
    WrittenBy,
)
from app.prioritization.rules.scoring import sentiment_class
from app.screens.catalog import Now, Rules, excerpt
from app.screens.feedback import RequestLink, SentimentView, ThemeLink
from app.screens.seen import Marks, seen_condition
from app.screens.triage import SqlTriageReader, build_triage, feedback_behind, get_triage_rules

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


class NeedRow(_Row):
    """One need of the feedback as the database holds it (`feedback_need`), with the request it is in."""

    position: int  # its place in the reading, from 0
    kind: NeedKind
    statement: str  # the PO's sentence when they corrected it (`po_statement`), else René's
    statement_by: WrittenBy | None = None  # who wrote it (`changes/written_by.py`); None: the analysis's own
    resolution: Resolution | None  # grounding's verdict; None: not grounded yet
    later: bool  # « Plus tard » (`later_at`)
    excluded: bool  # « Sans suite » (`excluded_at`)
    request: RequestLink | None  # the request it is in; None: not placed


class FeedRow(_Row):
    id: int
    channel: Channel
    received_at: datetime
    text: str
    key_quote: str | None
    kind: FeedbackKind | None
    urgency: int | None
    sentiment: float | None
    suspicious: bool
    internal_author: bool
    analysed: bool
    account: AccountRow | None
    needs: tuple[NeedRow, ...] = ()  # in reading order (v2); none: no need, or a reading from before v2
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


# The inbox's quick views (spec § 3): « À lire », « Non analysés », « Analysés », « Signalés », « Tous »
FeedView = Literal["to_read", "unanalysed", "analysed", "flagged", "all"]
FEED_VIEWS: tuple[FeedView, ...] = ("to_read", "unanalysed", "analysed", "flagged", "all")
MIXED = "mixed"  # `kind=mixed`: open needs of both kinds (`needs.is_mixed`), beside the stored kinds
KindParam = FeedbackKind | Literal["mixed"]


@dataclass(frozen=True)
class Membership:
    """A filter on a set of feedback ids code computed (in Plane, behind an S1 bug): in it, or out of it."""

    ids: frozenset[int]
    member: bool


@dataclass(frozen=True)
class FeedFilters:
    channels: tuple[Channel, ...] = ()
    kinds: tuple[FeedbackKind, ...] = ()
    mixed: bool = False  # or a mixed feedback (with `kinds`: any of them)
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
    # Flux as the PO's inbox (spec § 3): its segment filter is repeatable (`segment` above is René's count's)
    segments: tuple[Segment, ...] = ()
    analysis: tuple[AnalysisState, ...] = ()  # René's state, any of them
    flagged: bool | None = None  # `suspicious_instruction`
    linked: bool | None = None  # backs a request (an `evidence` row)
    in_plane: Membership | None = None  # leads to a work item (`BacklogIndex.feedback_in_plane`)
    s1: Membership | None = None  # behind a bug request code triages S1
    view: FeedView | None = None
    reader: str | None = None  # the person `seen` and the « À lire » view read for (`acting_user`)
    seen: bool | None = None  # opened by `reader`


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

    async def tally_cases(self, filters: FeedFilters, cases: "Cases") -> dict[str, int]:
        """How many feedback matching `filters` fall in each case (`tally_query`), by the case's key."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class FeedAccount(BaseModel):
    id: str
    name: str
    segment: Segment


class FeedNeed(BaseModel):
    """One need of the row and where it stands, so the row can say which need went where: its sentence
    (AI-produced, or the PO's), its state by code (`states.need_status`: placed, open, later, excluded),
    grounding's verdict (an open need the documentation answers, `exists` or `shipped`, waits on no one) and
    the request it is in."""

    position: int  # from 0, in reading order
    statement: str
    statement_by: WrittenBy | None = None  # « rene », « po », None: the analysis's own words
    state: NeedStatus
    resolution: Resolution | None
    request: RequestLink | None  # set exactly when `state` is `placed`


class Reading(BaseModel):
    """What René read in the feedback at extraction, as stored (AI-produced)."""

    analysed: bool  # False: not analysed yet, every field below is empty
    kind: FeedbackKind | None
    # Every kind it counts under: its own, then its open needs' (`kind=` matches any).
    kinds: list[FeedbackKind]
    mixed: bool  # open needs of both kinds: a feature asked and a defect reported at once
    urgency: int | None  # 1..3
    sentiment: SentimentView | None
    needs: list[FeedNeed]  # in reading order; empty for a flagged feedback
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
    seen: bool = False  # the acting person opened it (the « ouvert » mark, `app/screens/seen.py`)
    themes: list[ThemeLink]
    requests: list[RequestLink]  # by id (its evidence); empty: none yet. Each placed need names its own.
    backlog_refs: list[BacklogRef]


class FeedPage(BaseModel):
    items: list[FeedItem]
    next_cursor: str | None  # None: the last page
    total: int  # rows matching the filters, all pages
    backlog: Literal["ok", "unavailable"]  # unavailable: comment and intake links to Plane are missing
    now: datetime  # the demo clock (`DEMO_NOW`, rule 13): what « il y a 2 h » counts from


class BoolCount(BaseModel):
    true: int
    false: int


class FeedFacets(BaseModel):
    """The « Filtres » menu's counts, each facet without its own filter (`facet_cases`)."""

    channel: dict[Channel, int]
    kind: dict[KindParam, int]  # a feedback counts under every kind it carries: the kinds add up to more
    segment: dict[Segment, int]
    analysis: dict[AnalysisState, int]
    linked: BoolCount
    in_plane: BoolCount
    s1: int


class FeedCounts(BaseModel):
    views: dict[FeedView, int]
    facets: FeedFacets


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def feed_need(need: NeedRow) -> FeedNeed:
    """A need as the row shows it, its state said by the guided analysis's own rule."""
    standing = Standing(
        request_id=None if need.request is None else need.request.id,
        later=need.later,
        excluded=need.excluded,
        resolution=need.resolution,
    )
    return FeedNeed(
        position=need.position,
        statement=need.statement,
        statement_by=need.statement_by,
        state=need_status(standing),
        resolution=need.resolution,
        request=need.request,
    )


def feed_item(
    row: FeedRow,
    themes: Sequence[ThemeLink],
    requests: Sequence[RequestLink],
    refs: Sequence[BacklogRef],
    neutral_band: float,
    claimed_by: str | None = None,
    seen: bool = False,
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
            needs=[] if flagged else [feed_need(n) for n in sorted(row.needs, key=lambda n: n.position)],
            key_quote=None if flagged else row.key_quote,
            suspicious_instruction=flagged,
        ),
        status=row.status,
        claimed_by=claimed_by,
        seen=seen,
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
    if filters.kinds and filters.mixed:
        conditions.append(or_(counts_under(filters.kinds), holds_mixed()))
    elif filters.kinds:
        conditions.append(counts_under(filters.kinds))  # its own kind, or an open need's
    elif filters.mixed:
        conditions.append(holds_mixed())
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
    return conditions + _inbox_conditions(filters)


def _inbox_conditions(filters: FeedFilters) -> list[ColumnElement[bool]]:
    """Flux as the PO's inbox (spec § 3): each a condition on `feedback`, the other tables as subqueries."""
    conditions: list[ColumnElement[bool]] = []
    if filters.segments:
        conditions.append(
            Feedback.account_id.in_(select(Account.id).where(Account.segment.in_(filters.segments)))
        )
    if filters.analysis:
        conditions.append(or_(*(analysis_condition(state) for state in filters.analysis)))
    if filters.flagged is not None:
        conditions.append(_flagged() if filters.flagged else not_(_flagged()))
    if filters.linked is not None:
        conditions.append(_linked() if filters.linked else not_(_linked()))
    for membership in (filters.in_plane, filters.s1):
        if membership is not None:
            within = Feedback.id.in_(sorted(membership.ids))
            conditions.append(within if membership.member else not_(within))
    if filters.seen is not None:
        opened = seen_condition(filters.reader or "")
        conditions.append(opened if filters.seen else not_(opened))
    if filters.view is not None:
        conditions.append(view_condition(filters.view, filters.reader or ""))
    return conditions


def _flagged() -> ColumnElement[bool]:
    return Feedback.suspicious_instruction.is_(True)


def _linked() -> ColumnElement[bool]:
    return Feedback.id.in_(select(Evidence.feedback_id))


def view_condition(view: FeedView, person: str) -> ColumnElement[bool]:
    """One quick view of the inbox, for `person` (« À lire » is theirs)."""
    if view == "to_read":
        return not_(seen_condition(person))
    if view == "unanalysed":  # R0, R1, R2: « hors analyse » is not waiting on anyone
        return or_(*(analysis_condition(state) for state in ("unread", "pending", "partial")))
    if view == "analysed":
        return analysis_condition("analysed")
    if view == "flagged":
        return _flagged()
    return true()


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


# ── Counts of the inbox (`GET /feed/counts`) ───────────────────────────────────────────────────────

Cases = Mapping[str, ColumnElement[bool]]  # a key → the condition it counts
Facet = Literal["channel", "kind", "segment", "analysis", "linked", "in_plane", "s1"]
FACETS: tuple[Facet, ...] = ("channel", "kind", "segment", "analysis", "linked", "in_plane", "s1")


def tally_query(filters: FeedFilters, cases: Cases) -> Select[Any]:
    """One row: per case, how many feedback match `filters` and the case (`count(*) FILTER (WHERE …)`)."""
    counts: list[ColumnElement[Any]] = [func.count().filter(condition) for condition in cases.values()]
    return select(*counts).select_from(Feedback).where(*_conditions(filters))


def view_cases(person: str) -> dict[str, ColumnElement[bool]]:
    return {view: view_condition(view, person) for view in FEED_VIEWS}


def without(filters: FeedFilters, facet: Facet) -> FeedFilters:
    """The filters minus `facet`'s own: a facet's values are counted as if none of them were checked."""
    cleared: dict[Facet, dict[str, Any]] = {
        "channel": {"channels": ()},
        "kind": {"kinds": (), "mixed": False},
        "segment": {"segments": ()},
        "analysis": {"analysis": ()},
        "linked": {"linked": None},
        "in_plane": {"in_plane": None},
        "s1": {"s1": None},
    }
    return replace(filters, **cleared[facet])


def facet_cases(facet: Facet, in_plane: frozenset[int], s1: frozenset[int]) -> dict[str, ColumnElement[bool]]:
    """A facet's values, each as the condition its checkbox adds (`_conditions`), by the value's key."""
    if facet == "channel":
        return {c: Feedback.channel == c for c in CHANNELS}
    if facet == "kind":
        return {k: counts_under((k,)) for k in FEEDBACK_KINDS} | {MIXED: holds_mixed()}
    if facet == "segment":
        return {s: Feedback.account_id.in_(select(Account.id).where(Account.segment == s)) for s in SEGMENTS}
    if facet == "analysis":
        return {state: analysis_condition(state) for state in ANALYSIS_STATES}
    if facet == "linked":
        return {"true": _linked(), "false": not_(_linked())}
    if facet == "in_plane":
        within = Feedback.id.in_(sorted(in_plane))
        return {"true": within, "false": not_(within)}
    return {"true": Feedback.id.in_(sorted(s1))}


def feed_counts(views: Mapping[str, int], facets: Mapping[Facet, Mapping[str, int]]) -> FeedCounts:
    """The counts as `/feed/counts` answers them (vocabularies validated)."""
    return FeedCounts.model_validate(
        {
            "views": dict(views),
            "facets": {facet: dict(facets[facet]) for facet in FACETS if facet != "s1"}
            | {"s1": facets["s1"]["true"]},
        }
    )


class SqlFeedReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def page(self, filters: FeedFilters, after: Cursor | None, limit: int) -> list[FeedRow]:
        async with self._sessions() as session:
            rows: Sequence[Any] = (await session.execute(feed_query(filters, after, limit))).all()
            ids = [row[0] for row in rows]
            needs_of = await _needs_of(session, ids) if rows else {}
            states = {f.id: feedback_status(f) for f in await facts_in(session, ids)} if rows else {}
        return [
            FeedRow.model_validate(  # channel, kind and segment validated against the vocabulary
                {
                    "needs": needs_of.get(i, ()),
                    "need_facts": tuple(facts_of(n.kind, n.resolution) for n in needs_of.get(i, ())),
                    "status": states.get(i, "new"),
                    "id": i,
                    "channel": str(channel),
                    "received_at": at,
                    "text": text,
                    "key_quote": quote,
                    "kind": None if kind is None else str(kind),
                    "urgency": urgency,
                    "sentiment": sentiment,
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

    async def tally_cases(self, filters: FeedFilters, cases: Cases) -> dict[str, int]:
        if not cases:
            return {}
        async with self._sessions() as session:
            row = (await session.execute(tally_query(filters, cases))).one()
        return {key: int(n) for key, n in zip(cases, row, strict=True)}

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


def feed_needs_query(ids: Sequence[int]) -> Select[*tuple[Any, ...]]:
    """The needs of the page's feedback, one statement for the whole page, by feedback then position: each
    with the facts its state is read from and the request it is in (its title as shown, the PO's first)."""
    return (
        select(
            FeedbackNeed.feedback_id,
            FeedbackNeed.position,
            FeedbackNeed.kind,
            FeedbackNeed.id,
            FeedbackNeed.statement,
            FeedbackNeed.po_statement,  # the PO's words, shown in place of René's when set
            FeedbackNeed.resolution,
            FeedbackNeed.later_at.is_not(None),
            FeedbackNeed.excluded_at.is_not(None),
            CustomerRequest.id,
            request_title(),
            CustomerRequest.kind,
        )
        .outerjoin(CustomerRequest, CustomerRequest.id == FeedbackNeed.request_id)
        .where(FeedbackNeed.feedback_id.in_(sorted(ids)))
        .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
    )


def need_rows(
    rows: Iterable[Sequence[Any]], written: Mapping[str, list[Written]] | None = None
) -> dict[int, tuple[NeedRow, ...]]:
    """`feed_needs_query`'s rows, by feedback, in its order: each sentence as shown (the PO's first) and who
    wrote it (`written`, the change log's words; None: not read). The columns' StrEnums are read as their
    values (their CHECKs hold the vocabulary)."""
    found: dict[int, list[NeedRow]] = defaultdict(list)
    for fid, position, kind, nid, generated, own, resolution, later, excluded, rid, title, rkind in rows:
        link = {"id": rid, "title": title, "kind": str(rkind)}
        request = None if rid is None else RequestLink.model_validate(link)
        found[fid].append(
            NeedRow.model_validate(
                {
                    "position": position,
                    "kind": str(kind),
                    "statement": shown(own, generated),
                    "statement_by": None
                    if written is None
                    else written_by(written.get(need_key(nid), []), generated, own),
                    "resolution": None if resolution is None else str(resolution),
                    "later": bool(later),
                    "excluded": bool(excluded),
                    "request": request,
                }
            )
        )
    return {fid: tuple(needs) for fid, needs in found.items()}


async def _needs_of(session: AsyncSession, ids: Sequence[int]) -> dict[int, tuple[NeedRow, ...]]:
    rows = (await session.execute(feed_needs_query(ids))).all()
    return need_rows(rows, await read_written(session))  # who wrote each sentence: one query for the page


def get_feed_reader() -> FeedReader:
    return SqlFeedReader(get_sessionmaker())


Reader = Annotated[FeedReader, Depends(get_feed_reader)]
Links = Annotated[LinkReader, Depends(get_link_reader)]
Cache = Annotated[SnapshotCache, Depends(get_snapshot_cache)]


@dataclass(frozen=True)
class FeedParams:
    """The filters `/feed` and `/feed/counts` read from the query string, as given."""

    channel: tuple[Channel, ...]
    kind: tuple[KindParam, ...]
    days: int | None
    q: str | None
    backlog_item: str | None
    theme: int | None
    segment: tuple[Segment, ...]
    account: str | None
    analysis: tuple[AnalysisState, ...]
    flagged: bool | None
    seen: bool | None
    linked: bool | None
    in_plane: bool | None
    s1: bool | None
    view: FeedView | None


def feed_params(
    channel: Annotated[list[Channel] | None, Query()] = None,
    kind: Annotated[list[KindParam] | None, Query()] = None,
    days: Annotated[int | None, Query(ge=1, le=MAX_DAYS)] = None,
    q: Annotated[str | None, Query(max_length=MAX_QUERY_CHARS)] = None,
    backlog_item: Annotated[str | None, Query(max_length=64)] = None,
    theme: Annotated[int | None, Query(ge=1)] = None,
    segment: Annotated[list[Segment] | None, Query()] = None,
    account: Annotated[str | None, Query(max_length=16)] = None,
    analysis: Annotated[list[AnalysisState] | None, Query()] = None,
    flagged: bool | None = None,
    seen: bool | None = None,
    linked: bool | None = None,
    in_plane: bool | None = None,
    s1: bool | None = None,
    view: FeedView | None = None,
) -> FeedParams:
    return FeedParams(
        channel=tuple(channel or ()),
        kind=tuple(kind or ()),
        days=days,
        q=(q or "").strip() or None,
        backlog_item=backlog_item,
        theme=theme,
        segment=tuple(segment or ()),
        account=account,
        analysis=tuple(analysis or ()),
        flagged=flagged,
        seen=seen,
        linked=linked,
        in_plane=in_plane,
        s1=s1,
        view=view,
    )


Params = Annotated[FeedParams, Depends(feed_params)]


def feed_filters(
    params: FeedParams,
    at: datetime,
    person: str,
    index: BacklogIndex,
    s1_ids: frozenset[int] | None,
) -> FeedFilters:
    """The reader's filters from the query string: the demo clock's period, the work items' and the triage's
    ids resolved by the caller (`s1_ids` is None when `s1` is not asked)."""
    in_plane = index.feedback_in_plane() if params.in_plane is not None else frozenset[int]()
    return FeedFilters(
        channels=params.channel,
        kinds=tuple(k for k in params.kind if k != MIXED),  # type: ignore[misc]  # `mixed` is apart
        mixed=MIXED in params.kind,
        since=period_start(at, params.days),
        q=params.q,
        ids=frozenset(index.feedback_of(params.backlog_item)) if params.backlog_item else None,
        theme_id=params.theme,
        account_id=params.account,
        segments=params.segment,
        analysis=params.analysis,
        flagged=params.flagged,
        linked=params.linked,
        in_plane=None if params.in_plane is None else Membership(in_plane, params.in_plane),
        s1=None if params.s1 is None or s1_ids is None else Membership(s1_ids, params.s1),
        view=params.view,
        reader=person if params.seen is not None or params.view == "to_read" else None,  # none read: none set
        seen=params.seen,
    )


class S1Feedback(Protocol):
    async def __call__(self, at: datetime) -> frozenset[int]:
        """The bug reports behind every bug request code triages S1 at `at` (`GET /triage`'s own reading)."""
        ...


class SqlS1Feedback:
    """Reads the triage only when called: `/feed` asks it for the `s1` filter alone."""

    async def __call__(self, at: datetime) -> frozenset[int]:
        reader = SqlTriageReader(get_sessionmaker())
        views = build_triage(await reader.bugs(), await reader.reports(), get_triage_rules(), at)
        return feedback_behind(views, "S1")


def get_s1_feedback() -> S1Feedback:
    return SqlS1Feedback()


S1 = Annotated[S1Feedback, Depends(get_s1_feedback)]


@router.get("/feed")
async def feed(
    reader: Reader,
    links: Links,
    cache: Cache,
    rules: Rules,
    marks: Marks,
    behind_s1: S1,
    at: Now,
    params: Params,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
) -> FeedPage:
    """Every feedback, newest first, with René's reading, the work items it leads to and the acting person's
    « ouvert » mark."""
    try:
        after = Cursor.decode(cursor) if cursor else None
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    snapshot = await cache.within(PLANE_WAIT_S)
    index = BacklogIndex(snapshot, await links.link_rows())
    me = acting_user()
    s1_ids = await behind_s1(at) if params.s1 is not None else None
    filters = feed_filters(params, at, me, index, s1_ids)
    backlog: Literal["ok", "unavailable"] = "ok" if snapshot is not None else "unavailable"
    if filters.ids is not None and not filters.ids:
        return FeedPage(items=[], next_cursor=None, total=0, backlog=backlog, now=at)
    rows = await reader.page(filters, after, limit + 1)  # one more says whether a next page exists
    shown = rows[:limit]
    ids = [r.id for r in shown]
    themes = await reader.themes_of(ids) if ids else {}
    requests = await reader.requests_of(ids) if ids else {}
    others = {i: who for i, who in (await reader.claimed(ids, at)).items() if who != me}
    opened = await marks.among(me, ids)
    band = rules.confidence.neutral_band
    items = [
        feed_item(
            r,
            themes.get(r.id, []),
            requests.get(r.id, []),
            index.refs_of(r.id),
            band,
            others.get(r.id),
            seen=r.id in opened,
        )
        for r in shown
    ]
    last = shown[-1] if shown and len(rows) > limit else None
    return FeedPage(
        items=items,
        next_cursor=Cursor(last.received_at, last.id).encode() if last else None,
        total=await reader.count(filters),
        backlog=backlog,
        now=at,
    )


@router.get("/feed/counts")
async def feed_view_counts(
    reader: Reader,
    links: Links,
    cache: Cache,
    behind_s1: S1,
    at: Now,
    params: Params,
) -> FeedCounts:
    """The inbox's counts under the filters, the view left out: each quick view, and each value of the
    « Filtres » menu's facets, every one a SQL count."""
    index = BacklogIndex(await cache.within(PLANE_WAIT_S), await links.link_rows())
    s1_ids = await behind_s1(at)
    me = acting_user()
    filters = replace(feed_filters(params, at, me, index, s1_ids), view=None)
    in_plane = index.feedback_in_plane()
    views = await reader.tally_cases(filters, view_cases(me))
    facets = {
        facet: await reader.tally_cases(without(filters, facet), facet_cases(facet, in_plane, s1_ids))
        for facet in FACETS
    }
    return feed_counts(views, facets)
