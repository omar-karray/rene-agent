"""What René's `get_object` shows of a feedback's grounding (ADR-059): each need with its verdict and the wiki
sections the verdict cites, named by page and heading so René can cite them (`wiki:<id>`).

Read-only, no model. A section cited by a verdict but gone from the index since (re-indexed with new ids,
ADR-052) is left out of the view, so René never cites an id `get_object(wiki:…)` cannot open.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import FeedbackNeed, KnowledgeChunk
from app.domain.vocabulary import NeedKind, Resolution

# The resolutions in René's words (French: the chat's language).
RESOLUTION_LABELS: dict[Resolution, str] = {
    "new": "nouveau besoin, absent de la documentation",
    "exists": "existe déjà, la documentation l'explique",
    "shipped": "livré récemment, une note de version l'annonce",
    "known_limit": "limite connue, documentée",
    "defect": "défaut d'une fonction existante",
}


@dataclass(frozen=True)
class CitedSection:
    id: int  # `knowledge_chunk.id`: `wiki:<id>`
    page: str
    heading: str


@dataclass(frozen=True)
class GroundedNeedView:
    position: int
    kind: NeedKind  # after grounding
    statement: str  # René's words
    resolution: Resolution | None  # None: not grounded yet
    reason: str | None  # the verdict's sentence (the model's, or code's below the floor)
    skipped: bool  # decided by code below the floor
    cited: tuple[CitedSection, ...]


def needs_view(
    rows: Sequence[tuple[int, NeedKind, str, Resolution | None, dict[str, Any] | None]],
    sections: dict[int, CitedSection],
) -> list[GroundedNeedView]:
    """`rows`: (position, kind, statement, resolution, grounding) in reading order; `sections`: the cited
    sections the index still holds, by id."""
    out = []
    for position, kind, statement, resolution, grounding in rows:
        record = grounding or {}
        cited = tuple(sections[i] for i in record.get("cited", []) if i in sections)
        out.append(
            GroundedNeedView(
                position,
                kind,
                statement,
                resolution,
                record.get("reason"),
                bool(record.get("skipped", False)),
                cited,
            )
        )
    return out


async def grounded_needs(
    sessions: async_sessionmaker[AsyncSession], feedback_id: int
) -> list[GroundedNeedView]:
    """A feedback's needs in reading order, each with its grounding (two queries)."""
    async with sessions() as s:
        rows = (
            await s.execute(
                select(
                    FeedbackNeed.position,
                    FeedbackNeed.kind,
                    FeedbackNeed.statement,
                    FeedbackNeed.resolution,
                    FeedbackNeed.grounding,
                )
                .where(FeedbackNeed.feedback_id == feedback_id)
                .order_by(FeedbackNeed.position)
            )
        ).all()
        typed = [
            cast(tuple[int, NeedKind, str, Resolution | None, dict[str, Any] | None], tuple(r)) for r in rows
        ]
        ids = {i for *_, g in typed for i in (g or {}).get("cited", [])}
        found = (
            (
                await s.execute(
                    select(KnowledgeChunk.id, KnowledgeChunk.page_title, KnowledgeChunk.heading).where(
                        KnowledgeChunk.id.in_(ids)
                    )
                )
            ).all()
            if ids
            else []
        )
    return needs_view(typed, {i: CitedSection(i, page, heading) for i, page, heading in found})
