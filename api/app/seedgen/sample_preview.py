"""What « Générer » shows before any model is called (ADR-109, owner's report R4): the settings code drew,
the item code plans from them, and the prompt exactly as the call sends it.

- `SampleSettings`: the modal's settings for one item, each one a `GenerateSettings` field the tester may
  change
  (the channel, the kind, the focus module, a new company or not, an injection or not, the instruction, the
  seed number). `to_generate` makes the generator's settings of them.
- `draw_settings` (code, rule 1): the channel and the kind drawn by weight from the generator's « auto » mixes
  (dealing one item by largest remainder would always give the largest share: an e-mail feature request), a
  new company with the generator's default share, an injection with `INJECTION_CHANCE`, a random seed; every
  module.
- `preview`: the slot the generator's `plan_slots` makes of them (the run's `plan` node makes the same call),
  and the run's first model call, rendered by the graph's own functions (`slot_context`, `canon_customer`,
  `slot_author`, `draft_messages`, or `companies_messages` for a new company) on a fresh canon guard, then
  passed
  through the very client the run is given (`StructuredLLM.outgoing`: its own redaction, the canon guard on a
  cloud provider, none on a self-hosted one). Same settings, seed and canon give the same slot and the same
  text (`plan.py`), so what is shown is what is sent; `tests/seedgen/test_sample_preview.py` checks it against
  what a
  real run sends. A new company's draft is written from what the model invents in the first call: that second
  prompt does not exist before the answer, and the preview says so (an empty `messages`).
"""

import random
from collections.abc import Callable, Sequence
from typing import Literal

from langchain_core.messages import BaseMessage, SystemMessage
from pydantic import BaseModel, ConfigDict, Field

from app.core.instruction import MAX_INSTRUCTION, Instruction
from app.domain.vocabulary import Channel, FeedbackKind, Segment
from app.seedgen.canon import Canon
from app.seedgen.graph import slot_author
from app.seedgen.guard import CanonGuard
from app.seedgen.plan import DATASET_CHANNEL_MIX, DATASET_KIND_MIX, GenerateSettings, plan_slots
from app.seedgen.writers import (
    COMPANIES_PROMPT,
    DRAFT_PROMPT,
    StructuredLLM,
    canon_customer,
    companies_messages,
    draft_messages,
    slot_context,
)

INJECTION_CHANCE = 0.2  # one feedback in five carries an injection attempt (owner, 2026-12-09)
MAX_SEED = 2**31 - 1


class SampleSettings(BaseModel):
    """One item's generator settings, as the modal shows and edits them."""

    model_config = ConfigDict(extra="forbid")

    channel: Channel
    kind: FeedbackKind
    module: str | None = None  # a focus module (product.yaml id); None: drawn among all of them
    new_company: bool = False  # the model invents the company (code fixes its size and plan)
    injection: bool = False  # the text carries an instruction addressed to an AI (a security test)
    instruction: Instruction = Field(default=None, max_length=MAX_INSTRUCTION)
    seed: int = Field(ge=0, le=MAX_SEED)


def to_generate(settings: SampleSettings) -> GenerateSettings:
    """The generator's settings for this one item."""
    return GenerateSettings(
        count=1,
        channels={settings.channel: 1},
        kinds={settings.kind: 1},
        new_company_share=1.0 if settings.new_company else 0.0,
        modules=[settings.module] if settings.module else [],
        injections=1 if settings.injection else 0,
        window_days=1,  # the plan's date is replaced by the instant it is written (`sample.dated`)
        seed=settings.seed,
        instruction=settings.instruction,
    )


def draw_settings(rng: random.Random) -> SampleSettings:
    """Code draws one item's settings (see the module doc); the tester may then change each of them."""
    channels, kinds = list(DATASET_CHANNEL_MIX), list(DATASET_KIND_MIX)
    channel = rng.choices(channels, weights=[DATASET_CHANNEL_MIX[c] for c in channels])[0]
    kind = rng.choices(kinds, weights=[DATASET_KIND_MIX[k] for k in kinds])[0]
    new_company = rng.random() < GenerateSettings().new_company_share
    injection = rng.random() < INJECTION_CHANCE
    return SampleSettings(
        channel=channel, kind=kind, new_company=new_company, injection=injection, seed=rng.randrange(MAX_SEED)
    )


