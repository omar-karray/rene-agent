"""What a story draft reads of its request in Postgres (S1), behind a Protocol the tests fake
(`tests/stories/support/fakes.py`).

`request_for_draft` reads the request (shown title, description, kind, centroid), its needs (`feedback_need`:
statement, quotes, module, resolution, the grounding's cited sections, the vector) with their feedback's
channel, account segment and flag, the theme's `user_problems`, the cited sections' headings
(`knowledge_chunk`), the backlog match (`request.backlog_match` → the work item's id and reference) and the
request's place in the latest plan. `RequestNotFound` for an unknown id.

- **Problems**: `theme.user_problems` (v2); a theme written before v2 has only `user_problem`, read as one.
- **Headings**: only for the sections a `known_limit` or `defect` need cites (`grounding.cited`), the only
  ones the draft shows (`grounding.py`); none read otherwise.
- **The plan**: the request's latest agent `score` row that carries its facts (a prioritization v2 run): its
  run and `facts.position`. None before such a run, or when no run judged the request.
- Nothing is ordered or cut here: `select.py` does it, in code, on what this reads.

`cited_needs` reads back the needs a story cites, for its page (« Pourquoi »): each need's row id, words,
module, its feedback's channel and the account it came from (id, name, segment). A need a re-analysis removed
is no longer there: it is left out, never guessed.
"""

from collections.abc import Sequence
from typing import Any, Protocol

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.changes.shown import request_title
from app.db.models import (
    Account,
    CustomerRequest,
    Feedback,
    FeedbackNeed,
    KnowledgeChunk,
    Score,
    ScoreSource,
    Theme,
)
from app.domain.requests import matched_ref
from app.stories.basis.grounding import GROUNDED, section_label
from app.stories.basis.model import BacklogLink, CitedNeed, DraftNeed, NeedCandidate, RequestForDraft
from app.stories.model import NeedRef
from app.stories.store import RequestNotFound


class BasisStore(Protocol):
    async def request_for_draft(self, request_id: int) -> RequestForDraft: ...

    async def cited_needs(self, refs: Sequence[NeedRef]) -> list[CitedNeed]:
        """The needs these refs name, in the order given; a ref with no need now is left out."""
        ...


def _vector(value: Any) -> tuple[float, ...] | None:
    return None if value is None else tuple(float(x) for x in value)


def _text(value: Any) -> str | None:
    """A vocabulary column's value as its plain text (the models map them to `StrEnum`s)."""
    return None if value is None else str(value)


def _cited(grounding: dict[str, Any] | None) -> tuple[int, ...]:
    cited = (grounding or {}).get("cited")
    return tuple(int(i) for i in cited) if isinstance(cited, list) else ()


def backlog_link(backlog_match: dict[str, Any] | None) -> BacklogLink | None:
    """The work item a stored backlog check matched; None for a new need or an unchecked request."""
    ref = matched_ref(backlog_match)
    if backlog_match is None or ref is None:
        return None
    return BacklogLink(work_item_id=str(backlog_match["work_item_id"]), ref=ref)


def problems_of(user_problems: Sequence[str] | None, user_problem: str | None) -> tuple[str, ...]:
    """The theme's problems as stored: v2's list, else v1's single problem."""
    if user_problems:
        return tuple(user_problems)
    return (user_problem,) if user_problem else ()


