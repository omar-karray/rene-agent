"""The shapes the themes stage passes between its steps (plan §5.3 as amended by §13; ADR-069).

A theme groups requests (a request is in at most one theme); bugs and features of one subject may share it
(owner decision 1). Requests are grouped on their centroids (`request.centroid`, the unit mean of their needs'
vectors); the theme's own centroid stays in feedback space for its readers (`screens.catalog`, `stories_draft`
and `reembed` order or recompute members by `Feedback.embedding`), so the store computes it from the member
feedback's vectors, never from the requests'.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.core.embeddings import Vector
from app.domain.clustering import representatives

MAX_USER_PROBLEMS = 4
QUOTES_PER_REQUEST = 1  # verbatim customer words shown per request to the naming model, nearest its centre


@dataclass(frozen=True)
class UnthemedRequest:
    """A request in no theme yet, as theme grouping and naming read it."""

    id: int
    kind: str  # `feature` | `bug`
    title: str  # the shown title: the PO's when she set one (`changes/shown.request_title`)
    description: str
    centroid: Vector  # `request.centroid`: what requests are grouped on
    feedback_ids: tuple[int, ...]  # the feedback behind its needs, sorted: the minimum support
    quotes: tuple[str, ...] = ()  # unflagged customer quotes, nearest its centre first (`nearest_quotes`)


@dataclass(frozen=True)
class ThemeGroup:
    """Requests that grouping put together, with the support a theme needs: one theme to name."""

    key: str  # stable for the same data: `theme-<lowest request id>`
    requests: tuple[UnthemedRequest, ...]  # by id
    centroid: Vector  # the unit mean of its requests' centroids (request space; not `theme.centroid`)

    @property
    def feedback_ids(self) -> tuple[int, ...]:
        """The distinct feedback behind the group's requests, sorted."""
        return tuple(sorted({f for r in self.requests for f in r.feedback_ids}))


class ThemeName(BaseModel):
    """The model's answer for one group (prompt `name_themes` v2)."""

    label: str = Field(
        min_length=3, max_length=80, description="Le nom du thème : 2 à 6 mots, le sujet commun, en français."
    )
    summary: str = Field(
        min_length=20,
        max_length=400,
        description="Une ou deux phrases sur ce que regroupe le thème, sans chiffre.",
    )
    user_problems: list[str] = Field(
        min_length=1,
        max_length=MAX_USER_PROBLEMS,
        description="1 à 4 problèmes des clients, une phrase chacun, jamais une solution, sans chiffre.",
    )


@dataclass(frozen=True)
class NeedQuote:
    """One need of a request as quote picking reads it: its vector, its first quote, its feedback's flag."""

    need_id: int
    vector: Vector
    quote: str
    suspicious: bool


def nearest_quotes(
    needs: Sequence[NeedQuote], centroid: Sequence[float], limit: int = QUOTES_PER_REQUEST
) -> tuple[str, ...]:
    """The first quotes of a request's needs closest to its centroid (ties: need id), each once, never a
    flagged feedback's (rule 11). Pure: both stores fill `UnthemedRequest.quotes` with it."""
    shown = [n for n in needs if not n.suspicious and n.quote.strip()]
    if not shown or limit <= 0:
        return ()
    ids = [f"{n.need_id:012d}" for n in shown]  # zero-padded: ties break on the need id, as numbers
    vectors = [n.vector for n in shown]
    by_id = dict(zip(ids, shown, strict=True))
    quotes: list[str] = []
    for i in representatives(ids, vectors, list(centroid), len(shown)):
        quote = by_id[i].quote.strip()
        if quote not in quotes:
            quotes.append(quote)
        if len(quotes) == limit:
            break
    return tuple(quotes)
