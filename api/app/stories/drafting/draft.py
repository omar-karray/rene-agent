"""`StoryDrafter` (S1): the draft and the revision, one model call each, checked by code (hard rule 2).

`draft` reads a `StoryInput` (`draft_story` v3); `revise` reads the same input, the current story under the
same need numbers, and the critic's fixes (`revise_story` v3). Both answer a `StoryDraft`, go through the same
checks (`check.check_draft`) and mapping (`check.to_story`), so a revision can only cite what a draft could.
They raise `LLMUnavailable` (provider unreachable) or `LLMOutputError` (invalid after the retry).

- **Rendered once** from the canon: the modules, the personas, the format example, the persona ids and the
  modules' names. **Per call**: the cited wiki headings (the system part's last section, so a provider's
  prompt cache keeps the rest) and the user part.
- **The name check** reads the masker's lexicon (`names`, a `redaction.Pseudonymizer`): read at each call, so
  a feedback author ingested a second ago is known, compiled again only when the names changed. The app
  passes `pii_sources.live_pseudonymizer()` (our files and database), the host eval
  `file_pseudonymizer(repo)`, the tests fixed names.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.core.llm import LLMRouter, Structured
from app.core.model_io import render_modules
from app.core.prompts import Prompt, load_prompt
from app.core.redaction import Pseudonymizer
from app.seed.world import World
from app.stories.basis.model import StoryInput
from app.stories.basis.problems import problem_index
from app.stories.drafting.check import check_draft, source_figures, to_story
from app.stories.drafting.render import (
    reference_example,
    render_critique,
    render_documentation,
    render_draft,
    render_example,
    render_needs,
    render_personas,
    render_problems,
    render_request,
)
from app.stories.drafting.schema import StoryDraft
from app.stories.model import UserStory
from app.stories.review.invest import InvestCriterion

PROMPT = load_prompt("draft_story")
REVISE_PROMPT = load_prompt("revise_story")


@dataclass(frozen=True)
class Drafted:
    story: UserStory  # with `evidence_needs`, `evidence_ids`, `problem` and `module` set by code
    problem_index: int | None  # the theme problem it solves, 1-based; None: none
    provider: str
    model: str
    attempts: int
    seconds: float
    prompt: str  # the prompt's ref (`draft_story` or `revise_story` and its version)


@dataclass(frozen=True)
class StoryDrafter:
    """The canon's parts of the prompts, rendered once, and the names a story must not hold."""

    modules: str
    personas: str
    example: str
    persona_ids: frozenset[str]
    module_names: Mapping[str, str]
    names: Pseudonymizer

    @classmethod
    def from_world(cls, world: World, names: Pseudonymizer) -> "StoryDrafter":
        return cls(
            modules=render_modules(world.modules),  # the catalogue the analysis reads
            personas=render_personas(world.personas, world.company.segments),
            example=render_example(reference_example(world.backlog)),
            persona_ids=frozenset(p.id for p in world.personas),
            module_names={m.id: m.name for m in world.modules},
            names=names,
        )

    def _system(self, prompt: Prompt, story_input: StoryInput, **canon: str) -> SystemMessage:
        return SystemMessage(
            prompt.render_system(
                modules=self.modules,
                personas=self.personas,
                **canon,
                documentation=render_documentation(story_input.headings),
            )
        )

    def _blocks(self, story_input: StoryInput) -> dict[str, str]:
        return {
            "demande": render_request(story_input),
            "problemes": render_problems(story_input.problems),
            "retours": render_needs(story_input.needs, self.module_names),
        }

    def messages(self, story_input: StoryInput) -> list[BaseMessage]:
        """What `draft` sends."""
        user = PROMPT.render_user(**self._blocks(story_input))
        return [self._system(PROMPT, story_input, example=self.example), HumanMessage(user)]

    def revise_messages(
        self, story_input: StoryInput, story: UserStory, critique: Sequence[InvestCriterion]
    ) -> list[BaseMessage]:
        """What `revise` sends: the story with its cited needs and its problem under this prompt's numbers."""
        index = {need.ref: n for n, need in enumerate(story_input.needs, start=1)}
        cited = [index[ref] for ref in story.evidence_needs if ref in index]  # a draft cites only these
        current = render_draft(story, cited, problem_index(story.problem, story_input.problems))
        user = REVISE_PROMPT.render_user(
            **self._blocks(story_input), story=current, critique=render_critique(critique)
        )
        return [self._system(REVISE_PROMPT, story_input), HumanMessage(user)]

    async def _ask(
        self, router: LLMRouter, story_input: StoryInput, messages: list[BaseMessage]
    ) -> Structured[StoryDraft]:
        lexicon = await self.names.lexicon()
        figures = source_figures(story_input, self.modules)
        check = check_draft(
            len(story_input.needs), len(story_input.problems), self.persona_ids, lexicon, figures
        )
        return await router.structured(StoryDraft, messages, check=check)

    @staticmethod
    def _drafted(result: Structured[StoryDraft], story_input: StoryInput, prompt: Prompt) -> Drafted:
        return Drafted(
            story=to_story(result.value, story_input.needs, story_input.problems),
            problem_index=result.value.problem,
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
            prompt=prompt.ref,
        )

    async def draft(self, router: LLMRouter, story_input: StoryInput) -> Drafted:
        result = await self._ask(router, story_input, self.messages(story_input))
        return self._drafted(result, story_input, PROMPT)

    async def revise(
        self,
        router: LLMRouter,
        story_input: StoryInput,
        story: UserStory,
        critique: Sequence[InvestCriterion],
    ) -> Drafted:
        """The story rewritten on the critic's fixes, checked and mapped exactly as a draft (same needs, same
        numbers)."""
        result = await self._ask(router, story_input, self.revise_messages(story_input, story, critique))
        return self._drafted(result, story_input, REVISE_PROMPT)
