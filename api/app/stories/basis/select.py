"""The needs a draft shows the model, and the draft's input (S1; review D1, D4). Pure, deterministic.

- **Order**: by cosine distance to the request's centroid (most telling first), ties and unembedded needs by
  `NeedRef`; a flagged feedback's needs never shown (hard rule 11); at most `MAX_NEEDS`.
- **The kind is the request's** (D4): `NotAStory` iff `request.kind == bug`, the same rule as René's tool.
- **No need left** (all flagged, or a request with no need): `NoNeedToShow`, a `ValueError`: a story needs
  evidence (rule 5).
"""

from collections.abc import Sequence

from app.stories.basis.grounding import cited_headings
from app.stories.basis.model import DraftNeed, NeedCandidate, RequestForDraft, StoryInput
from app.stories.basis.problems import theme_problems
from app.stories.estimation.scale import cosine
from app.stories.store import NotAStory

MAX_NEEDS = 8  # what a PO reads to write a story; more adds tokens, not substance


class NoNeedToShow(ValueError):
    """Every need of the request is flagged (or it has none): nothing a story may rest on."""


def _order(centroid: Sequence[float] | None, candidate: NeedCandidate) -> tuple[bool, float, int, int]:
    ref = candidate.need.ref
    if centroid is None or candidate.vector is None:
        return (True, 0.0, ref.feedback_id, ref.position)
    return (False, 1.0 - cosine(candidate.vector, centroid), ref.feedback_id, ref.position)


def shown_candidates(request: RequestForDraft, limit: int = MAX_NEEDS) -> tuple[NeedCandidate, ...]:
    """The candidates of the needs shown, in order (with their vectors and cited sections)."""
    unflagged = [c for c in request.needs if not c.need.flagged]
    return tuple(sorted(unflagged, key=lambda c: _order(request.centroid, c))[:limit])


def select_needs(request: RequestForDraft, limit: int = MAX_NEEDS) -> tuple[DraftNeed, ...]:
    """The needs shown, in order."""
    return tuple(c.need for c in shown_candidates(request, limit))


def story_input(request: RequestForDraft) -> StoryInput:
    """What the draft reads: the needs shown, the theme's problems (`problems.theme_problems`), the headings
    (`grounding.cited_headings`), the backlog link and the ranking. Raises `NotAStory` for a bug."""
    if request.kind == "bug":
        raise NotAStory(
            f"request {request.request_id} is a bug: it goes to severity triage, not into a story"
        )
    shown = shown_candidates(request)
    if not shown:
        raise NoNeedToShow(
            f"request {request.request_id} has no need a story may rest on (none, or all flagged)"
        )
    return StoryInput(
        request_id=request.request_id,
        title=request.title,
        description=request.description,
        needs=tuple(c.need for c in shown),
        problems=theme_problems(request.problems),
        headings=cited_headings(shown, request.sections),
        theme_id=request.theme_id,
        backlog=request.backlog,
        ranking_run_id=request.ranking_run_id,
        rank=request.rank,
    )
