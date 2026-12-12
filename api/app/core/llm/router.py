"""The providers of one process, and the provider and model each graph runs on.

One model per graph (René v2 P2, ADR-062): each graph's run asks `LLMRouter.for_graph(name)` for the router
it calls on, pinned to one provider when the run starts: the PO's choice for the chat > the console's choice
for that graph (`model_assignment`) > the environment default (`LLM_PROVIDER`).
The view is pinned to one model of that provider too (TC.14, ADR-066): the PO's chosen model > the console's
model when its provider is the one pinned > the provider's default; a model outside the provider's allowed
list (`MISTRAL_MODELS`) is refused. Embeddings never go through here (`core/embeddings.py`, rule 12).

Providers come from the environment (`local`, `mistral`) and, once the console's catalog is plugged in
(`source`, ADR-121), from the catalog too: a provider added in the console, its key, its models. The router
reads its source again as each run starts (`for_graph`), so a provider added or a key set applies to the next
run, and a client whose provider changed is built again.

The process's router is the product's; the lab asks for its view (`for_scope("lab")`), and a product job
refuses a lab model, saying why (TC.30). The gate is the provider's, not a model's: two models of one server
still share its capacity, and two Mistral models share the account's rate (TC.14).
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
from collections.abc import AsyncGenerator, AsyncIterator, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from typing import Any, Protocol, cast

import httpx
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage

from app.core.llm.calls import Check, Masker, Redactor, StreamEvent, Structured, T, ToolSpec, ToolTurn
from app.core.llm.client import LLMClient, needs_redactor
from app.core.llm.config import (
    DEFAULT_SAMPLING,
    LAB_MODELS_KEY,
    MODELS_KEY,
    PROVIDERS,
    ModelLimits,
    ModelProvider,
    ProviderConfig,
    Sampling,
    Scope,
)
from app.core.llm.errors import CloudRedactionRequired, LLMUnavailable
from app.core.llm.health import Health, check_health

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ModelChoice:
    """A provider and one of its models; `model` None: the model the environment configures for it."""

    provider: str  # an environment provider (`local`, `mistral`) or a catalog id (ADR-121)
    model: str | None = None


class ProviderSource(Protocol):
    """Where the router reads its providers beside `.env` (ADR-121): the console's catalog. What it returns
    holds every provider the environment defines (a catalog never drops one), and each console-added one with
    its decrypted key and its catalog models. Raises when it cannot read: the router keeps what it had."""

    async def configs(self) -> Mapping[str, ProviderConfig]: ...


class Assignments(Protocol):
    """Where the console keeps the model chosen per graph (`model_assignment`, ADR-062): None for a graph the
    admin never set. Read at the start of each run, so a change applies to the next one."""

    async def choice_of(self, graph: str) -> ModelChoice | None: ...


@dataclass
class _Shared:
    """What every view of one router shares (see `LLMRouter.for_graph`): the cloud client's masker, once
    built, and the providers' configurations, replaced in place when the source is read again."""

    masker: Masker | None
    configs: dict[str, ProviderConfig]


# Why a provider cannot be chosen while its URL, model or key is missing (the console, the PO's chat).
_UNCONFIGURED: dict[str, str] = {
    "local": "the self-hosted model server is not configured (LOCAL_LLM_URL, LOCAL_LLM_MODEL)",
    "mistral": "no Mistral API key is set (MISTRAL_API_KEY)",
}


