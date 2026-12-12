"""Read endpoints for the product screens (T4.5, with T7.0): the themes and the requests.

- `GET /themes`: every theme, largest first, with its counts (distinct feedback, distinct accounts, feedback
  per channel, sentiment sides), its trend on the demo clock (the last 14 days against the 14 before, `spike`
  when it rises sharply: `domain/trends.py`, T4.3, ADR-041) and its last 8 weeks for the sparkline (T7.1), its
  requests (`requests`: at most one per kind, the feature request first, TU.8) and up to three quotes, the
  members closest to the theme's centroid first (as v1's stories ordered evidence). A member
  flagged `suspicious_instruction` (signal #7, TT.2) is never quoted: it is listed apart in `flagged` with its
  whole text, line breaks kept, because its key quote is the harmless part and the PO must see what was said
  to the AI. That text is read by the PO only, never by a model, and it may carry the sender's signature; no
  author field (name, e-mail) is ever returned.
- `GET /themes/{id}` (TU.3): one theme, the same view as in the list (built by the same `build_themes`), for
  the theme's own page; its requests are `requests` (id, title, kind…), empty when it has none. 404 if
  unknown.
- `GET /requests`: the requests, for the story editor's picker and the Demandes catalogue (TU.7).
  A `bug` request is listed with its kind: the stories graph refuses it (422), the page marks it as not
  draftable. Each carries its evidence count and the distinct accounts behind that evidence (`accounts`,
  TU.7: the catalogue's default order), and the bug reports among that evidence with their accounts
  (`bug_reports`, `bug_accounts`, TU.8: in a feature request, the reports too few to make a bug request of
  their own, set aside from RICE), counted by SQL, never by a model.
- `generated_by` (the « IA » chip, `app/screens/provenance.py`): a theme's label, summary and problem are
  written once, by `name_themes` in the run that created it (`first_run_id`; a later run only adds members and
  moves the centroid, `last_run_id`); a request's title and description by `write_requests` in its
  `first_run_id` (null when none was recorded). The runs of a page are read in one query.
- `title_by` (owner, 2026-12-12: whoever wrote the final words): who wrote the title or label shown, « rene »
  (René's card applied as he wrote it), « po » (the PO's own, or René's card edited first) or null (the
  analysis's own, no change), derived from the change log (`app/changes/written_by.py`), one query per read.

The reader returns rows; counting and quote selection are plain Python here (hard rule 1), so the offline
tests fake the reader and still exercise them.
"""

from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from functools import lru_cache
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import evidence_kind_sql, need_views, request_need_counts
from app.analysis.views import NeedView
from app.changes.written_by import read_written, written_by
from app.core.clock import now
from app.core.settings import get_settings
from app.db.models import Account, CustomerRequest, Evidence, Feedback, FeedbackKind, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.changes import request_key, shown, theme_key
from app.domain.requests import matched_ref
from app.domain.trends import trend, weekly
from app.domain.vocabulary import WrittenBy
from app.prioritization.rules.scoring import ScoringRules, sentiment_class
from app.screens.provenance import GeneratedBy, RunRow, generated_by, load_runs
from app.seed.world import load_world

router = APIRouter(tags=["catalog"])

THEME_PROMPTS = ("name_themes",)  # label, summary, user problem
REQUEST_PROMPTS = ("write_requests",)  # title, description

MAX_QUOTES = 3
EXCERPT_CHARS = 200  # a member with no key quote is quoted by the start of its text, cut on a word
# A flagged member's text is shown whole up to this; the dataset's longest text is 1 534 characters.
FLAGGED_CHARS = 2_000

Channel = Literal["email", "intake", "comment", "inapp"]
Segment = Literal["smb", "mid", "enterprise"]
RequestKind = Literal["feature", "bug"]
RequestStatus = Literal["new", "matched", "in_backlog"]


# ── Rows, as the reader returns them ────────────────────────────────────────────────────────────────


class _Row(BaseModel):
    model_config = ConfigDict(frozen=True)


