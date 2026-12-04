"""Read endpoints for the product screens (T4.5, with T7.0): the themes and the feature requests.

- `GET /themes`: every theme, largest first, with its counts (distinct feedback, distinct accounts, feedback
  per channel, sentiment sides), its trend on the demo clock (the last 14 days against the 14 before, `spike`
  when it rises sharply: `domain/trends.py`, T4.3, ADR-041) and its last 8 weeks for the sparkline (T7.1),
  its feature request and up to three quotes, the members
  closest to the theme's centroid first (as `graphs/stories_store.py` orders evidence). A member flagged
  `suspicious_instruction` (signal #7, TT.2) is never quoted: it is listed apart in `flagged` with its whole
  text, line breaks kept, because its key quote is the harmless part and the PO must see what was said to the
  AI. That text is read by the PO only, never by a model, and it may carry the sender's signature; no author
  field (name, e-mail) is ever returned.
- `GET /features`: the feature requests, for the story editor's picker. A `bug` request is listed with its
  kind: the stories graph refuses it (422), the page marks it as not draftable.
- `generated_by` (the « IA » chip, `app/provenance.py`): a theme's label, summary and problem are written
  once, by `name_theme` in the run that created it (`first_run_id`; a later run only adds members and moves
  the centroid, `last_run_id`); a request's title and description by `write_feature_request` in its
  `first_run_id` (null when none was recorded). The runs of a page are read in one query.

The reader returns rows; counting and quote selection are plain Python here (hard rule 1), so the offline
tests fake the reader and still exercise them.
"""

from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from functools import lru_cache
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.clock import now
from app.core.settings import get_settings
from app.db.models import Account, Evidence, FeatureRequest, Feedback, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.feature_requests import matched_ref
from app.domain.scoring import ScoringRules, sentiment_class
from app.domain.trends import trend, weekly
from app.provenance import GeneratedBy, RunRow, generated_by, load_runs
from app.seed.world import load_world

router = APIRouter(tags=["catalog"])

THEME_PROMPTS = ("name_theme",)  # label, summary, user problem
REQUEST_PROMPTS = ("write_feature_request",)  # title, description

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
    label: str
    summary: str
    user_problem: str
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


class FeatureRow(_Row):
    id: int
    title: str
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
    backlog_match: Mapping[str, Any] | None  # `feature_match.BacklogMatch` as stored
    first_run_id: int | None  # the run that wrote it; None when none was recorded


class CatalogReader(Protocol):
    async def themes(self) -> list[ThemeRow]: ...

    async def members(self) -> list[MemberRow]:
        """Every theme member, each theme's members closest to its centroid first."""
        ...

    async def features(self) -> list[FeatureRow]: ...

    async def runs(self, ids: Collection[int | None]) -> dict[int, RunRow]:
        """The runs of these ids, by id (one query): what `generated_by` names."""
        ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class FeatureLink(BaseModel):
    id: int
    title: str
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
    label: str
    summary: str
    user_problem: str
    size: int  # distinct feedback
    accounts: int  # distinct accounts among them
    channels: dict[str, int]  # feedback per channel
    trend: TrendView
    sentiment: SentimentView
    feature_request: FeatureLink | None
    quotes: list[Quote]
    flagged: list[Quote]  # members flagged `suspicious_instruction`: counted in `size`, never scored (TT.2)
    generated_by: GeneratedBy | None = None  # the run that named it (label, summary, user problem)


class FeatureView(BaseModel):
    id: int
    title: str
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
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


def request_provenance(row: FeatureRow, runs: Mapping[int, RunRow]) -> GeneratedBy | None:
    run = None if row.first_run_id is None else runs.get(row.first_run_id)
    return generated_by(run, REQUEST_PROMPTS)


def feature_view(row: FeatureRow, runs: Mapping[int, RunRow]) -> FeatureView:
    return FeatureView(
        id=row.id,
        title=row.title,
        description=row.description,
        kind=row.kind,
        status=row.status,
        theme_id=row.theme_id,
        evidence_count=row.evidence_count,
        matched_ref=matched_ref(row.backlog_match),
        generated_by=request_provenance(row, runs),
    )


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
    features: Sequence[FeatureRow],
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
    request_of = {f.theme_id: f for f in features if f.theme_id is not None}
    views = []
    for theme in themes:
        mine = by_theme[theme.id]
        distinct = list({m.feedback_id: m for m in mine}.values())  # a feedback counts once per theme
        request = request_of.get(theme.id)
        dates = [m.received_at for m in distinct]
        rising = trend(dates, at)
        views.append(
            ThemeView(
                id=theme.id,
                label=theme.label,
                summary=theme.summary,
                user_problem=theme.user_problem,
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
                feature_request=FeatureLink(
                    id=request.id,
                    title=request.title,
                    kind=request.kind,
                    status=request.status,
                    matched_ref=matched_ref(request.backlog_match),
                    generated_by=request_provenance(request, known),
                )
                if request
                else None,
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
            rows = await session.execute(
                select(Theme.id, Theme.label, Theme.summary, Theme.user_problem, Theme.first_run_id).order_by(
                    Theme.id
                )
            )
            return [
                ThemeRow(id=i, label=lb, summary=s, user_problem=p, first_run_id=r)
                for i, lb, s, p, r in rows.tuples()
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

    async def features(self) -> list[FeatureRow]:
        count = func.count(Evidence.feedback_id)
        query = (
            select(
                FeatureRequest.id,
                FeatureRequest.title,
                FeatureRequest.description,
                FeatureRequest.kind,
                FeatureRequest.status,
                FeatureRequest.theme_id,
                count,
                FeatureRequest.backlog_match,
                FeatureRequest.first_run_id,
            )
            .outerjoin(Evidence, Evidence.feature_request_id == FeatureRequest.id)
            .group_by(FeatureRequest.id)
            .order_by(FeatureRequest.id)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).tuples()
            return [
                FeatureRow.model_validate(
                    {
                        "id": i,
                        "title": title,
                        "description": d,
                        "kind": k,
                        "status": s,
                        "theme_id": t,
                        "evidence_count": n,
                        "backlog_match": m,
                        "first_run_id": r,
                    }
                )
                for i, title, d, k, s, t, n, m, r in rows
            ]

    async def runs(self, ids: Collection[int | None]) -> dict[int, RunRow]:
        return await load_runs(self._sessions, ids)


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
    """Every theme, largest first, with its counts, its trend, its feature request and up to three quotes."""
    band = rules.confidence.neutral_band
    rows, requests = await reader.themes(), await reader.features()
    runs = await reader.runs({t.first_run_id for t in rows} | {f.first_run_id for f in requests})
    return build_themes(rows, await reader.members(), requests, at, band, runs)


@router.get("/features")
async def features(reader: Reader) -> list[FeatureView]:
    """The feature requests, in id order; a `bug` one goes to triage, not to a story."""
    rows = await reader.features()
    runs = await reader.runs({f.first_run_id for f in rows})
    return [feature_view(row, runs) for row in rows]
