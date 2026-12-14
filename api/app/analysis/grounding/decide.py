"""What code decides in grounding, without a model (hard rule 1). Pure.

- **The floor.** A need whose best section scores below the floor has nothing in the wiki close enough to be
  judged against: code decides it alone (`decided_by_code`), `defect` when the reading read it as a bug (a
  defect needs no page to exist: the customer says something fails), else `new` (nothing documents it), and
  marks it `skipped`. No model call is spent on a need the documentation cannot speak to.
- **The fallback.** A feedback whose verdicts the model got wrong twice (code's check refused them: a
  resolution other than `new` citing no section, a section outside those shown) is decided by code on the same
  rule (`fallback_by_code`), marked `fallback`: left ungrounded, its needs would never reach a request (the
  planner takes grounded needs only) and the next run would ask the same model the same thing again.
- **The kind after grounding** (`kind_after`) follows from what the documentation says, so the model is never
  asked the same thing twice: a `defect` is a `bug` (a documented capability that fails); a `known_limit` is a
  `feature` (a documented limit is something to build, even when the customer describes it as broken: the
  Asana import's attachments, #584). Where the documentation says nothing (`new`) or answers the need
  (`exists`, `shipped`), the customer's own description stands: a malfunction the wiki never mentions is
  still a bug (live run, 2026-12-07: « jalons décalés », #833, had become a feature when `new` meant
  `feature`), a missing capability still a feature. `exists` and `shipped` never reach the backlog
  (`vocabulary.REQUESTABLE`).
- **The feedback's columns** (`feedback_columns_after`): `feedback.kind` keeps today's vocabulary (§13 of the
  plan), now from the needs still open after grounding: the first open need's kind; every need answered by the
  documentation (`exists`, `shipped`) → `question` (the customer asked what Cadenza already does). A need not
  grounded yet counts as open. `feature_requests` is re-derived the same way (the open `feature` needs'
  statements), so no reader sees a corrected kind on one column and the reading's on the other.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.analysis.grounding.model import Grounding, NeedToGround, Section
from app.analysis.reading.check import KIND_OF_NEED
from app.domain import needs
from app.domain.vocabulary import FeedbackKind, NeedKind, Resolution

KIND_OF_RESOLUTION: dict[Resolution, NeedKind] = {"defect": "bug", "known_limit": "feature"}


def kind_after(resolution: Resolution, read_kind: NeedKind) -> NeedKind:
    """The need's kind once grounded (see the module's note)."""
    return KIND_OF_RESOLUTION.get(resolution, read_kind)


def best_score(sections: Sequence[Section]) -> float | None:
    return max((s.score for s in sections), default=None)


def below_floor(sections: Sequence[Section], floor: float) -> bool:
    """Nothing retrieved, or nothing close enough to judge the need against."""
    best = best_score(sections)
    return best is None or best < floor


def skipped_reason(best: float | None, floor: float) -> str:
    """The French sentence a code decision carries; its figures are code's."""
    closest = "aucune section" if best is None else f"meilleure similarité {best:.2f}"
    return (
        f"Aucune section du wiki n'est assez proche de ce besoin ({closest}, seuil {floor:.2f}) : "
        "décidé par le code, sans appel au modèle."
    )


def decided_by_code(
    feedback_id: int, need: NeedToGround, sections: Sequence[Section], floor: float
) -> Grounding:
    """The grounding of a need below the floor: `defect` if read as a bug, else `new`; nothing cited."""
    resolution: Resolution = "defect" if need.read_kind == "bug" else "new"
    return Grounding(
        need_id=need.id,
        feedback_id=feedback_id,
        resolution=resolution,
        kind=kind_after(resolution, need.read_kind),
        read_kind=need.read_kind,
        sections=tuple((s.id, s.score) for s in sections),
        cited=(),
        reason=skipped_reason(best_score(sections), floor),
        skipped=True,
    )


FALLBACK_REASON = (
    "Le modèle n'a pas pu justifier son verdict deux fois de suite : le code a tranché seul, sans citer la "
    "documentation."
)


def fallback_by_code(feedback_id: int, need: NeedToGround, sections: Sequence[Section]) -> Grounding:
    """The grounding of a need whose verdict the model got wrong twice: the floor's rule (`defect` if read as
    a bug, else `new`), nothing cited, marked `fallback` so the run and the evals can count it."""
    resolution: Resolution = "defect" if need.read_kind == "bug" else "new"
    return Grounding(
        need_id=need.id,
        feedback_id=feedback_id,
        resolution=resolution,
        kind=kind_after(resolution, need.read_kind),
        read_kind=need.read_kind,
        sections=tuple((s.id, s.score) for s in sections),
        cited=(),
        reason=FALLBACK_REASON,
        skipped=False,
        fallback=True,
    )


@dataclass(frozen=True)
class GroundedNeed:
    """A stored need as the feedback's columns are re-derived from it, in reading order."""

    kind: NeedKind
    resolution: Resolution | None  # None: not grounded yet
    statement: str


def feedback_columns_after(grounded: Sequence[GroundedNeed]) -> dict[str, object]:
    """`feedback.kind` and `feature_requests` from a read feedback's needs (one or more), in reading
    order."""
    if not grounded:
        raise ValueError("a feedback reaches grounding through its needs: none given")
    still_open = [n for n in grounded if needs.is_open(n.resolution)]
    kind: FeedbackKind = KIND_OF_NEED[still_open[0].kind] if still_open else "question"
    return {"kind": kind, "feature_requests": [n.statement for n in still_open if n.kind == "feature"]}