class ThemeRow(_Row):
    id: int
    label: str  # as shown: the PO's own label when she set one (`domain.changes.shown`)
    generated_label: str | None = None  # the generated label, when the PO's stands in its place
    title_by: WrittenBy | None = None  # who wrote the label (`changes/written_by.py`); None: the analysis
    summary: str
    user_problem: str  # the first of `user_problems`
    user_problems: list[str] | None = None  # 1-4 customer problems; None for a theme named before v2
    first_run_id: int  # the run that named it: its text is never rewritten after


class MemberRow(_Row):
    """One feedback of a theme: what the counts and the quotes need, never its author."""

    theme_id: int
    feedback_id: int
    channel: Channel
    account_id: str | None  # None: an author of no account (ADR-027), not counted as an account
    segment: Segment | None
    key_quote: str | None
    text: str
    suspicious: bool
    received_at: datetime  # when the customer wrote it: the trend counts it
    sentiment: float | None = None  # -1..1 from extraction; None until the feedback is analysed


class RequestRow(_Row):
    id: int
    title: str  # as shown: the PO's own title when she set one (`domain.changes.shown`)
    generated_title: str | None = None  # the generated title, when the PO's stands in its place
    title_by: WrittenBy | None = None  # who wrote the title (`changes/written_by.py`); None: the analysis
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
    accounts: int  # distinct accounts among the evidence's authors (an author of no account is not counted)
    bug_reports: int = 0  # evidence of kind `bug`, flagged items excluded (TU.8)
    bug_accounts: int = 0  # distinct accounts behind those reports
    backlog_match: Mapping[str, Any] | None  # `analysis.requests.match.BacklogMatch` as stored
    first_run_id: int | None  # the run that wrote it; None when none was recorded


class CatalogReader(Protocol):
    async def themes(self) -> list[ThemeRow]: ...

    async def members(self) -> list[MemberRow]:
        """Every theme member, each theme's members closest to its centroid first."""
        ...

    async def requests(self) -> list[RequestRow]: ...

    async def runs(self, ids: Collection[int | None]) -> dict[int, RunRow]:
        """The runs of these ids, by id (one query): what `generated_by` names."""
        ...

    async def needs_of_request(self, request_id: int) -> list[NeedView]:
        """The needs it groups (analysis v2), by feedback then position; empty for a request made before."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class RequestLink(BaseModel):
    id: int
    title: str
    title_by: WrittenBy | None = None  # who wrote the title: « rene », « po », None (the analysis's own)
    kind: RequestKind
    status: RequestStatus
    matched_ref: str | None  # the Plane work item it matches, e.g. "CAD-7"; None: a new need
    generated_by: GeneratedBy | None = None  # the run that wrote its title and description


class Quote(BaseModel):
    feedback_id: int
    text: str  # the key quote, or the start of the text
    channel: Channel
    segment: Segment | None


class TrendView(BaseModel):
    recent: int  # feedback of the last 14 days (demo clock)
    previous: int  # feedback of the 14 days before
    spike: bool
    weeks: list[int]  # feedback per week, the last 8 weeks, oldest first: the last two sum to `recent`


class SentimentView(BaseModel):
    """The members on each side of the neutral band (`ScoringRules.confidence.neutral_band`, the band
    Confidence reads). A flagged member counts here like any member: its sentiment is the customer's, read
    once by extraction; it is only kept out of scoring. The four counts sum to the theme's `size`."""

    negative: int
    neutral: int
    positive: int
    unknown: int  # not analysed yet


class ThemeView(BaseModel):
    id: int
    label: str  # the PO's own label when she set one, else the generated one
    generated_label: str | None = None  # the generated label, when the PO's stands in its place (ADR-063)
    title_by: WrittenBy | None = None  # who wrote the label: « rene », « po », None (the analysis's own)
    summary: str
    user_problem: str  # the first of `user_problems`, kept for older readers
    # Every customer problem the analysis named (1-4); left out: the single `user_problem` (named before v2).
    user_problems: list[str] = Field(default_factory=list)
    size: int  # distinct feedback
    accounts: int  # distinct accounts among them
    channels: dict[str, int]  # feedback per channel
    trend: TrendView
    sentiment: SentimentView
    requests: list[RequestLink]  # the feature requests first, then by id (v2: many of each); empty: none yet
    quotes: list[Quote]
    flagged: list[Quote]  # members flagged `suspicious_instruction`: counted in `size`, never scored (TT.2)
    generated_by: GeneratedBy | None = None  # the run that named it (label, summary, user problem)

    @model_validator(mode="after")
    def _problems(self) -> "ThemeView":
        if not self.user_problems:
            self.user_problems = [self.user_problem]
        return self