class SqlBasisStore:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def request_for_draft(self, request_id: int) -> RequestForDraft:
        async with self._sessions() as session:
            found = (
                await session.execute(
                    select(
                        CustomerRequest.kind,
                        request_title(),  # the PO's own title when she set one (ADR-063)
                        CustomerRequest.description,
                        CustomerRequest.centroid,
                        CustomerRequest.theme_id,
                        CustomerRequest.backlog_match,
                        Theme.user_problems,
                        Theme.user_problem,
                    )
                    .outerjoin(Theme, Theme.id == CustomerRequest.theme_id)
                    .where(CustomerRequest.id == request_id)
                )
            ).first()
            if found is None:
                raise RequestNotFound(f"request {request_id} does not exist")
            kind, title, description, centroid, theme_id, match, problems, problem = found
            needs = (
                await session.execute(
                    select(
                        FeedbackNeed.feedback_id,
                        FeedbackNeed.position,
                        FeedbackNeed.statement,
                        FeedbackNeed.quotes,
                        FeedbackNeed.module,
                        FeedbackNeed.resolution,
                        FeedbackNeed.grounding,
                        FeedbackNeed.embedding,
                        Feedback.channel,
                        Feedback.suspicious_instruction,
                        Account.segment,
                    )
                    .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
                    .outerjoin(Account, Account.id == Feedback.account_id)
                    .where(FeedbackNeed.request_id == request_id)
                    .order_by(FeedbackNeed.feedback_id, FeedbackNeed.position)
                )
            ).all()
            candidates = [
                NeedCandidate(
                    # channel, segment and resolution checked against the vocabulary
                    need=DraftNeed.model_validate(
                        {
                            "ref": NeedRef(feedback_id=feedback_id, position=position),
                            "statement": statement,
                            "quotes": tuple(quotes or ()),
                            "module": module,
                            "channel": _text(channel),
                            "segment": _text(segment),
                            "resolution": _text(resolution),
                            "flagged": bool(flagged),
                        }
                    ),
                    vector=_vector(embedding),
                    section_ids=_cited(grounding),
                )
                for (
                    feedback_id,
                    position,
                    statement,
                    quotes,
                    module,
                    resolution,
                    grounding,
                    embedding,
                    channel,
                    flagged,
                    segment,
                ) in needs
            ]
            wanted = sorted({i for c in candidates if c.need.resolution in GROUNDED for i in c.section_ids})
            sections: dict[int, str] = {}
            if wanted:
                rows = (
                    await session.execute(
                        select(KnowledgeChunk.id, KnowledgeChunk.page_title, KnowledgeChunk.heading).where(
                            KnowledgeChunk.id.in_(wanted)
                        )
                    )
                ).all()
                sections = {chunk_id: section_label(page, heading) for chunk_id, page, heading in rows}
            ranked = (
                await session.execute(
                    select(Score.run_id, Score.facts)
                    .where(
                        Score.request_id == request_id,
                        Score.source == ScoreSource.AGENT,
                        Score.facts.is_not(None),
                    )
                    .order_by(Score.created_at.desc(), Score.id.desc())
                    .limit(1)
                )
            ).first()
        ranking_run_id, facts = ranked if ranked is not None else (None, None)
        position = (facts or {}).get("position")
        return RequestForDraft(
            request_id=request_id,
            kind="bug" if _text(kind) == "bug" else "feature",
            title=title,
            description=description,
            centroid=_vector(centroid),
            needs=tuple(candidates),
            theme_id=theme_id,
            problems=problems_of(problems, problem),
            sections=sections,
            backlog=backlog_link(match),
            ranking_run_id=ranking_run_id,
            rank=position if isinstance(position, int) else None,
        )

    async def cited_needs(self, refs: Sequence[NeedRef]) -> list[CitedNeed]:
        wanted = list(dict.fromkeys(refs))  # a need cited twice is shown once
        if not wanted:
            return []
        named = or_(
            *(
                and_(FeedbackNeed.feedback_id == r.feedback_id, FeedbackNeed.position == r.position)
                for r in wanted
            )
        )
        query = (
            select(
                FeedbackNeed.id,
                FeedbackNeed.feedback_id,
                FeedbackNeed.position,
                FeedbackNeed.statement,
                FeedbackNeed.quotes,
                FeedbackNeed.module,
                Feedback.channel,
                Account.id,
                Account.name,
                Account.segment,
            )
            .join(Feedback, Feedback.id == FeedbackNeed.feedback_id)
            .outerjoin(Account, Account.id == Feedback.account_id)
            .where(named)
        )
        async with self._sessions() as session:
            rows = (await session.execute(query)).all()
        found = {
            NeedRef(feedback_id=feedback_id, position=position): CitedNeed.model_validate(
                {
                    "need_id": need_id,
                    "ref": NeedRef(feedback_id=feedback_id, position=position),
                    "statement": statement,
                    "quotes": tuple(quotes or ()),
                    "module": module,
                    "channel": _text(channel),
                    "account_id": account_id,
                    "account_name": account_name,
                    "segment": _text(segment),
                }
            )
            for (
                need_id,
                feedback_id,
                position,
                statement,
                quotes,
                module,
                channel,
                account_id,
                account_name,
                segment,
            ) in rows
        }
        return [found[ref] for ref in wanted if ref in found]