class LLMRouter:
    """The providers of one process (one concurrency gate each, one client per model), and the provider and
    model each graph uses (ADR-062, TC.14). Its cloud clients mask PII (`masker`;
    default: the app's, our files and database, `core/pii_sources.py`), whichever Mistral model they call.

    One rule: a graph asks for its model by name when its run starts, `await router.for_graph("analyze")`, and
    makes every call of the run on the router it gets back: a view pinned to one provider and one of its
    models, sharing this router's clients and gates, so a batch and the chat on the Mac mini still queue at
    the same gate. Provider: `chosen` (the PO's own choice for the chat, sent by the app) > the console's
    assignment (`assignments`) > the environment default (`LLM_PROVIDER`).
    Model: `chosen_model` > the assignment's model when its provider is the one pinned > the provider's
    default.
    Without `assignments` (the evals, the host's tools) every graph uses the default."""

    def __init__(
        self,
        env: Mapping[str, str] | None = None,
        *,
        models: Mapping[str, BaseChatModel] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        masker: Masker | None = None,
        assignments: Assignments | None = None,
        source: ProviderSource | None = None,
    ) -> None:
        e = os.environ if env is None else env
        configs: dict[str, ProviderConfig] = {name: ProviderConfig.from_env(name, e) for name in PROVIDERS}
        self._shared = _Shared(masker=masker, configs=configs)
        # what the providers were read from: the console's provider panel reads which keys are set, and the
        # embedding server's address, from the same place (never a value of a secret)
        self.env: Mapping[str, str] = e
        self._source = source
        start = e.get("LLM_PROVIDER") or "local"
        if start not in PROVIDERS:
            raise ValueError(f"LLM_PROVIDER={start!r}: expected one of {PROVIDERS}")
        if self.locked(start):
            raise CloudRedactionRequired(
                f"LLM_PROVIDER={start!r}: cloud calls need PII redaction (hard rule 12)"
            )
        self.default: ModelProvider = start
        self._models = dict(models or {})  # scripted chat models (tests), per provider: every model of it
        self._transport = transport
        # Shared by every view (`copy.copy` keeps the dicts): one gate per provider, one client per model.
        self._gates: dict[str, asyncio.Semaphore] = {}
        self._clients: dict[tuple[str, str, Sampling], LLMClient] = {}
        self._assignments = assignments
        self._pinned: str | None = None  # set on a graph's view only
        self._pinned_model: str | None = None  # the view's model of `_pinned`
        self._scope: Scope = "product"  # the lab's view says `lab` (`for_scope`)

    # ── the providers ───────────────────────────────────────────────────────────────────────────────

    @property
    def configs(self) -> dict[str, ProviderConfig]:
        """Every provider this router knows, by id: the environment's, then the catalog's (ADR-121)."""
        return self._shared.configs

    async def reload(self) -> None:
        """Read the providers again from the source (the catalog), when there is one: a provider added, a key
        set, a model enabled apply from the next run. A provider whose configuration changed has its clients
        built again, and its gate too when its concurrency changed; a run in progress keeps the client it
        holds. A source that cannot be read changes nothing (logged): the environment's providers answer."""
        if self._source is None:
            return
        try:
            fresh = dict(await self._source.configs())
        except Exception:
            log.warning(
                "the provider catalog could not be read: the providers stay as they were", exc_info=True
            )
            return
        before = dict(self.configs)
        for key in [k for k in self._clients if before.get(k[0]) != fresh.get(k[0])]:
            del self._clients[key]
        for name in list(self._gates):
            old, new = before.get(name), fresh.get(name)
            if new is None or old is None or old.concurrency != new.concurrency:
                del self._gates[name]
        self.configs.clear()
        self.configs.update(fresh)

    @property
    def catalogued(self) -> bool:
        """It reads a catalog beside `.env` (the live API): the console guards its assignments with it."""
        return self._source is not None

    # ── which provider, which model ─────────────────────────────────────────────────────────────────

    @property
    def active(self) -> str:
        """The provider this router's calls use. A graph's view: the one its run started with, fixed. The
        process's router: the environment default (the console's playground, `make llm-check`, the dev tools'
        fallback)."""
        return self.default if self._pinned is None else self._pinned

    @property
    def provider(self) -> str:
        """What a run records in `run.provider`: its view's provider (`active`)."""
        return self.active

    @property
    def model_name(self) -> str:
        """What a run records in `run.model`: the model its view calls (`model_of`)."""
        return self.model_of(self.active)

    def model_of(self, name: str) -> str:
        """The model this router calls on `name`: its view's pinned model, else the provider's default."""
        if name == self._pinned and self._pinned_model is not None:
            return self._pinned_model
        config = self.configs.get(name)
        return "" if config is None else config.model

    @property
    def limits(self) -> ModelLimits:
        """The context window and output cap of the model this router's calls use (`active`, `model_name`), as
        the catalog declares them (ADR-121); unknown fields are None. Read without building a client: a
        refused model refuses on its first call, not here."""
        config = self.configs.get(self.active)
        return ModelLimits() if config is None else config.model_limits.get(self.model_name, ModelLimits())

    async def assigned(self, graph: str) -> ModelChoice | None:
        """The console's choice for `graph`, or None (no row, or no assignments on this router)."""
        return None if self._assignments is None else await self._assignments.choice_of(graph)

    async def console_choice(self, graph: str) -> ModelChoice:
        """What `graph` runs on when the PO chose nothing: the console's row, else the environment default;
        its model always named (the provider's default when the row names none)."""
        row = await self.assigned(graph)
        provider = self.default if row is None else row.provider
        return ModelChoice(provider, (row.model if row else None) or self.model_of(provider))

    async def resolve(
        self, graph: str, *, chosen: str | None = None, chosen_model: str | None = None
    ) -> tuple[str, str]:
        """The provider and model of `graph`'s next run, unchecked (`refusal` checks a request's choice; the
        client refuses a model outside the list). Provider: `chosen` > the console > the default.
        Model: `chosen_model` > the console's when its provider is the one chosen > the provider's default.
        The console is not read when the PO named both (no database read on that path)."""
        if chosen_model is not None and chosen is None:
            raise ValueError("a chosen model comes with its provider")
        if chosen is not None and chosen_model is not None:
            return chosen, chosen_model
        console = await self.console_choice(graph)
        if chosen is None or chosen == console.provider:
            return console.provider, cast(str, console.model)
        return chosen, self.model_of(chosen)

    async def provider_for(self, graph: str, *, chosen: str | None = None) -> str:
        """`chosen` (the PO's chat choice) > the console's assignment > the environment default."""
        provider, _ = await self.resolve(graph, chosen=chosen)
        return provider

    async def for_graph(
        self, graph: str, *, chosen: str | None = None, chosen_model: str | None = None
    ) -> LLMRouter:
        """The router `graph`'s run makes all its calls on, pinned to a provider and a model as the run
        starts: a choice changed mid-run applies to the next run, and `run.provider` / `run.model`
        say what this one used. The caller checks `chosen` / `chosen_model` first (`refusal`): they come from
        a request. A console row naming a model no longer allowed fails the run's first call (`client`).
        The catalog is read again first (`reload`): the run starts on the providers as they are now."""
        await self.reload()
        view = copy.copy(self)  # shallow: the configs, the clients, the gates and the masker are shared
        view._pinned, view._pinned_model = await self.resolve(graph, chosen=chosen, chosen_model=chosen_model)
        return view

    @property
    def scope(self) -> Scope:
        """Whom this router's jobs are for: the product (the process's router), or the lab (its view)."""
        return self._scope

    def for_scope(self, scope: Scope) -> LLMRouter:
        """This router for a job of `scope` (TC.30): the lab's view (the generators, the question workbench)
        may also choose the lab's models. A view, as `for_graph`'s: the clients, gates and masker are shared,
        and a graph's view of it keeps its scope."""
        view = copy.copy(self)
        view._scope = scope
        return view

    def allowed(self, name: str) -> tuple[str, ...]:
        """The models of `name` that this router's jobs may choose: the product's (`MISTRAL_MODELS`;
        LM Studio: its one), and in the lab the lab's too (`MISTRAL_LAB_MODELS`)."""
        config = self.configs.get(name)
        return () if config is None else config.allowed_in(self._scope)

    def model_refusal(self, name: str, model: str) -> str | None:
        """Why `model` cannot run on `name` (not one of its allowed models; a lab model on a product job), or
        None. A provider with no model configured has no list: its own refusal (`refusal`, `chat_model`) says
        what is missing."""
        allowed = self.allowed(name)
        if not allowed or model in allowed:
            return None
        if model in self.configs[name].lab_only:  # only a product job gets here with one
            return (
                f"{model} is a lab model ({LAB_MODELS_KEY}): the generators and the question workbench "
                "may use it, not René's chat nor the analysis, prioritization and story graphs"
            )
        listed = ", ".join(allowed)
        if self.configs[name].listed_in == "catalog" or name not in MODELS_KEY:
            return f"{model} is not an enabled {name} model (enabled: {listed}; Settings → Models)"
        keys = MODELS_KEY[name]
        if self._scope == "lab" and self.configs[name].lab_models:
            keys += f", {LAB_MODELS_KEY}"
        return f"{model} is not an allowed {name} model (allowed: {listed}; {keys} in .env)"

    def refusal(self, name: str, model: str | None = None) -> str | None:
        """Why `name` (and `model`, one of its models) cannot be chosen now (the console's dropdown, the PO's
        chat choice), or None. The cloud provider needs its key, and always goes through the PII masking
        (ADR-058), whichever of its models answers."""
        if name not in self.configs and name not in self._models:
            return f"unknown provider {name!r} (known: {', '.join(self.configs)})"
        if model is not None and (why := self.model_refusal(name, model)) is not None:
            return why
        if name in self._models:  # a scripted model (tests): nothing to configure
            return None
        config = self.configs[name]
        if not config.enabled:
            return f"{config.label or name} is disabled in the console (Settings → Providers)"
        if not config.configured:
            missing = f"{config.label or name}: its base URL, a model or its key is missing"
            return _UNCONFIGURED.get(name, missing)
        if (why := config.unlisted_default) is not None:
            return why
        if self.locked(name):
            return f"{name}: cloud calls need PII masking (hard rule 12)"
        return None

    # ── clients ─────────────────────────────────────────────────────────────────────────────────────

    def _cloud_masker(self) -> Masker:
        """The masker of the cloud clients, built on first need (it reads nothing until a call); one for every
        Mistral model, so the lexicon is read the same way whichever model a graph uses."""
        if self._shared.masker is None:
            from app.core.pii_sources import live_pseudonymizer  # files and database: the app's own data

            self._shared.masker = live_pseudonymizer()
        return self._shared.masker

    def _gate(self, name: str) -> asyncio.Semaphore:
        """The provider's one concurrency gate: every model of the Mac mini queues at the same door."""
        if name not in self._gates:
            self._gates[name] = asyncio.Semaphore(self.configs[name].concurrency)
        return self._gates[name]

    def client(self, name: str, model: str | None = None, sampling: Sampling = DEFAULT_SAMPLING) -> LLMClient:
        """The client of `name` calling `model` (default: this router's model of it, `model_of`), with
        `sampling`. One per provider, model and sampling, each at the provider's gate, each cloud one masked
        (rule 12). A model outside the provider's allowed list gets no client: `LLMUnavailable`, so the run
        records why."""
        if name not in self.configs:
            raise LLMUnavailable(f"unknown provider {name!r}: not in the catalog")
        chosen = model or self.model_of(name)
        if (why := self.model_refusal(name, chosen)) is not None:
            raise LLMUnavailable(why)
        if (name, chosen, sampling) not in self._clients:
            config = self._model_config(name, chosen)
            masker = self._cloud_masker() if config.cloud else None
            self._clients[name, chosen, sampling] = LLMClient(
                config, self._models.get(name), masker=masker, gate=self._gate(name), sampling=sampling
            )
        return self._clients[name, chosen, sampling]

    def gated_client(self, name: str, model: str, *, redactor: Redactor | None) -> LLMClient:
        """A client of `name` on `model`, at the provider's gate, whose every message goes through `redactor`
        instead of the PII masker: the feedback generator's, with its run's canon guard (ADR-050, ADR-109).
        One per run, never kept (the guard is the run's). A cloud provider still gets none without a redactor
        (rule 12: `LLMClient` refuses); a model this router's scope may not run gets none either."""
        if name not in self.configs:
            raise LLMUnavailable(f"unknown provider {name!r}: not in the catalog")
        if (why := self.model_refusal(name, model)) is not None:
            raise LLMUnavailable(why)
        return LLMClient(
            self._model_config(name, model), self._models.get(name), redactor=redactor, gate=self._gate(name)
        )

    def _model_config(self, name: str, model: str) -> ProviderConfig:
        """`name`'s configuration on `model`, with that model's quirks and limits from the catalog."""
        base = self.configs[name]
        return replace(
            base,
            model=model,
            quirks=tuple(base.model_quirks.get(model, ())),
            limits=base.model_limits.get(model, ModelLimits()),
        )

    def locked(self, name: str) -> bool:
        """True while the app refuses this provider (a cloud one without a masker). Since TT.1 the router
        always masks its cloud client, so no provider is locked; the field stays in the health report."""
        config = self.configs[name]
        return needs_redactor(config, None, self._cloud_masker() if config.cloud else None)

    # ── calls, on `active` ──────────────────────────────────────────────────────────────────────────

    async def structured(
        self,
        schema: type[T],
        messages: Sequence[BaseMessage],
        *,
        provider: str | None = None,
        check: Check[T] | None = None,
    ) -> Structured[T]:
        """A structured call on this router's provider and model."""
        return await self.client(provider or self.active).structured(schema, messages, check=check)

    def stream(self, messages: Sequence[BaseMessage]) -> AsyncIterator[str]:
        """Free text from this router's provider (the console's playground). A locked cloud provider has no
        client: refused before any token."""
        return self.client(self.active).stream(messages)

    @property
    def busy(self) -> bool:
        """This router's provider's gate is full: a call now would wait for another one to end (a batch on the
        Mac mini: the chat on the Mac mini says it is queued), whichever of its models each one calls."""
        return self._gate(self.active).locked()

    async def tool_turn(self, messages: Sequence[BaseMessage], tools: Sequence[ToolSpec]) -> ToolTurn:
        """A tool turn on this router's provider (the chat assistant)."""
        return await self.client(self.active).tool_turn(messages, tools)

    def stream_structured(
        self, schema: type[T], messages: Sequence[BaseMessage], *, check: Check[T] | None = None
    ) -> AsyncGenerator[StreamEvent[T]]:
        """A streamed structured call on this router's provider (the chat's answer)."""
        return self.client(self.active).stream_structured(schema, messages, check=check)

    async def health(self) -> dict[str, Any]:
        """Every enabled provider's health (a disabled one is left out: nothing may choose it)."""
        await self.reload()
        shown = {name: c for name, c in self.configs.items() if c.enabled}
        checks = await asyncio.gather(*(check_health(c, transport=self._transport) for c in shown.values()))
        return {
            "active": self.active,
            "default": self.default,
            # `locked`: a cloud provider without a PII masker (none since TT.1), whatever its health;
            # `refusal`: why it cannot be chosen now (not configured, locked), None when it can;
            # `model`: its default, checked as served; `models`: the ones a graph or the PO may choose
            # (TC.14); `lab_models`: the lab's extra ones, for the workbench (TC.30); `label`: where it
            # runs, as the UIs name it (`LOCAL_LLM_LABEL`, TC.21)
            "providers": [
                {
                    **{k: v for k, v in asdict(h).items() if k != "served"},
                    "label": self.configs[name].label,
                    "models": list(self.allowed(name)),
                    "lab_models": list(self.configs[name].lab_only),
                    "locked": self.locked(name),
                    "refusal": self.refusal(name),
                }
                for name, h in zip(shown, checks, strict=True)
            ],
        }

    async def server_health(self, config: ProviderConfig) -> Health:
        """`check_health` of `config` through this router's transport: a provider's configuration (the
        console's connection test, TC.21) or the embedding model on its server (`embeddings.server_config`:
        the `local` provider's, or its own `EMBEDDINGS_URL`, ADR-055, ADR-078; the Embeddings card). No text
        sent."""
        return await check_health(config, transport=self._transport)