class RequestView(BaseModel):
    id: int
    title: str  # the PO's own title when she set one, else the generated one
    generated_title: str | None = None  # the generated title, when the PO's stands in its place (ADR-063)
    title_by: WrittenBy | None = None  # who wrote the title: « rene », « po », None (the analysis's own)
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
    accounts: int  # distinct accounts behind its evidence
    bug_reports: int  # bug reports in its evidence (a bug request: its reports; a feature: set aside, TU.8)
    bug_accounts: int  # distinct accounts behind them
    matched_ref: str | None
    generated_by: GeneratedBy | None = None  # the run that wrote its title and description


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


def excerpt(text: str, limit: int = EXCERPT_CHARS) -> str:
    flat = " ".join(text.split())
    if len(flat) <= limit:
        return flat
    cut = flat[:limit].rsplit(" ", 1)[0]
    return f"{cut}…"


def _quotes(members: Sequence[MemberRow]) -> list[Quote]:
    """The first quotable members, in the reader's order (closest to the centroid first)."""
    quotable = [m for m in members if not m.suspicious]
    return [
        Quote(
            feedback_id=m.feedback_id,
            text=m.key_quote or excerpt(m.text),
            channel=m.channel,
            segment=m.segment,
        )
        for m in quotable[:MAX_QUOTES]
    ]


def _flagged(members: Sequence[MemberRow]) -> list[Quote]:
    """The flagged members, whole (bounded): what the PO must see of a text addressed to an AI."""
    return [
        Quote(
            feedback_id=m.feedback_id,
            text=m.text if len(m.text) <= FLAGGED_CHARS else f"{m.text[:FLAGGED_CHARS].rstrip()}…",
            channel=m.channel,
            segment=m.segment,
        )
        for m in members
        if m.suspicious
    ]


def request_provenance(row: RequestRow, runs: Mapping[int, RunRow]) -> GeneratedBy | None:
    run = None if row.first_run_id is None else runs.get(row.first_run_id)
    return generated_by(run, REQUEST_PROMPTS)


def request_view(row: RequestRow, runs: Mapping[int, RunRow]) -> RequestView:
    return RequestView(
        id=row.id,
        title=row.title,
        generated_title=row.generated_title,
        title_by=row.title_by,
        description=row.description,
        kind=row.kind,
        status=row.status,
        theme_id=row.theme_id,
        evidence_count=row.evidence_count,
        accounts=row.accounts,
        bug_reports=row.bug_reports,
        bug_accounts=row.bug_accounts,
        matched_ref=matched_ref(row.backlog_match),
        generated_by=request_provenance(row, runs),
    )


def request_link(row: RequestRow, runs: Mapping[int, RunRow]) -> RequestLink:
    return RequestLink(
        id=row.id,
        title=row.title,
        title_by=row.title_by,
        kind=row.kind,
        status=row.status,
        matched_ref=matched_ref(row.backlog_match),
        generated_by=request_provenance(row, runs),
    )


def requests_by_theme(requests: Sequence[RequestRow]) -> dict[int, list[RequestRow]]:
    """Each theme's requests, the feature request first (then by id): what a theme card lists."""
    grouped: dict[int, list[RequestRow]] = defaultdict(list)
    for r in sorted(requests, key=lambda r: (r.kind != "feature", r.id)):
        if r.theme_id is not None:
            grouped[r.theme_id].append(r)
    return grouped


def sentiment_view(members: Sequence[MemberRow], neutral_band: float) -> SentimentView:
    sides = Counter(
        "unknown" if m.sentiment is None else sentiment_class(m.sentiment, neutral_band) for m in members
    )
    return SentimentView(
        negative=sides["negative"],
        neutral=sides["neutral"],
        positive=sides["positive"],
        unknown=sides["unknown"],
    )


