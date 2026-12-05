"""`assess_impact` node of the `prioritize` graph (ARCHITECTURE §4.3, T5.2): one candidate → an Impact level
with its justification and citations, and a T-shirt effort.

- The model picks a **level** of the strategy's Impact scale (`strategy.yaml` `scoring.impact_scale`, its
  French rubric tied to the semester's OKRs); `scoring.py` maps it to its number (hard rule 1). Impact is the
  effect *per customer concerned*: the prompt says Reach is counted apart, so the model neither guesses nor
  double-counts it.
- One call gives Impact and a T-shirt size: the same reading of the same evidence, half the calls on a
  one-request-at-a-time local server. The size is anchored on the backlog's reference stories (the canon,
  with their points) and on what Cadenza already does (`render_modules`). It is the fallback of
  `EffortEstimate`: story points win when a story is estimated (T6.3).
- What the model reads: the request and the evidence code chose (`shown_evidence`: unflagged, scorable,
  one per account in turn), delimited; the OKRs, scale, modules and references, trusted, in the system part.
  No count of anything.
- The code check (hard rule 2), on the router's single retry: every citation is the index of a shown item,
  and no figure in the texts is absent from what the model was given.
"""

from collections.abc import Callable, Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import Check, LLMRouter
from app.core.prompts import load_prompt
from app.domain.scoring import (
    IMPACT_LEVELS,
    TSHIRTS,
    EffortEstimate,
    ImpactAssessment,
    ImpactLevel,
    TShirt,
)
from app.graphs.analyze_extract import render_modules
from app.graphs.prioritize_llm import (
    Answers,
    CallReport,
    Request,
    Shown,
    ask_each,
    check_citations,
    fr_number,
    invented_numbers,
    numbers_in,
    render_candidate,
    render_evidence,
    render_okrs,
)
from app.graphs.prioritize_store import CandidateSource
from app.seed.world import World

PROMPT = load_prompt("assess_impact")


class Assessment(BaseModel):
    justification: str = Field(
        min_length=20,
        max_length=700,
        description="Deux ou trois phrases : ce que décrivent les retours → niveau.",
    )
    impact: ImpactLevel
    citations: list[int] = Field(
        min_length=1, max_length=3, description="Index des retours (1 à 3) qui justifient le niveau."
    )
    effort_rationale: str = Field(min_length=10, max_length=400, description="Ce qu'il faudrait construire.")
    effort: TShirt


def system_prompt(world: World) -> str:
    """The trusted context of every assess call of a run, rendered from the canon."""
    rules = world.strategy.scoring
    scale = {s.level: s for s in rules.impact_scale}
    references = [b for b in world.backlog if b.reference and b.points is not None]
    return PROMPT.render_system(
        okrs=render_okrs(world.strategy.okrs),
        impact_scale="\n".join(
            f"- `{level}` ({scale[level].label}) : {scale[level].rubric.strip()}"
            for level in reversed(IMPACT_LEVELS)
        ),
        modules=render_modules(world.modules),
        references="\n".join(f"- « {b.title} » : {b.points} points" for b in references),
        tshirts=", ".join(f"{t} = {fr_number(rules.effort_tshirt_points[t])}" for t in TSHIRTS),
    )


def messages_for(system: str, source: CandidateSource, shown: Sequence[Shown]) -> list[BaseMessage]:
    return [
        SystemMessage(system),
        HumanMessage(PROMPT.render_user(candidat=render_candidate(source), retours=render_evidence(shown))),
    ]


def assessment_check(allowed: set[Decimal], shown: int) -> Check[Assessment]:
    """Citations among the shown items; no figure the model was not given."""

    def check(answer: Assessment) -> Assessment:
        errors: list[str] = []
        try:
            citations = check_citations(answer.citations, shown)
        except ValueError as e:
            errors.append(str(e))
            citations = answer.citations
        invented = invented_numbers(f"{answer.justification}\n{answer.effort_rationale}", allowed)
        if invented:
            errors.append(
                f"chiffres absents des retours, des OKR et des stories : {', '.join(invented)} ; "
                "écris sans chiffre (le code compte)"
            )
        if errors:
            raise ValueError(" ; ".join(errors))
        return answer.model_copy(update={"citations": citations})

    return check


def to_domain(
    answer: Assessment, shown: Sequence[Shown], points: float | None
) -> tuple[ImpactAssessment, EffortEstimate]:
    """The answer as scoring reads it: cited indices become feedback ids; story points win over the size."""
    ids = {s.index: s.evidence.feedback_id for s in shown}
    return (
        ImpactAssessment(level=answer.impact, cited_feedback_ids=tuple(ids[i] for i in answer.citations)),
        EffortEstimate(points=points, tshirt=answer.effort),
    )


async def assess(
    router: LLMRouter,
    items: Sequence[tuple[CandidateSource, Sequence[Shown]]],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
) -> Answers[Assessment]:
    """Each `(candidate, shown evidence)` in order, one call at a time."""
    system = system_prompt(world)
    requests: list[Request[Assessment]] = []
    for source, shown in items:
        if not shown:
            raise ValueError(f"{source.id}: no evidence to show the model")
        messages = messages_for(system, source, shown)
        # what the model read, without the markup: a block's index is a citation, not a figure it may use
        allowed = numbers_in(system) | numbers_in(f"{source.title} {source.description}")
        allowed |= {n for s in shown for n in numbers_in(s.text)}
        requests.append(Request(source.id, messages, assessment_check(allowed, len(shown))))
    return await ask_each(router, Assessment, requests, on_call)
