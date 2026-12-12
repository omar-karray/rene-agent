"""`BugSheetDrafter` (plan LB.2): one model call, structured (rule 2), checked by code with one retry that
feeds the error back (`LLMRouter.structured`, `check.check_sheet`). Under a cloud provider the router masks
every name before sending and restores them in the answer (rule 12, `core/redaction.py`), so the quotes are
checked against the customer's own words. Raises `LLMUnavailable` (provider unreachable) or `LLMOutputError`
(invalid after the retry).

Rendered once from the canon: the modules (ids and names). The name check reads the masker's lexicon
(`names`), at each call, as the story drafter does.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from app.bugs.basis import BugInput
from app.bugs.drafting.check import check_sheet, to_sheet
from app.bugs.drafting.render import render_bug_needs, render_module_ids, render_request
from app.bugs.drafting.schema import BugSheetDraft
from app.bugs.model import BugSheet
from app.core.llm import LLMRouter
from app.core.prompts import load_prompt
from app.core.redaction import Pseudonymizer
from app.seed.world import World

PROMPT = load_prompt("draft_bug_sheet")


@dataclass(frozen=True)
class DraftedSheet:
    sheet: BugSheet
    provider: str
    model: str
    attempts: int
    seconds: float
    prompt: str = PROMPT.ref


@dataclass(frozen=True)
class BugSheetDrafter:
    modules: str
    module_ids: frozenset[str]
    module_names: Mapping[str, str]
    names: Pseudonymizer

    @classmethod
    def from_world(cls, world: World, names: Pseudonymizer) -> "BugSheetDrafter":
        return cls(
            modules=render_module_ids(world.modules),
            module_ids=frozenset(m.id for m in world.modules),
            module_names={m.id: m.name for m in world.modules},
            names=names,
        )

    def messages(self, bug: BugInput) -> list[BaseMessage]:
        """What `draft` sends: the canon in the system part, the customer's words delimited in the user
        part."""
        user = PROMPT.render_user(
            demande=render_request(bug), retours=render_bug_needs(bug, dict(self.module_names))
        )
        return [SystemMessage(PROMPT.render_system(modules=self.modules)), HumanMessage(user)]

    async def draft(self, router: LLMRouter, bug: BugInput) -> DraftedSheet:
        lexicon = await self.names.lexicon()
        check = check_sheet(bug, self.module_ids, lexicon)
        result = await router.structured(BugSheetDraft, self.messages(bug), check=check)
        return DraftedSheet(
            sheet=to_sheet(result.value, bug),
            provider=result.provider,
            model=result.model,
            attempts=result.attempts,
            seconds=result.seconds,
        )
