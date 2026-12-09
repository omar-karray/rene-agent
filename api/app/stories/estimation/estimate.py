"""`StoryEstimator` (S2, moved from v1's `graphs/stories_estimate.py` unchanged): Fibonacci points relative to
the reference stories, one model call, every comparison checked against the points (`scale.consistent`), no
invented figure; code sets `split_suggested`. The answer's schema (`EstimateAnswer`) moves with it.

- What the model reads: the story, delimited as `<story>` and defused (hard rule 11), in the user part; in the
  system part (trusted canon) the scale, the product's modules and **every** reference story of the canon,
  with its points, ordered by code from the most similar to the least (`references.ranked`). The similarities
  are not shown: they order the list, they are not an argument. Showing every reference, not the nearest few,
  lets the comparisons bracket the points from below and above.
- What the model returns (`EstimateAnswer`): one comparison per reference (why, then « la story est plus
  petite », comparable or « plus grosse », the story named as the subject: `RELATION_OF`), then the points, a
  rationale of 2 to 4 sentences, 1 to 4 complexity drivers, and sub-story titles at 21. The comparisons come
  first in the schema so the model compares before it commits to a number.
- What code checks (hard rule 2, on the router's single retry, every reason fed back in French): each shown
  reference compared exactly once and no other; each relation consistent with the points; a rationale of 2
  to 4 sentences; no figure absent from what the model read (`invented_numbers`, ADR-034); above 13 points,
  at least 2 sub-stories.
- What code sets: `split_suggested`, the sub-stories dropped at 13 or less, the comparisons in the order
  shown, the similarities (2 decimals) for the PO's screen.
"""

import asyncio
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.embeddings import Embedder, Vector
from app.core.llm import Check, LLMRouter
from app.core.model_io import render_modules
from app.core.prompts import load_prompt
from app.core.text_checks import invented_numbers, sentences
from app.seed.world import World
from app.stories.drafting.render import render_story
from app.stories.estimation.references import ranked, references_of, story_text
from app.stories.estimation.scale import (
    FIBONACCI,
    Area,
    Comparison,
    Driver,
    Estimate,
    Points,
    Reference,
    ReferenceShown,
    Relation,
    consistent,
    split_suggested,
)
from app.stories.model import UserStory

PROMPT = load_prompt("estimate_story")
MIN_SENTENCES, MAX_SENTENCES = 2, 4
MIN_SPLIT = 2


# ── What the model returns ──────────────────────────────────────────────────────────────────────────


# The model's words for a relation name their subject, the story: a bare « plus_grosse » was read either way
# by the local model (« the reference is bigger »), which contradicted its own points on 3 runs of 3 (G1,
# T6.3 leave-one-out). Stored and served relations keep the short names (`scale.Relation`).
AnswerRelation = Literal["la_story_est_plus_petite", "comparable", "la_story_est_plus_grosse"]
RELATION_OF: dict[AnswerRelation, Relation] = {
    "la_story_est_plus_petite": "plus_petite",
    "comparable": "comparable",
    "la_story_est_plus_grosse": "plus_grosse",
}
_IN_WORDS: dict[Relation, str] = {
    "plus_petite": "la story est plus petite que",
    "comparable": "la story est comparable à",
    "plus_grosse": "la story est plus grosse que",
}


class ComparisonAnswer(BaseModel):
    """The reason comes before the verdict, so the model compares in words before it picks a relation."""

    reference_id: str = Field(
        max_length=10, description="L'identifiant de la référence, tel qu'il est listé ci-dessus."
    )
    why: str = Field(min_length=10, max_length=300)
    relation: AnswerRelation


class DriverAnswer(BaseModel):
    area: Area
    why: str = Field(min_length=10, max_length=300)


class EstimateAnswer(BaseModel):
    comparisons: list[ComparisonAnswer] = Field(min_length=1, max_length=8)
    points: Points
    rationale: str = Field(min_length=20, max_length=800, description="2 à 4 phrases.")
    drivers: list[DriverAnswer] = Field(min_length=1, max_length=4)
    split: list[str] = Field(default_factory=list, max_length=3, description="Seulement à 21 points.")


# ── What the model reads ────────────────────────────────────────────────────────────────────────────


def render_references(shown: Sequence[tuple[Reference, float]]) -> str:
    """Each reference with its id and points, in the order code chose; no similarity (see the module doc)."""
    return "\n\n".join(f"### {ref.id} · {ref.points} points\n{ref.text}" for ref, _ in shown)


def _figures(text: str) -> set[Decimal]:
    """Every figure of a text, as `invented_numbers` reads them (« 1 000 » is 1 and 0)."""
    return {Decimal(x.replace(",", ".")) for x in invented_numbers(text, set())}


def allowed_figures(story: UserStory, shown: Sequence[Reference]) -> set[Decimal]:
    """The figures the model read: the references' points and the digits of their ids (« BL-03 » reads as 3),
    and what the story and the references write themselves. The answer's own points are added by the check."""
    allowed = {Decimal(ref.points) for ref in shown}
    for ref in shown:
        allowed |= _figures(ref.id)
    allowed |= _figures(story_text(story))
    for ref in shown:
        allowed |= _figures(ref.text)
    return allowed


# ── Code checks ─────────────────────────────────────────────────────────────────────────────────────


