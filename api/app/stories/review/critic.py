"""`StoryCritic` (S2; review D9): the INVEST critic, one model call, checked by code.

v1 read the story only: it judged « valuable » without the customers' reason and « independent » without the
request's other stories. v2 reads, as delimited data, the needs' statements behind the story, the problem it
solves, and the titles of the request's other stories (`invest_critic` v2). The answer's schema
(`InvestCritique`, six fixed fields, level, reason, fix) and its check move from v1's
`graphs/stories_critic.py` unchanged; code decides `passed` and the loop (`invest.py`).

- What the model reads: in the system part, the rubric with an ok / fragile / ko anchor per letter and the
  product's modules (trusted canon); in the user part, four blocks, each defused (hard rule 11): `<story>`
  (model text written from customer words), `<besoins_cites>` (René's statements of the cited needs, one per
  line), `<probleme>` (the theme problem the story names, model text) and `<autres_stories>` (titles).
- What the model returns (`InvestCritique`): six fixed fields, one per letter, each a level, a reason and a
  fix. Fixed fields rather than a list: the model cannot skip a letter or name one twice.
- What code checks (hard rule 2, on the router's single retry, the reason fed back in French): a `fragile`
  or `ko` level needs a fix. A fix given with `ok` is dropped, not refused (a refusal would spend a retry on
  a harmless extra).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.core.llm import LLMRouter
from app.core.model_io import defuse, render_modules
from app.core.prompts import load_prompt
from app.seed.world import World
from app.stories.drafting.render import render_story
from app.stories.model import UserStory
from app.stories.review.invest import INVEST_KEYS, InvestCriterion, Level

PROMPT = load_prompt("invest_critic")
NO_NEED, NO_PROBLEM, NO_SIBLING = "(aucun)", "(aucun)", "(aucune)"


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


def render_lines(items: Sequence[str], empty: str) -> str:
    """One item per line, defused (model text written from customer words); `empty` when there is none."""
    lines = [f"- {' '.join(item.split())}" for item in items if item.strip()]
    return defuse("\n".join(lines)) if lines else empty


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

    def messages(
        self, story: UserStory, needs: Sequence[str], siblings: Sequence[str] = ()
    ) -> list[BaseMessage]:
        user = PROMPT.render_user(
            story=render_story(story),
            besoins_cites=render_lines(needs, NO_NEED),
            probleme=defuse(" ".join(story.problem.split())) if story.problem else NO_PROBLEM,
            autres_stories=render_lines(siblings, NO_SIBLING),
        )
        return [SystemMessage(self.system), HumanMessage(user)]

    async def critique(
        self,
        router: LLMRouter,
        story: UserStory,
        needs: Sequence[str],
        siblings: Sequence[str] = (),
    ) -> Critiqued:
        """`needs`: the statements of the needs the story cites; `siblings`: the titles of the request's
        other stories. Raises `LLMUnavailable` (provider unreachable) or `LLMOutputError` (invalid after the
        retry)."""
        result = await router.structured(
            InvestCritique, self.messages(story, needs, siblings), check=check_critique
        )
        return Critiqued(
            criteria=to_criteria(result.value),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
        )