def build_themes(
    themes: Sequence[ThemeRow],
    members: Sequence[MemberRow],
    requests: Sequence[RequestRow],
    at: datetime,
    neutral_band: float,
    runs: Mapping[int, RunRow] | None = None,
) -> list[ThemeView]:
    """The theme cards. `runs` (by id) fill `generated_by`; None for the callers that only read the counts
    (Insights, the home digest, the chat's tool), whose views then carry no provenance."""
    known: Mapping[int, RunRow] = runs or {}
    by_theme: dict[int, list[MemberRow]] = defaultdict(list)
    for m in members:
        by_theme[m.theme_id].append(m)
    requests_of = requests_by_theme(requests)
    views = []
    for theme in themes:
        mine = by_theme[theme.id]
        distinct = list({m.feedback_id: m for m in mine}.values())  # a feedback counts once per theme
        dates = [m.received_at for m in distinct]
        rising = trend(dates, at)
        views.append(
            ThemeView(
                id=theme.id,
                label=theme.label,
                generated_label=theme.generated_label,
                title_by=theme.title_by,
                summary=theme.summary,
                user_problem=theme.user_problem,
                user_problems=theme.user_problems or [],
                size=len(distinct),
                accounts=len({m.account_id for m in distinct if m.account_id is not None}),
                channels=dict(Counter(m.channel for m in distinct).most_common()),
                trend=TrendView(
                    recent=rising.recent,
                    previous=rising.previous,
                    spike=rising.spike,
                    weeks=list(weekly(dates, at)),
                ),
                sentiment=sentiment_view(distinct, neutral_band),
                requests=[request_link(r, known) for r in requests_of.get(theme.id, [])],
                quotes=_quotes(mine),
                flagged=_flagged(distinct),
                generated_by=generated_by(known.get(theme.first_run_id), THEME_PROMPTS),
            )
        )
    return sorted(views, key=lambda v: (-v.size, v.id))


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


