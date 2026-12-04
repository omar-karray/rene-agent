"""`invest_critic` step of the `stories` graph (ARCHITECTURE §4.4, T6.2): a drafted story → an INVEST verdict.

- What the model reads: the story, in the field form it was drafted in, delimited as `<story>` and defused (it
  was written by a model from customer words, hard rule 11). The system part holds the rubric, with an
  ok / fragile / ko anchor for each letter, and the product's modules (trusted canon), so « independent »
  and « valuable » are judged against what Cadenza already does.
- What the model returns (`InvestCritique`): six fixed fields, one per letter, each a level, a reason and a
  fix. Fixed fields rather than a list: the model cannot skip a letter or name one twice.
- What code checks (hard rule 2, on the router's single retry, the reason fed back in French): a `fragile`
  or `ko` level needs a fix, since the revise step and the PO act on it. What code normalises without
  refusing: a fix given with `ok` is dropped (nothing to fix; a refusal would spend a retry on a harmless
  extra).
- What code decides (`domain/invest.py`): whether the story passes (no `ko`) and whether the graph revises it.
"""

from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import LLMRouter
from app.core.prompts import load_prompt
from app.domain.invest import INVEST_KEYS, InvestCriterion, Level
from app.domain.story import UserStory
from app.graphs.analyze_extract import render_modules
from app.graphs.stories_draft import render_story
from app.seed.world import World

PROMPT = load_prompt("invest_critic")


class InvestCheck(BaseModel):
    level: Level
    reason: str = Field(min_length=10, max_length=300, description="Ce que tu as vu dans la story.")
    fix: str | None = Field(
        default=None, max_length=300, description="Une correction concrète si fragile ou ko, sinon null."
    )


class InvestCritique(BaseModel):
    """The model's answer: one check per INVEST letter, in order."""

    independent: InvestCheck
    negotiable: InvestCheck
    valuable: InvestCheck
    estimable: InvestCheck
    small: InvestCheck
    testable: InvestCheck


def check_critique(critique: InvestCritique) -> InvestCritique:
    """A `fragile` or `ko` level without a fix is refused; a fix given with `ok` is dropped."""
    missing = [
        key
        for key in INVEST_KEYS
        if getattr(critique, key).level != "ok" and not (getattr(critique, key).fix or "").strip()
    ]
    if missing:
        raise ValueError(
            f"critères {', '.join(missing)} : un niveau fragile ou ko demande une correction concrète "
            "dans `fix`"
        )
    return critique.model_copy(
        update={
            key: getattr(critique, key).model_copy(update={"fix": None})
            for key in INVEST_KEYS
            if getattr(critique, key).level == "ok"
        }
    )


def to_criteria(critique: InvestCritique) -> tuple[InvestCriterion, ...]:
    """The answer as the verdict keeps it: the six criteria in INVEST order, texts trimmed."""
    criteria = []
    for key in INVEST_KEYS:
        check: InvestCheck = getattr(critique, key)
        fix = check.fix.strip() if check.fix else None
        criteria.append(InvestCriterion(key=key, level=check.level, reason=check.reason.strip(), fix=fix))
    return tuple(criteria)


@dataclass(frozen=True)
class Critiqued:
    criteria: tuple[InvestCriterion, ...]
    provider: str
    model: str
    attempts: int
    seconds: float
    prompt: str = PROMPT.ref


@dataclass(frozen=True)
class StoryCritic:
    """The rubric and the modules, rendered once from the canon; `critique` is one model call."""

    system: str

    @classmethod
    def from_world(cls, world: World) -> "StoryCritic":
        return cls(system=PROMPT.render_system(modules=render_modules(world.modules)))

    def messages(self, story: UserStory) -> list[BaseMessage]:
        return [SystemMessage(self.system), HumanMessage(PROMPT.render_user(story=render_story(story)))]

    async def critique(self, router: LLMRouter, story: UserStory) -> Critiqued:
        """Raises `LLMUnavailable` (provider unreachable) or `LLMOutputError` (invalid after the retry)."""
        result = await router.structured(InvestCritique, self.messages(story), check=check_critique)
        return Critiqued(
            criteria=to_criteria(result.value),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
        )
