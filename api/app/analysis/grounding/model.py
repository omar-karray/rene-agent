"""What the grounding stage reads and writes (ADR-059): plain frozen values between its steps.

- `FeedbackToGround`: a read feedback with the needs not grounded yet (all of them when grounded again), in
  reading order. A feedback is grounded whole: its needs are judged in one model call, saved together.
- `Section`: one wiki section retrieved for a need, as the knowledge service returned it (its text capped).
- `Grounding`: the verdict on one need, as it is saved: the resolution, the kind after grounding, the sections
  retrieved (id and score, best first) and the ones the verdict cites, the reason, and whether code decided it
  alone. `record()` is the `feedback_need.grounding` JSONB (migration 0015).
"""

from dataclasses import dataclass
from typing import Any

from app.domain.vocabulary import Channel, NeedKind, Resolution


@dataclass(frozen=True)
class NeedToGround:
    id: int  # `feedback_need.id`
    position: int
    read_kind: NeedKind  # the reading's kind (kept across groundings: `grounding.read_kind`)
    statement: str  # René's words
    quotes: tuple[str, ...]  # the customer's own words, verbatim
    module: str | None


@dataclass(frozen=True)
class FeedbackToGround:
    id: int
    channel: Channel  # for a stratified sample (`reading.select.stratified`)
    suspicious: bool  # flagged at reading: its quotes never reach a prompt
    needs: tuple[NeedToGround, ...]


@dataclass(frozen=True)
class Section:
    """A wiki section retrieved for a need (`KnowledgeHit`, its text capped at `retrieve.SECTION_CHARS`)."""

    id: int  # `knowledge_chunk.id`: what René cites as `wiki:<id>`
    page_slug: str
    anchor: str
    page: str  # the page's title
    heading: str
    text: str
    score: float  # cosine similarity between the need (as a query) and the section (as a document)
    release_note: bool  # a release note's section (dated by the demo clock): what `shipped` rests on


@dataclass(frozen=True)
class Grounding:
    need_id: int
    feedback_id: int
    resolution: Resolution
    kind: NeedKind  # after grounding (`decide.kind_after`)
    read_kind: NeedKind
    sections: tuple[tuple[int, float], ...]  # (section id, score), best first: what was retrieved
    cited: tuple[int, ...]  # the sections the verdict rests on, a subset of `sections`
    reason: str  # one French sentence
    skipped: bool  # True: no section close enough, code decided without a model call
    fallback: bool = (
        False  # True: the model's verdict was invalid twice, code decided (`decide.fallback_by_code`)
    )

    def record(self) -> dict[str, Any]:
        """The `feedback_need.grounding` JSONB, as migration 0015 documents it."""
        return {
            "sections": [{"chunk_id": i, "score": s} for i, s in self.sections],
            "cited": list(self.cited),
            "read_kind": self.read_kind,
            "skipped": self.skipped,
            "fallback": self.fallback,
            "reason": self.reason,
        }
