"""What a prioritization run and the plan's readers read in Postgres (V2), behind a Protocol the tests fake
(`tests/prioritization/support/fakes.py`).

- `sources`: every request (features and bugs), with its needs as analysis v2 wrote them (`feedback_need`:
  statement, quotes, kind, resolution, the cited sections' titles from `knowledge_chunk`), each need's
  feedback (account, segment, channel, sentiment, `suspicious_instruction`, internal author, date), the shown
  title (`changes/shown.request_title`), the theme and its shown label, the backlog match and the approved
  or pushed stories' points.
- `bug_reports`: per bug request, its reports as triage counts them (`rules.triage.Report`), read as the
  `/triage` page reads them (`screens.triage`), so the bug lane and the page agree.

A need's kind as evidence is its own, through `domain/needs.evidence_kind`: an open feature need is a
`feature_request`, an open bug need a `bug`, a need the documentation answers (`exists`, `shipped`) a
`question` (not a request: the factors leave it out). A need of no account (an author we could not match,
ADR-027) is listed in `unattributed`, never scored. The SQL only fetches rows; `sources_of` assembles them,
pure, so the assembly is tested offline.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.analysis.need_reader import facts_of, own_kind, request_needs
from app.analysis.views import cited_sections
from app.changes.shown import request_title, theme_label
from app.db.models import (
    Account,
    CustomerRequest,
    Evidence,
    Feedback,
    FeedbackNeed,
    KnowledgeChunk,
    RequestKind,
    Story,
    StoryStatus,
    Theme,
)
from app.db.story_kinds import STORIES
from app.domain.needs import evidence_kind
from app.domain.requests import matched_ref
from app.domain.vocabulary import Channel, NeedKind, Resolution, Segment
from app.prioritization.evidence.model import RequestNeed, RequestSource
from app.prioritization.rules.factors import NeedEvidence
from app.prioritization.rules.triage import Report

# The story statuses whose points size a request (decision 17): decided by the PO, to be built.
DECIDED = (StoryStatus.APPROVED, StoryStatus.PUSHED)


class EvidenceStore(Protocol):
    async def sources(self) -> list[RequestSource]:
        """Every request, features and bugs, in request id order."""
        ...

    async def bug_reports(self) -> dict[int, list[Report]]:
        """Per bug request, its reports (the bug lane's severity)."""
        ...


# ── Assembly (pure) ─────────────────────────────────────────────────────────────────────────────────


class RequestRow(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    kind: Literal["feature", "bug"]
    title: str
    description: str
    theme_id: int | None
    theme_label: str | None = None
    backlog_ref: str | None


class NeedRow(BaseModel):
    """One need placed in a request, joined to its feedback and account, as the query reads it."""

    model_config = ConfigDict(frozen=True)

    request_id: int
    need_id: int
    feedback_id: int
    kind: NeedKind
    resolution: Resolution | None
    statement: str
    quotes: tuple[str, ...]
    module: str | None
    cited: tuple[int, ...]  # the knowledge chunk ids grounding cites
    account_id: str | None  # None: an author of no account
    segment: Segment | None
    channel: Channel
    sentiment: float
    suspicious: bool
    internal: bool
    received_at: datetime


def section_title(page_title: str, heading: str) -> str:
    """A wiki section as the PO reads it: « Page · Heading », or the page alone for its first section (the
    way `retrieval/chunking.section_text` leads a section)."""
    return page_title if heading == page_title else f"{page_title} · {heading}"


def need_of(row: NeedRow, sections: Mapping[int, str]) -> RequestNeed | None:
    """One need as prioritization reads it; None for a need of no account (listed, never scored)."""
    if row.account_id is None or row.segment is None:
        return None
    kind = evidence_kind(None, [facts_of(row.kind, row.resolution)])
    evidence = NeedEvidence(
        feedback_id=str(row.feedback_id),
        account_id=row.account_id,
        segment=row.segment,
        channel=row.channel,
        kind=kind or "question",
        sentiment=row.sentiment,
        internal_author=row.internal,
        suspicious_instruction=row.suspicious,
        need_id=row.need_id,
        resolution=row.resolution,
        documented=bool(row.cited),
    )
    return RequestNeed(
        evidence=evidence,
        statement=row.statement,
        quotes=row.quotes,
        module=row.module,
        cited_sections=tuple(sections[i] for i in row.cited if i in sections),
        received_at=row.received_at,
    )


def sources_of(
    requests: Sequence[RequestRow],
    needs: Sequence[NeedRow],
    sections: Mapping[int, str],
    story_points: Mapping[int, Mapping[int, int]],
) -> list[RequestSource]:
    """The requests with their needs (in need id order), in request id order."""
    by_request: dict[int, list[NeedRow]] = defaultdict(list)
    for row in sorted(needs, key=lambda r: r.need_id):
        by_request[row.request_id].append(row)
    out: list[RequestSource] = []
    for r in sorted(requests, key=lambda r: r.id):
        rows = by_request.get(r.id, [])
        placed = [(row, need_of(row, sections)) for row in rows]
        out.append(
            RequestSource(
                request_id=r.id,
                kind=r.kind,
                title=r.title,
                description=r.description,
                theme_id=r.theme_id,
                theme_label=r.theme_label,
                backlog_ref=r.backlog_ref,
                needs=tuple(need for _, need in placed if need is not None),
                unattributed=tuple(sorted({row.feedback_id for row, need in placed if need is None})),
                story_points=dict(story_points.get(r.id, {})),
            )
        )
    return out


# ── SQL ─────────────────────────────────────────────────────────────────────────────────────────────


class SqlEvidenceStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def sources(self) -> list[RequestSource]:
        requests_query = (
            select(
                CustomerRequest.id,
                CustomerRequest.kind,
                request_title(),
                CustomerRequest.description,
                CustomerRequest.theme_id,
                theme_label(),
                CustomerRequest.backlog_match,
            )
            .outerjoin(Theme, Theme.id == CustomerRequest.theme_id)
            .order_by(CustomerRequest.id)
        )
        needs_query = (
            select(
                FeedbackNeed.request_id,
                FeedbackNeed.id,
                FeedbackNeed.feedback_id,
                FeedbackNeed.kind,
                FeedbackNeed.resolution,
                FeedbackNeed.statement,
                FeedbackNeed.quotes,
                FeedbackNeed.module,
                FeedbackNeed.grounding,
                Feedback.account_id,
                Account.segment,
                Feedback.channel,
                Feedback.sentiment,
                Feedback.suspicious_instruction,
                Feedback.internal_author,
                Feedback.received_at,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)  # no account: listed, not scored
            .where(FeedbackNeed.request_id.is_not(None))
            .order_by(FeedbackNeed.id)
        )
        stories_query = (
            select(Story.request_id, Story.id, Story.points)
            .where(STORIES, Story.status.in_(DECIDED), Story.points.is_not(None))
            .order_by(Story.id)
        )
        async with self._sessions() as session:
            requests = [_request_row(row) for row in (await session.execute(requests_query)).all()]
            needs = [_need_row(row) for row in (await session.execute(needs_query)).all()]
            cited = sorted({i for n in needs for i in n.cited})
            sections = (
                {
                    i: section_title(page, heading)
                    for i, page, heading in await session.execute(
                        select(KnowledgeChunk.id, KnowledgeChunk.page_title, KnowledgeChunk.heading).where(
                            KnowledgeChunk.id.in_(cited)
                        )
                    )
                }
                if cited
                else {}
            )
            points: dict[int, dict[int, int]] = defaultdict(dict)
            for request_id, story_id, story_points in await session.execute(stories_query):
                # the query keeps pointed stories only, approved or sent, so never deleted and always on their
                # request (`story.deleted_unsent`, `story.live_has_request`); both columns are nullable
                if story_points is not None and request_id is not None:
                    points[request_id][story_id] = story_points
        return sources_of(requests, needs, sections, points)

    async def bug_reports(self) -> dict[int, list[Report]]:
        query = (
            select(
                Evidence.request_id,
                Feedback.id,
                Feedback.kind,
                Feedback.account_id,
                Account.segment,
                Feedback.urgency,
                Feedback.received_at,
                Feedback.suspicious_instruction,
            )
            .join(CustomerRequest, CustomerRequest.id == Evidence.request_id)
            .join(Feedback, Feedback.id == Evidence.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)
            .where(CustomerRequest.kind == RequestKind.BUG)
            .order_by(Evidence.request_id, Feedback.id)
        )
        reports: dict[int, list[Report]] = defaultdict(list)
        async with self._sessions() as session:
            placed = await request_needs(session)
            for request, i, kind, account, segment, urgency, at, flag in (await session.execute(query)).all():
                reports[request].append(
                    Report(
                        feedback_id=i,
                        kind=evidence_kind(own_kind(kind), placed.get((request, i), ())),
                        account_id=account,
                        segment=None if segment is None else cast(Segment, str(segment)),
                        urgency=urgency,
                        received_at=at,
                        suspicious=bool(flag),
                    )
                )
        return dict(reports)


def _request_row(row: Any) -> RequestRow:
    request_id, kind, title, description, theme_id, label, backlog_match = row
    return RequestRow(
        id=request_id,
        kind="bug" if kind == RequestKind.BUG else "feature",
        title=title,
        description=description or "",
        theme_id=theme_id,
        theme_label=label,
        backlog_ref=matched_ref(backlog_match),
    )


def _need_row(row: Any) -> NeedRow:
    (
        request_id,
        need_id,
        feedback_id,
        kind,
        resolution,
        statement,
        quotes,
        module,
        grounding,
        account_id,
        segment,
        channel,
        sentiment,
        suspicious,
        internal,
        received_at,
    ) = row
    return NeedRow.model_validate(  # kinds, resolutions, segments and channels checked by the vocabulary
        {
            "request_id": request_id,
            "need_id": need_id,
            "feedback_id": feedback_id,
            "kind": str(kind),
            "resolution": None if resolution is None else str(resolution),
            "statement": statement,
            "quotes": tuple(quotes or ()),
            "module": module,
            "cited": tuple(cited_sections(grounding)),
            "account_id": account_id,
            "segment": None if segment is None else str(segment),
            "channel": str(channel),
            "sentiment": float(sentiment or 0.0),
            "suspicious": bool(suspicious),
            "internal": bool(internal),
            "received_at": received_at,
        }
    )