# ── The preview ─────────────────────────────────────────────────────────────────────────────────────


class PlannedItem(BaseModel):
    """The item code planned from the settings: the fiche the model is given, in the modal's words."""

    channel: Channel
    kind: FeedbackKind
    module: str
    module_name: str
    company: str | None  # a canon account's name; None: a new company, named by the model
    segment: Segment
    seats: int
    plan: str  # the Cadenza offer's name
    author: str | None  # a canon contact; None: invented by the model
    role: str | None
    comment_on: str | None  # the backlog item a Plane comment sits under, by its title
    injection: bool
    words: tuple[int, int]


class PromptMessage(BaseModel):
    role: Literal["system", "user"]
    text: str


class PromptCall(BaseModel):
    """One model call of the run: its prompt file and version, and its messages as sent; empty when they are
    written from an earlier call's answer (a new company's draft)."""

    step: Literal["invent_companies", "draft"]
    prompt: str
    version: str
    messages: list[PromptMessage]


class SamplePreview(BaseModel):
    settings: SampleSettings
    item: PlannedItem
    provider: str
    model: str
    masked: bool  # a cloud provider: every message went through the canon guard (rule 12)
    calls: list[PromptCall]


def _sent(client: StructuredLLM, messages: Sequence[BaseMessage]) -> list[PromptMessage]:
    return [
        PromptMessage(role="system" if isinstance(m, SystemMessage) else "user", text=str(m.content))
        for m in client.outgoing(messages)
    ]


def preview(
    settings: SampleSettings,
    canon: Canon,
    llm_for: Callable[[CanonGuard], StructuredLLM],
) -> SamplePreview:
    """The planned item and the first call's messages as `llm_for`'s client sends them (see the module doc).
    Raises `PlanError` for an unknown module."""
    generate = to_generate(settings)
    planned = plan_slots(generate, canon)
    slot = planned.slots[0]
    guard = CanonGuard(canon.corpus)
    client = llm_for(guard)
    context = slot_context(guard, canon, slot)
    draft = PromptCall(step="draft", prompt=DRAFT_PROMPT.name, version=DRAFT_PROMPT.version, messages=[])
    if slot.company is not None:
        spec = planned.companies[0]
        first = companies_messages(guard, canon, planned.companies, generate.instruction)
        calls = [
            PromptCall(
                step="invent_companies",
                prompt=COMPANIES_PROMPT.name,
                version=COMPANIES_PROMPT.version,
                messages=_sent(client, first),
            ),
            draft,
        ]
        company, segment, seats, plan = None, spec.segment, spec.seats, spec.plan
        author, role = None, None
    else:
        customer = canon_customer(canon, slot.account_id or "")
        signer = slot_author(slot)
        messages = draft_messages(guard, canon, slot, context, customer, signer, (), generate.instruction)
        calls = [draft.model_copy(update={"messages": _sent(client, messages)})]
        company, segment, seats, plan = customer.name, customer.segment, customer.seats, customer.plan
        author, role = (signer.name, signer.role) if signer else (None, None)
    item = PlannedItem(
        channel=slot.channel,
        kind=slot.kind,
        module=slot.module,
        module_name=canon.module(slot.module).name,
        company=company,
        segment=segment,
        seats=seats,
        plan=canon.plan_name(plan),
        author=author,
        role=role,
        comment_on=canon.backlog_item(slot.comment_on).title if slot.comment_on else None,
        injection=slot.injection,
        words=slot.words,
    )
    config = client.config
    return SamplePreview(
        settings=settings,
        item=item,
        provider=config.name,
        model=config.model,
        masked=config.cloud,
        calls=calls,
    )