def check_estimate(shown: Sequence[Reference], allowed: set[Decimal]) -> Check[EstimateAnswer]:
    """The checks a schema cannot make; every failure is listed and fed back on the single retry."""
    by_id = {ref.id: ref for ref in shown}
    order = {ref.id: n for n, ref in enumerate(shown)}

    def check(answer: EstimateAnswer) -> EstimateAnswer:
        errors: list[str] = []
        ids = [c.reference_id.strip() for c in answer.comparisons]
        if unknown := sorted({i for i in ids if i not in by_id}):
            errors.append(
                f"références inconnues {', '.join(unknown)} : compare seulement aux références montrées "
                f"({', '.join(by_id)})"
            )
        if repeated := sorted({i for i in ids if ids.count(i) > 1}):
            errors.append(f"une seule comparaison par référence : {', '.join(repeated)} en a plusieurs")
        if missing := [i for i in by_id if i not in ids]:
            errors.append(f"compare aussi la story à {', '.join(missing)} : une comparaison par référence")
        for c in answer.comparisons:
            ref = by_id.get(c.reference_id.strip())
            relation = RELATION_OF[c.relation]
            if ref is not None and not consistent(answer.points, relation, ref.points):
                errors.append(
                    f"« {_IN_WORDS[relation]} {ref.id} ({ref.points} points) » contredit tes {answer.points} "
                    f"points : plus grosse que la référence demande au moins {ref.points} points, plus "
                    "petite au plus, comparable au plus un cran d'écart sur l'échelle ; corrige la relation "
                    "ou les points"
                )
        n = sentences(answer.rationale)
        if not MIN_SENTENCES <= n <= MAX_SENTENCES:
            errors.append(f"rationale a {n} phrase(s) : il en faut de {MIN_SENTENCES} à {MAX_SENTENCES}")
        texts = [answer.rationale, *(c.why for c in answer.comparisons), *(d.why for d in answer.drivers)]
        if invented := invented_numbers("\n".join(texts), allowed | {Decimal(answer.points)}):
            errors.append(
                f"chiffres absents de ce que tu as lu : {', '.join(invented)} ; aucun chiffre hors points "
                "des références"
            )
        if split_suggested(answer.points) and len(answer.split) < MIN_SPLIT:
            errors.append(
                f"{answer.points} points : propose 2 ou 3 sous-stories livrables seules dans `split`"
            )
        if errors:
            raise ValueError(" ; ".join(errors))
        return answer.model_copy(
            update={
                "comparisons": sorted(answer.comparisons, key=lambda c: order[c.reference_id.strip()]),
                "split": [s.strip() for s in answer.split] if split_suggested(answer.points) else [],
            }
        )

    return check


def to_estimate(answer: EstimateAnswer, shown: Sequence[tuple[Reference, float]]) -> Estimate:
    """The checked answer as the story keeps it, with what code computed."""
    by_id = {ref.id: ref for ref, _ in shown}

    def comparison(c: ComparisonAnswer) -> Comparison:
        ref = by_id[c.reference_id.strip()]  # the check refused any id not shown
        return Comparison(
            reference_id=ref.id,
            title=ref.title,
            points=ref.points,
            relation=RELATION_OF[c.relation],
            why=c.why.strip(),
        )

    return Estimate(
        points=answer.points,
        rationale=answer.rationale.strip(),
        prompt=PROMPT.ref,
        references_shown=tuple(
            ReferenceShown(reference_id=r.id, title=r.title, points=r.points, similarity=round(s, 2))
            for r, s in shown
        ),
        comparisons=tuple(comparison(c) for c in answer.comparisons),
        drivers=tuple(Driver(area=d.area, why=d.why.strip()) for d in answer.drivers),
        split_suggested=split_suggested(answer.points),
        split=tuple(answer.split),
    )


# ── The step ────────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Estimated:
    estimate: Estimate
    provider: str
    model: str
    attempts: int
    seconds: float


@dataclass
class StoryEstimator:
    """The references and the modules, from the canon. The references are embedded once, on the first
    estimate (the embedder is built on first use, not at API start); `estimate` is one model call."""

    references: tuple[Reference, ...]
    modules: str
    embedder: Callable[[], Embedder]  # `get_embedder` in the API, `FakeEmbedder` in the tests
    _vectors: list[tuple[Reference, Vector]] | None = field(default=None, init=False, repr=False)

    @classmethod
    def from_world(cls, world: World, embedder: Callable[[], Embedder]) -> "StoryEstimator":
        return cls(references=references_of(world), modules=render_modules(world.modules), embedder=embedder)

    async def rank(self, story: UserStory) -> list[tuple[Reference, float]]:
        """Every reference with its cosine similarity to the story, most similar first (ties by id).
        `embed` is CPU-bound: it runs in a thread, off the event loop."""
        embedder = self.embedder()
        if self._vectors is None:  # two first calls at once both embed: same result, no harm
            vectors = await asyncio.to_thread(embedder.embed, [r.text for r in self.references])
            self._vectors = list(zip(self.references, vectors, strict=True))
        [vector] = await asyncio.to_thread(embedder.embed, [story_text(story)])
        return ranked(self._vectors, vector)

    def messages(self, story: UserStory, shown: Sequence[tuple[Reference, float]]) -> list[BaseMessage]:
        system = PROMPT.render_system(
            scale=", ".join(map(str, FIBONACCI)),
            references=render_references(shown),
            count=str(len(shown)),
            ids=", ".join(ref.id for ref, _ in shown),
            modules=self.modules,
        )
        return [SystemMessage(system), HumanMessage(PROMPT.render_user(story=render_story(story)))]

    async def estimate(self, router: LLMRouter, story: UserStory) -> Estimated:
        """Raises `LLMUnavailable`, `LLMOutputError` (invalid after the retry) or `EmbeddingError`."""
        shown = await self.rank(story)
        references = [ref for ref, _ in shown]
        result = await router.structured(
            EstimateAnswer,
            self.messages(story, shown),
            check=check_estimate(references, allowed_figures(story, references)),
        )
        return Estimated(
            estimate=to_estimate(result.value, shown),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
        )
