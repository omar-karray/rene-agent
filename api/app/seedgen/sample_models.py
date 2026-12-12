"""Which models may write Flux's test feedback, and the client a run gets for one (owner's report R4, ADR-109,
ADR-121).

The modal's model chip offers the console's catalog as the router reads it (`LLMRouter.reload`): each enabled,
configured provider's models the lab may run (the generator is a lab job, TC.30), kept only when their last
verification passed what the generator needs (`GraphNeeds` of `seedgen`: JSON answers; `kit.llm.needs.unmet`,
the same rule as Settings → Models). A catalog that cannot be read offers nothing (fail closed).

The default is today's: Mistral on the model the console chose for the generator (Settings → Models), else
Mistral's default, else the first model offered.

The run's client is the router's (`LLMRouter.gated_client`: the provider's gate, its catalog configuration and
key), with the run's canon guard as its redactor on a cloud provider (rule 12, ADR-050: anything not built
from
the canon is refused, e-mail addresses and phone numbers scrubbed) and none on a self-hosted one, whose prompt
never leaves the machine. Which is which is the provider's own `cloud` flag, read when the client is built.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from pydantic import BaseModel

from app.console.models import (
    AssignmentStore,
    CatalogLoader,
    chosen_model,
    get_assignment_store,
    get_catalog_loader,
)
from app.core.llm import LLMRouter
from app.kit.llm.catalog import Catalog, model_id
from app.kit.llm.needs import needs_of, unmet
from app.platform.llm import Router
from app.seedgen.guard import CanonGuard
from app.seedgen.writers import StructuredLLM

log = logging.getLogger(__name__)

GRAPH = "seedgen"  # the generator's needs and its console row
TODAY = "mistral"  # the provider the generator ran on alone before the modal's choice (ADR-050)

LlmFactory = Callable[[CanonGuard], StructuredLLM]


class GeneratorModel(BaseModel):
    """A model the generator may write with: its provider (id and label) and whether it is self-hosted."""

    provider: str
    label: str  # where it runs, as the UIs name it; never a host or a key
    model: str
    self_hosted: bool  # nothing leaves the machine: no guard; else the canon guard on every message


def _verified(catalog: Catalog | None, provider: str, model: str) -> bool:
    needs = needs_of(GRAPH)
    if catalog is None or needs is None:  # no catalog (tests, the host's tools): the environment's lists hold
        return True
    catalog_id = model_id(provider, model)
    entry = catalog.model(catalog_id)
    return (
        unmet(needs, entry, catalog_id, None if entry is None else catalog.provider(entry.provider_id))
        is None
    )


def offered_models(llm: LLMRouter, catalog: Catalog | None) -> list[GeneratorModel]:
    """Every model the generator may write with now (see the module doc), providers in the router's order."""
    lab = llm.for_scope("lab")
    return [
        GeneratorModel(provider=name, label=config.label or name, model=model, self_hosted=not config.cloud)
        for name, config in lab.configs.items()
        if lab.refusal(name) is None
        for model in lab.allowed(name)
        if _verified(catalog, name, model)
    ]


def default_model(offered: list[GeneratorModel], today: tuple[str, str]) -> GeneratorModel | None:
    """`today` (provider, model) when offered, else that provider's first offered model, else the first
    one."""
    provider, model = today
    return (
        next((m for m in offered if (m.provider, m.model) == (provider, model)), None)
        or next((m for m in offered if m.provider == provider), None)
        or (offered[0] if offered else None)
    )


def pick(offered: list[GeneratorModel], provider: str, model: str) -> GeneratorModel | None:
    return next((m for m in offered if (m.provider, m.model) == (provider, model)), None)


def client_factory(llm: LLMRouter, chosen: GeneratorModel) -> LlmFactory:
    """The run's client on `chosen`, built per run with its guard (see the module doc)."""
    lab = llm.for_scope("lab")

    def build(guard: CanonGuard) -> StructuredLLM:
        cloud = lab.configs[chosen.provider].cloud
        return lab.gated_client(chosen.provider, chosen.model, redactor=guard if cloud else None)

    return build


@dataclass
class GeneratorModels:
    """The modal's models, as the routes use them (the tests give a fake)."""

    llm: LLMRouter
    catalogs: CatalogLoader
    store: AssignmentStore

    async def offered(self) -> list[GeneratorModel]:
        await self.llm.reload()
        try:
            catalog = await self.catalogs()
        except Exception:
            log.warning("flux sample: the model catalog could not be read, no model offered", exc_info=True)
            return []
        return offered_models(self.llm, catalog)

    async def default(self, offered: list[GeneratorModel]) -> GeneratorModel | None:
        try:
            console = await chosen_model(self.store, GRAPH)
        except Exception:  # the database is down: Mistral's default still answers
            log.warning("flux sample: the console's generator model could not be read", exc_info=True)
            console = None
        return default_model(offered, (TODAY, console or self.llm.model_of(TODAY)))

    def factory(self, chosen: GeneratorModel) -> LlmFactory:
        return client_factory(self.llm, chosen)


def get_generator_models(
    llm: Router,
    catalogs: Annotated[CatalogLoader, Depends(get_catalog_loader)],
    store: Annotated[AssignmentStore, Depends(get_assignment_store)],
) -> GeneratorModels:
    return GeneratorModels(llm, catalogs, store)
