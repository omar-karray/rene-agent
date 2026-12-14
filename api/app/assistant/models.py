"""The models René's chat offers the PO (rev 3), and the check of a choice against them.

The chat's model menu lists every catalog model the PO may pick, from any provider (the environment's
`local` and `mistral`, a console-added one such as `google-ai-studio`): its provider can be chosen now
(enabled, its key set: `LLMRouter.refusal`), and the model is enabled, of scope `product` (a `lab` model is
the bench's only) and verified for the chat: its last verification passed every step the chat needs
(`kit/llm/needs.py`, the same rule as the console's assignment guard, so a model of an environment provider
never verified stays offered until it is, owner 2026-12-11). No new field and no migration: the catalog's
scope and verification decide.

A choice outside that list (a stored choice made stale, an id never offered) is not refused: the turn runs on
the console's choice, as the web falls back silently (`admitted`). Without a catalog (the evals, the tests'
plain router) the environment's product lists are offered as they are.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass

from app.core.llm import LLMRouter
from app.core.llm.config import Privacy
from app.kit.llm.catalog import Catalog, model_id
from app.kit.llm.needs import GraphNeeds, needs_of, unmet

log = logging.getLogger(__name__)

CHAT_GRAPH = "assistant"
CHAT_NEEDS = GraphNeeds(tools=True, json=True, window=True)  # as René declares it (`console/catalog.py`)


@dataclass(frozen=True)
class OfferedModel:
    id: str  # the id its provider serves it under, as a choice names it
    label: str  # the catalog's name for it (« Gemini 3.5 Flash-Lite »), else its id


@dataclass(frozen=True)
class OfferedProvider:
    provider: str  # its id: `local`, `mistral`, or a catalog id
    label: str  # where it runs, as the UIs name it (« Mac mini », « Google AI Studio »)
    privacy: Privacy  # `third_party`: every call masked (hard rule 12), the menu says so
    models: tuple[OfferedModel, ...]


def offered(llm: LLMRouter, catalog: Catalog | None) -> tuple[OfferedProvider, ...]:
    """The chat's menu, by provider in the router's order; a provider with no model to offer is left out.
    `catalog` None: no catalog (the product lists as they are)."""
    needs = needs_of(CHAT_GRAPH) or CHAT_NEEDS
    menu: list[OfferedProvider] = []
    for name, config in llm.configs.items():
        if llm.refusal(name) is not None:  # disabled, no key, not configured
            continue
        models = []
        for served in config.allowed_in("product"):
            entry = None if catalog is None else catalog.model(model_id(name, served))
            if catalog is not None and unmet(needs, entry, model_id(name, served), catalog.provider(name)):
                continue
            models.append(OfferedModel(served, (entry.label if entry else "") or served))
        if models:
            menu.append(OfferedProvider(name, config.label or name, config.privacy, tuple(models)))
    return tuple(menu)


def admitted(
    menu: tuple[OfferedProvider, ...], provider: str | None, model: str | None
) -> tuple[str | None, str | None]:
    """The PO's choice if the menu offers it, else (None, None): the console's choice answers. A provider
    named alone (a choice stored before models were named) gets its first offered model."""
    if provider is None:
        return None, None
    offer: Mapping[str, tuple[str, ...]] = {p.provider: tuple(m.id for m in p.models) for p in menu}
    models = offer.get(provider, ())
    if model is None and models:
        return provider, models[0]
    if model in models:
        return provider, model
    log.info("chat: %s/%s is not offered now: the console's choice answers", provider, model)
    return None, None
