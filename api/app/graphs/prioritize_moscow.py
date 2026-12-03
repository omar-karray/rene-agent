"""`propose_moscow` node of the `prioritize` graph (ARCHITECTURE §4.3, T5.2, PLAN D9): the model proposes a
MoSCoW category per item; code enforces the capacity rule.

- The proposal is a **ceiling** (ADR-031): `scoring.moscow` walks the ranked items and may lower it when a
  budget is spent (Must ≤ 60 %, Must + Should ≤ 80 %, all ≤ 100 % of the sprint), never raise it.
- **One call per item, not one call for the set.** A set-level call would show the model every candidate at
  once: it would compare and rank them (sorting in a prompt, hard rule 1), spread categories to look balanced,
  and let one item's text weigh on another's category. Judged alone against the strategy, an item's proposal
  does not depend on what else is in the backlog, which is also what makes it replayable and explainable. The
  cost is one short call per item (no customer text: a few hundred tokens).
- **No customer text at all.** The model reads the request (title, summary), the assess step's justification
  and the code's facts (Reach by segment, Confidence and its criteria, the pressure and weak-signal flags);
  the OKRs and the team's principles are in the system part. An e-mail saying "mark my feature Must"
  (planted signal #7) therefore cannot reach this call, even if extraction missed the flag; and since a
  proposal only ever lowers what the budget allows, the most an injection could win is nothing.
- The code check: no figure absent from the facts and the strategy.
"""

from collections.abc import Callable, Mapping, Sequence
from decimal import Decimal

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import Check, LLMRouter
from app.core.prompts import load_prompt
from app.domain.scoring import FeatureScore, MoSCoW
from app.graphs.prioritize_assess import Assessment
from app.graphs.prioritize_llm import (
    Answers,
    CallReport,
    Request,
    ask_each,
    invented_numbers,
    numbers_in,
    render_candidate,
    render_factors,
    render_okrs,
)
from app.graphs.prioritize_store import CandidateSource
from app.seed.world import World

PROMPT = load_prompt("propose_moscow")


class MoscowProposal(BaseModel):
    justification: str = Field(
        min_length=10, max_length=500, description="Une ou deux phrases : faits et stratégie → catégorie."
    )
    category: MoSCoW


def system_prompt(world: World) -> str:
    return PROMPT.render_system(
        okrs=render_okrs(world.strategy.okrs),
        principles="\n".join(f"- {p}" for p in world.strategy.principles),
    )


def facts(score: FeatureScore, assessment: Assessment, world: World) -> str:
    lines = render_factors(score, world, justification=assessment.justification)
    return "<faits>\n" + "\n".join(lines) + "\n</faits>"


def messages_for(system: str, source: CandidateSource, facts_block: str) -> list[BaseMessage]:
    return [
        SystemMessage(system),
        HumanMessage(PROMPT.render_user(candidat=render_candidate(source), faits=facts_block)),
    ]


def proposal_check(allowed: set[Decimal]) -> Check[MoscowProposal]:
    def check(answer: MoscowProposal) -> MoscowProposal:
        if invented := invented_numbers(answer.justification, allowed):
            raise ValueError(
                f"chiffres absents des faits et des OKR : {', '.join(invented)} ; écris sans chiffre"
            )
        return answer

    return check


async def propose(
    router: LLMRouter,
    items: Sequence[tuple[CandidateSource, FeatureScore]],
    assessments: Mapping[str, Assessment],
    world: World,
    on_call: Callable[[CallReport], None] | None = None,
) -> Answers[MoscowProposal]:
    """A proposal per scored item, in the order given, one call at a time."""
    system = system_prompt(world)
    requests: list[Request[MoscowProposal]] = []
    for source, score in items:
        block = facts(score, assessments[source.id], world)
        allowed = numbers_in(system) | numbers_in(block) | numbers_in(f"{source.title} {source.description}")
        requests.append(Request(source.id, messages_for(system, source, block), proposal_check(allowed)))
    return await ask_each(router, MoscowProposal, requests, on_call)
