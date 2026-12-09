"""Developer console, Settings → Providers (TC.21, ADR-078): each LLM provider's configuration, read-only, and
a connection test.

Keys and endpoints stay in `.env`, never editable nor readable from a web page: a secret typed into a form
would sit in the browser, the gate's logs and the activity feed, and an API that rewrites its own `.env` is
one more thing to secure. Changing one is an edit of `.env` and `docker compose up -d copilot-api` (a plain
restart does not reload `env_file`). What the console shows instead:

- `GET /console/providers`: for `local` and `mistral`, its label, kind (`self-hosted` | `cloud`), the `.env`
  keys that configure it and whether each is set (a boolean, never the value nor a piece of it; `via` names
  the legacy `LMSTUDIO_*` key when that is what sets it), its base URL (credentials, query and fragment
  stripped), default and allowed models, whether it is configured, whether its calls are masked (the cloud:
  always, hard rule 12), its concurrency and why it cannot be chosen now; then the embeddings line: backend,
  model, and whose server answers (its own `EMBEDDINGS_URL`, or the `local` provider's). No network call.
- `POST /console/providers/{id}/check`: `GET {base}/models` on that provider (`core/llm.check_health`: no
  customer text, a short timeout), its status and latency, the model ids it serves, and for each allowed model
  whether it is served; for `local`, whether the embedding model is served too (on the embeddings' own server
  when `EMBEDDINGS_URL` points elsewhere). A read of the provider, not a write to René's state: nothing is
  recorded. 404 for an unknown provider.
"""

from typing import Annotated, Literal
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.core.embeddings import (
    EMBEDDING_MODEL,
    EMBEDDINGS_API_KEY_KEY,
    EMBEDDINGS_URL_KEY,
    own_server,
    server_config,
)
from app.core.llm import (
    LAB_MODELS_KEY,
    LEGACY_LOCAL_PREFIX,
    LOCAL_LABEL_KEY,
    LOCAL_PREFIX,
    Health,
    HealthStatus,
    LLMRouter,
    LocalKey,
    ModelProvider,
    ProviderConfig,
    local_key_source,
)
from app.core.settings import Settings, get_settings
from app.platform.llm import Router

router = APIRouter(prefix="/console", tags=["console"])

PROVIDERS: tuple[ModelProvider, ...] = ("local", "mistral")
APPLY = "docker compose up -d copilot-api"  # what reloads `.env` into the API (a restart does not)


class KeyState(BaseModel):
    name: str  # the canonical `.env` name
    set: bool  # holds a value; the value itself never leaves the API
    secret: bool  # a key or token: the panel never offers more than « set »
    via: str | None = None  # the legacy name that sets it (`LMSTUDIO_URL`); None: its own name, or unset


class ProviderView(BaseModel):
    id: ModelProvider
    label: str  # where it runs, as the UIs name it
    kind: Literal["self-hosted", "cloud"]
    keys: list[KeyState]
    base_url: str | None  # without credentials, query or fragment; None when unset
    model: str  # the default model ("" when unset)
    models: list[str]  # the models a graph or the PO may choose (the product's)
    lab_models: list[str]  # the lab's extra models: the generators and the question workbench (TC.30)
    configured: bool
    masked: bool  # its calls are pseudonymised on the way out (hard rule 12: every cloud call)
    concurrency: int  # requests in flight at once (one gate per provider)
    refusal: str | None  # why it cannot be chosen now; None: it can


class EmbeddingsView(BaseModel):
    backend: Literal["server", "local"]  # a self-hosted server, or in process (fastembed)
    model: str
    # whose server answers: its own (`EMBEDDINGS_URL`) or the `local` provider's; None in process
    server: Literal["own", "local"] | None
    base_url: str | None
    keys: list[KeyState]


class ProvidersView(BaseModel):
    providers: list[ProviderView]
    embeddings: EmbeddingsView
    apply: str  # the command that applies a change of `.env`


class ModelServed(BaseModel):
    model: str
    default: bool
    lab: bool  # one of the lab's extra models (TC.30)
    served: bool


class EmbeddingsCheck(BaseModel):
    model: str
    server: Literal["own", "local"]
    status: HealthStatus  # the embeddings': ok = the model is served; model_missing = the server lacks it
    latency_ms: int | None
    detail: str
    served: bool


class ProviderCheck(BaseModel):
    id: ModelProvider
    status: HealthStatus
    latency_ms: int | None
    detail: str
    served: list[str]  # every model id the server lists, sorted
    models: list[ModelServed]  # each allowed model, the lab's after the product's: served or not
    embeddings: EmbeddingsCheck | None  # `local` with the server backend only


def public_url(url: str) -> str | None:
    """`url` as the console may show it: scheme, host, port and path only. Credentials (`user:pass@`), a query
    (`?key=`) and a fragment are dropped, since any of them may carry a secret. None when unset."""
    if not url:
        return None
    if "<" in url:  # a `.env.example` placeholder: nothing to hide, and not a URL to parse
        return url
    parts = urlsplit(url)
    if not parts.scheme or not parts.hostname:
        return "(not a URL)"
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    netloc = host if parts.port is None else f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _key(llm: LLMRouter, name: str, *, secret: bool = False) -> KeyState:
    return KeyState(name=name, set=bool(llm.env.get(name)), secret=secret)