class SqlCatalogReader:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def themes(self) -> list[ThemeRow]:
        async with self._sessions() as session:
            query = select(
                Theme.id,
                Theme.label,
                Theme.po_label,
                Theme.summary,
                Theme.user_problem,
                Theme.user_problems,
                Theme.first_run_id,
            ).order_by(Theme.id)
            rows = list((await session.execute(query)).tuples())
            written = await read_written(session)
            return [
                ThemeRow(
                    id=i,
                    label=shown(own, label),
                    generated_label=None if own is None else label,
                    title_by=written_by(written.get(theme_key(i), []), label, own),
                    summary=s,
                    user_problem=p,
                    user_problems=ps,
                    first_run_id=r,
                )
                for i, label, own, s, p, ps, r in rows
            ]

    async def members(self) -> list[MemberRow]:
        query = (
            select(
                feedback_theme.c.theme_id,
                Feedback.id,
                Feedback.channel,
                Feedback.account_id,
                Account.segment,
                Feedback.key_quote,
                Feedback.raw_text,
                Feedback.suspicious_instruction,
                Feedback.received_at,
                Feedback.sentiment,
            )
            .join(Feedback, Feedback.id == feedback_theme.c.feedback_id)
            .join(Theme, Theme.id == feedback_theme.c.theme_id)
            .outerjoin(Account, Account.id == Feedback.account_id)
            .order_by(
                feedback_theme.c.theme_id, Feedback.embedding.cosine_distance(Theme.centroid), Feedback.id
            )
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [  # channel and segment validated against the vocabulary (the columns' StrEnums)
                MemberRow.model_validate(
                    {
                        "theme_id": t,
                        "feedback_id": i,
                        "channel": c,
                        "account_id": a,
                        "segment": s,
                        "key_quote": q,
                        "text": text,
                        "suspicious": bool(flag),
                        "received_at": at,
                        "sentiment": sentiment,
                    }
                )
                for t, i, c, a, s, q, text, flag, at, sentiment in rows
            ]

    async def requests(self) -> list[RequestRow]:
        count = func.count(Evidence.feedback_id)
        accounts = func.count(func.distinct(Feedback.account_id))  # NULL (no account) is not counted
        # A bug report in this request: the feedback's kind there, its needs' (`needs.evidence_kind`, v2).
        placed = request_need_counts()
        is_bug = and_(
            evidence_kind_sql(placed) == FeedbackKind.BUG.value, Feedback.suspicious_instruction.is_not(True)
        )
        bug_reports = func.count(Evidence.feedback_id).filter(is_bug)
        bug_accounts = func.count(func.distinct(Feedback.account_id)).filter(is_bug)
        query = (
            select(
                CustomerRequest.id,
                CustomerRequest.title,
                CustomerRequest.po_title,
                CustomerRequest.description,
                CustomerRequest.kind,
                CustomerRequest.status,
                CustomerRequest.theme_id,
                count,
                accounts,
                bug_reports,
                bug_accounts,
                CustomerRequest.backlog_match,
                CustomerRequest.first_run_id,
            )
            .outerjoin(Evidence, Evidence.request_id == CustomerRequest.id)
            .outerjoin(Feedback, Feedback.id == Evidence.feedback_id)
            .outerjoin(
                placed,
                and_(
                    placed.c.request_id == Evidence.request_id, placed.c.feedback_id == Evidence.feedback_id
                ),
            )
            .group_by(CustomerRequest.id)
            .order_by(CustomerRequest.id)
        )
        async with self._sessions() as session:
            rows = list((await session.execute(query)).tuples())
            written = await read_written(session)
            return [
                RequestRow.model_validate(
                    {
                        "id": i,
                        "title": shown(own, title),
                        "generated_title": None if own is None else title,
                        "title_by": written_by(written.get(request_key(i), []), title, own),
                        "description": d,
                        "kind": k,
                        "status": s,
                        "theme_id": t,
                        "evidence_count": n,
                        "accounts": a,
                        "bug_reports": br,
                        "bug_accounts": ba,
                        "backlog_match": m,
                        "first_run_id": r,
                    }
                )
                for i, title, own, d, k, s, t, n, a, br, ba, m, r in rows
            ]

    async def runs(self, ids: Collection[int | None]) -> dict[int, RunRow]:
        return await load_runs(self._sessions, ids)

    async def needs_of_request(self, request_id: int) -> list[NeedView]:
        async with self._sessions() as session:
            return await need_views(session, request_ids=[request_id], written=await read_written(session))


def get_catalog_reader() -> CatalogReader:
    return SqlCatalogReader(get_sessionmaker())


Reader = Annotated[CatalogReader, Depends(get_catalog_reader)]


def get_now() -> datetime:
    """The demo clock (`DEMO_NOW`, rule 13): what "the last 14 days" ends at. Tests pin it."""
    return now()


Now = Annotated[datetime, Depends(get_now)]


@lru_cache
def get_scoring_rules() -> ScoringRules:
    """The PO's scoring rules, from `seed/world/strategy.yaml` (read once): the sentiment's neutral band.
    Tests override it."""
    return load_world(get_settings().repo_dir / "seed" / "world").strategy.scoring


Rules = Annotated[ScoringRules, Depends(get_scoring_rules)]


@router.get("/themes")
async def themes(reader: Reader, at: Now, rules: Rules) -> list[ThemeView]:
    """Every theme, largest first, with its counts, its trend, its requests and up to three quotes."""
    band = rules.confidence.neutral_band
    rows, requests = await reader.themes(), await reader.requests()
    runs = await reader.runs({t.first_run_id for t in rows} | {f.first_run_id for f in requests})
    return build_themes(rows, await reader.members(), requests, at, band, runs)


@router.get("/themes/{theme_id}")
async def theme(theme_id: int, reader: Reader, at: Now, rules: Rules) -> ThemeView:
    """One theme as the list shows it: counts, trend, sentiment, quotes, flagged members, its requests."""
    row = next((t for t in await reader.themes() if t.id == theme_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail=f"theme {theme_id} does not exist")
    requests = [r for r in await reader.requests() if r.theme_id == theme_id]
    members = [m for m in await reader.members() if m.theme_id == theme_id]
    runs = await reader.runs({row.first_run_id} | {r.first_run_id for r in requests})
    (view,) = build_themes([row], members, requests, at, rules.confidence.neutral_band, runs)
    return view


@router.get("/requests")
async def list_requests(reader: Reader) -> list[RequestView]:
    """The requests, in id order, each with its evidence count and accounts; a `bug` one goes to
    triage, not to a story."""
    rows = await reader.requests()
    runs = await reader.runs({f.first_run_id for f in rows})
    return [request_view(row, runs) for row in rows]
