"""LLM provider endpoints: provider health. The console's playground was dropped (2026-12-08, ADR-077): the
question workbench is where models are tried.

Which provider a graph uses is chosen per graph in the console (`console/models.py`, ADR-062); the PO's choice
for the chat travels with each message (`assistant/routes.py`)."""

import logging
from dataclasses import asdict
from functools import lru_cache
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.assistant.models import offered
from app.console.assignments import live_router
from app.core.llm import LLMRouter, ModelChoice
from app.kit.llm.catalog import Catalog

router = APIRouter(tags=["llm"])
log = logging.getLogger(__name__)

CHAT_GRAPH = "assistant"  # René's chat: its console default is what the app shows until the PO chooses


@lru_cache
def get_llm_router() -> LLMRouter:
    """One router per process: its clients (one gate per provider) are process state."""
    return live_router()


Router = Annotated[LLMRouter, Depends(get_llm_router)]


def get_lab_router(llm: Router) -> LLMRouter:
    """The process's router for a lab job (TC.30): the generators and the question workbench may also choose
    the lab's models (`MISTRAL_LAB_MODELS`). A view: same clients, same gates."""
    return llm.for_scope("lab")


LabRouter = Annotated[LLMRouter, Depends(get_lab_router)]


async def chat_catalog(llm: Router) -> Catalog | None:
    """The catalog the chat's model menu is read from (`assistant/models.py`): the console's, read now; an
    empty one when it cannot be read (only the console's choice is offered then); None when the router has no
    catalog (the evals, the tests' plain routers: the product lists as they are)."""
    from app.console.catalog import provider_source  # René's catalog, built on first use

    if not llm.catalogued:
        return None
    try:
        return await provider_source().catalog()
    except Exception:  # the database is down: the console's choice still answers
        log.warning("chat: the catalog could not be read: only the console's choice", exc_info=True)
        return Catalog()


ChatCatalog = Annotated[Catalog | None, Depends(chat_catalog)]


@router.get("/health/llm")
async def llm_health(llm: Router, catalog: ChatCatalog) -> dict[str, Any]:
    """Reachability of each provider (`GET /models`, no customer text), its default and allowed models, and
    whether it can be chosen; the environment default, and `chat_default` / `chat_default_model`: the chat's
    provider and model until the PO chooses (the console's choice for `assistant`, else the default);
    `chat_models`: what the chat's model menu offers (rev 3, `assistant/models.py`), by provider, each with
    its label and privacy and its models' ids and labels."""
    try:
        chat = await llm.console_choice(CHAT_GRAPH)
    except Exception:  # the database is down: the providers' health still answers (the checks say why)
        log.warning("health/llm: the console's model choices could not be read", exc_info=True)
        chat = ModelChoice(llm.default, llm.configs[llm.default].model)
    health = await llm.health()  # reads the catalog again first: the menu below is read on the same providers
    return {
        **health,
        "chat_default": chat.provider,
        "chat_default_model": chat.model,
        "chat_models": [asdict(p) for p in offered(llm, catalog)],
    }
