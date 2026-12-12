"""René's side of the provider platform (ADR-121): where the kit's catalog meets René's database, activity
feed, gate and graphs.

- **The store**: the kit's `SqlCatalogStore`, its writes recorded in René's activity feed in their own
  transaction (`provider.added`, `provider.key_set`, `model.verified`, `provider.deleted`; ADR-064), the
  person from the request's acting user.
- **The router's source**: `CatalogProviders` over that store, `.env` and `SECRETS_KEY`: the process's router
  reads the catalog as each run starts (`console/assignments.live_router`); the environment's first import
  reads each model's window from its provider (`kit/llm/windows.py`).
- **René's graphs' needs**, declared once: the chat calls tools in a loop and answers in JSON; every other
  graph reads structured answers only.
- **The console's plug**: the routes of `kit/console/` on this store and router; an admin sees who set a key
  and when (ADR-107); « used by » reads the console's assignments, and keeps a provider or a model a graph
  runs on from being deleted; the models `.env` lists stay; the model file is « René's model file ».
"""

import os
from collections.abc import Mapping
from functools import lru_cache
from typing import Any, cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.activity.log import stage
from app.activity.roles import is_admin_here
from app.activity.scope import acting_user
from app.core.llm import LLMRouter
from app.domain.activity import NewEvent
from app.domain.vocabulary import ActivityType
from app.kit.console.plug import ConsolePlug, plug
from app.kit.llm.configs import CatalogProviders
from app.kit.llm.needs import GraphNeeds, declare
from app.kit.llm.secrets import SecretBox
from app.kit.llm.store import SqlCatalogStore
from app.kit.llm.windows import read_windows

# What each of René's graphs needs from a model: the chat's agent loop calls tools over two rounds at least
# and streams a JSON answer, each call fitted in its model's window (ADR-061); the others make structured
# calls only (hard rule 2).
RENE_NEEDS: dict[str, GraphNeeds] = {
    "analyze": GraphNeeds(json=True),
    "prioritize": GraphNeeds(json=True),
    "stories": GraphNeeds(json=True),
    "assistant": GraphNeeds(tools=True, json=True, window=True),
    "seedgen": GraphNeeds(json=True),
    "questiongen": GraphNeeds(json=True),
}


async def record(session: AsyncSession, kind: str, data: dict[str, Any]) -> None:
    """A catalog write's fact, staged in its transaction: by the PO (the console's person), ids only."""
    await stage(session, NewEvent(cast(ActivityType, kind), "po", data=data))  # the kit's kinds are ours


@lru_cache
def catalog_store() -> SqlCatalogStore:
    return SqlCatalogStore(record=record, who=acting_user, env=os.environ)


@lru_cache
def provider_source() -> CatalogProviders:
    return CatalogProviders(catalog_store(), os.environ, SecretBox.from_env, windows=read_windows)


async def usage() -> Mapping[str, tuple[str, ...]]:
    """Each catalog model id → the graphs the console assigned to it (a row naming no model: its provider's
    default)."""
    from app.console.models import get_assignment_store  # the console's store, built on first use
    from app.platform.llm import get_llm_router

    llm = get_llm_router()
    used: dict[str, list[str]] = {}
    for graph, choice in (await get_assignment_store().all()).items():
        model = choice.model or llm.model_of(choice.provider)
        used.setdefault(f"{choice.provider}/{model}", []).append(graph)
    return {k: tuple(v) for k, v in used.items()}


def plug_console(router: LLMRouter | None = None) -> None:
    """René's graphs' needs and the kit's console routes on René's store, router and gate. `router`: the
    process's (default), or a test's."""
    from app.platform.llm import get_llm_router

    declare(RENE_NEEDS)
    plug(
        ConsolePlug(
            store=catalog_store(),
            router=(lambda: router) if router is not None else get_llm_router,
            secrets=SecretBox.from_env,
            admin=is_admin_here,
            usage=usage,
            env=os.environ,
            model_file_title="René's model file",
        )
    )
