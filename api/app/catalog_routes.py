"""Read endpoints for the product screens (T4.5, with T7.0): the themes and the feature requests.

- `GET /themes`: every theme, largest first, with its counts (distinct feedback, distinct accounts, feedback
  per channel), its feature request and up to three quotes, the members closest to the theme's centroid first
  (as `graphs/stories_store.py` orders evidence). A member flagged `suspicious_instruction` is never quoted;
  no author name or e-mail is ever returned.
- `GET /features`: the feature requests, for the story editor's picker. A `bug` request is listed with its
  kind: the stories graph refuses it (422), the page marks it as not draftable.

The reader returns rows; counting and quote selection are plain Python here (hard rule 1), so the offline
tests fake the reader and still exercise them.
"""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Annotated, Any, Literal, Protocol

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Account, Evidence, FeatureRequest, Feedback, Theme, feedback_theme
from app.db.session import get_sessionmaker
from app.domain.feature_requests import matched_ref

router = APIRouter(tags=["catalog"])

MAX_QUOTES = 3
EXCERPT_CHARS = 200  # a member with no key quote is quoted by the start of its text, cut on a word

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


class FeatureRow(_Row):
    id: int
    title: str
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
    backlog_match: Mapping[str, Any] | None  # `feature_match.BacklogMatch` as stored


class CatalogReader(Protocol):
    async def themes(self) -> list[ThemeRow]: ...

    async def members(self) -> list[MemberRow]:
        """Every theme member, each theme's members closest to its centroid first."""
        ...

    async def features(self) -> list[FeatureRow]: ...


# ── Views ───────────────────────────────────────────────────────────────────────────────────────────


class FeatureLink(BaseModel):
    id: int
    title: str
    kind: RequestKind
    status: RequestStatus
    matched_ref: str | None  # the Plane work item it matches, e.g. "CAD-7"; None: a new need


class Quote(BaseModel):
    feedback_id: int
    text: str  # the key quote, or the start of the text
    channel: Channel
    segment: Segment | None


class ThemeView(BaseModel):
    id: int
    label: str
    summary: str
    user_problem: str
    size: int  # distinct feedback
    accounts: int  # distinct accounts among them
    channels: dict[str, int]  # feedback per channel
    feature_request: FeatureLink | None
    quotes: list[Quote]


class FeatureView(BaseModel):
    id: int
    title: str
    description: str
    kind: RequestKind
    status: RequestStatus
    theme_id: int | None
    evidence_count: int
    matched_ref: str | None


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


def feature_view(row: FeatureRow) -> FeatureView:
    return FeatureView(
        id=row.id,
        title=row.title,
        description=row.description,
        kind=row.kind,
        status=row.status,
        theme_id=row.theme_id,
        evidence_count=row.evidence_count,
        matched_ref=matched_ref(row.backlog_match),
    )


def build_themes(
    themes: Sequence[ThemeRow], members: Sequence[MemberRow], features: Sequence[FeatureRow]
) -> list[ThemeView]:
    by_theme: dict[int, list[MemberRow]] = defaultdict(list)
    for m in members:
        by_theme[m.theme_id].append(m)
    request_of = {f.theme_id: f for f in features if f.theme_id is not None}
    views = []
    for theme in themes:
        mine = by_theme[theme.id]
        distinct = {m.feedback_id: m for m in mine}.values()  # a feedback counts once per theme
        request = request_of.get(theme.id)
        views.append(
            ThemeView(
                id=theme.id,
                label=theme.label,
                summary=theme.summary,
                user_problem=theme.user_problem,
                size=len(distinct),
                accounts=len({m.account_id for m in distinct if m.account_id is not None}),
                channels=dict(Counter(m.channel for m in distinct).most_common()),
                feature_request=FeatureLink(
                    id=request.id,
                    title=request.title,
                    kind=request.kind,
                    status=request.status,
                    matched_ref=matched_ref(request.backlog_match),
                )
                if request
                else None,
                quotes=_quotes(mine),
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
                select(Theme.id, Theme.label, Theme.summary, Theme.user_problem).order_by(Theme.id)
            )
            return [ThemeRow(id=i, label=lb, summary=s, user_problem=p) for i, lb, s, p in rows.tuples()]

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
                    }
                )
                for t, i, c, a, s, q, text, flag in rows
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
                    }
                )
                for i, title, d, k, s, t, n, m in rows
            ]


def get_catalog_reader() -> CatalogReader:
    return SqlCatalogReader(get_sessionmaker())


Reader = Annotated[CatalogReader, Depends(get_catalog_reader)]


@router.get("/themes")
async def themes(reader: Reader) -> list[ThemeView]:
    """Every theme, largest first, with its counts, its feature request and up to three quotes."""
    return build_themes(await reader.themes(), await reader.members(), await reader.features())


@router.get("/features")
async def features(reader: Reader) -> list[FeatureView]:
    """The feature requests, in id order; a `bug` one goes to triage, not to a story."""
    return [feature_view(row) for row in await reader.features()]