def _local_keys(llm: LLMRouter) -> list[KeyState]:
    """The `local` keys under their canonical names, each set by itself or by its legacy `LMSTUDIO_*` twin."""
    keys = []
    local_keys: tuple[tuple[LocalKey, bool], ...] = (("URL", False), ("API_KEY", True), ("MODEL", False))
    for key, secret in local_keys:
        source = local_key_source(llm.env, key)
        legacy = source if source is not None and source.startswith(LEGACY_LOCAL_PREFIX) else None
        keys.append(KeyState(name=LOCAL_PREFIX + key, set=source is not None, secret=secret, via=legacy))
    return [*keys, _key(llm, LOCAL_LABEL_KEY), _key(llm, "LLM_LOCAL_CONCURRENCY")]


def _provider(name: ModelProvider, llm: LLMRouter) -> ProviderView:
    config = llm.configs[name]
    keys = (
        _local_keys(llm)
        if name == "local"
        else [
            _key(llm, "MISTRAL_API_KEY", secret=True),
            _key(llm, "MISTRAL_MODEL"),
            _key(llm, "MISTRAL_MODELS"),
            _key(llm, LAB_MODELS_KEY),
            _key(llm, "MISTRAL_BASE_URL"),
            _key(llm, "LLM_CLOUD_CONCURRENCY"),
        ]
    )
    return ProviderView(
        id=name,
        label=config.label,
        kind="cloud" if config.cloud else "self-hosted",
        keys=keys,
        base_url=public_url(config.base_url),
        model=config.model,
        models=list(llm.allowed(name)),
        lab_models=list(config.lab_only),
        configured=config.configured,
        masked=config.cloud,
        concurrency=config.concurrency,
        refusal=llm.refusal(name),
    )


def _embeddings(settings: Settings, llm: LLMRouter) -> EmbeddingsView:
    keys = [
        _key(llm, "EMBEDDINGS_BACKEND"),
        _key(llm, "EMBEDDINGS_MODEL"),
        _key(llm, EMBEDDINGS_URL_KEY),
        _key(llm, EMBEDDINGS_API_KEY_KEY, secret=True),
    ]
    if settings.embeddings_backend == "local":
        return EmbeddingsView(backend="local", model=EMBEDDING_MODEL, server=None, base_url=None, keys=keys)
    return EmbeddingsView(
        backend="server",
        model=settings.embeddings_model,
        server="own" if own_server(llm.env) else "local",
        base_url=public_url(server_config(settings, llm.env).base_url),
        keys=keys,
    )


@router.get("/providers")
async def providers(llm: Router, settings: Annotated[Settings, Depends(get_settings)]) -> ProvidersView:
    return ProvidersView(
        providers=[_provider(p, llm) for p in PROVIDERS], embeddings=_embeddings(settings, llm), apply=APPLY
    )


async def _embeddings_check(settings: Settings, llm: LLMRouter, local: Health) -> EmbeddingsCheck | None:
    """Is the embedding model served? Read from the `local` check's answer when the embeddings share its
    server (no second request), else from a check of their own server (`EMBEDDINGS_URL`), or of the shared one
    when the `local` check could not run (its chat model unset: the embeddings may still be served). The
    status is the embeddings': `ok` when the model is served, `model_missing` when the server answered without
    it."""
    if settings.embeddings_backend != "server":
        return None
    config = server_config(settings, llm.env)
    shared = not own_server(llm.env)
    h = local if shared and local.status != "misconfigured" else await llm.server_health(config)
    answered = h.status in ("ok", "model_missing")
    served = config.model in h.served
    status: HealthStatus = ("ok" if served else "model_missing") if answered else h.status
    return EmbeddingsCheck(
        model=config.model,
        server="local" if shared else "own",
        status=status,
        latency_ms=h.latency_ms,
        detail="" if served else (f"{config.model} is not among the served models" if answered else h.detail),
        served=served,
    )


def _served(config: ProviderConfig, h: Health) -> list[ModelServed]:
    """Every model the provider may run, the product's then the lab's: is each served?"""
    return [
        ModelServed(model=m, default=m == config.model, lab=m in config.lab_only, served=m in h.served)
        for m in config.allowed_in("lab")
    ]


@router.post("/providers/{provider}/check")
async def check(
    provider: str, llm: Router, settings: Annotated[Settings, Depends(get_settings)]
) -> ProviderCheck:
    if provider not in PROVIDERS:
        raise HTTPException(status_code=404, detail=f"unknown provider {provider!r}: {', '.join(PROVIDERS)}")
    name: ModelProvider = "local" if provider == "local" else "mistral"
    config = llm.configs[name]
    h = await llm.server_health(config)
    return ProviderCheck(
        id=name,
        status=h.status,
        latency_ms=h.latency_ms,
        detail=h.detail,
        served=list(h.served),
        models=_served(config, h),
        embeddings=await _embeddings_check(settings, llm, h) if name == "local" else None,
    )
