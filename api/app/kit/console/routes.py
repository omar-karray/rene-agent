"""The console's provider and model routes (ADR-121), under `/console/llm`.

Providers
- `GET /providers`: every provider, the environment's first: label, protocol, base URL (no credentials, query
  or fragment), privacy (`masked` when third-party), concurrency, source, enabled, its key's state (« set »;
  who and when for an admin only), whether it can run and why not.
- `POST /providers`: add one (`third_party` unless the admin confirms self-hosted); its key, if given, is
  sealed (`SECRETS_KEY`) and never returned.
- `PATCH /providers/{id}`: label, base URL, concurrency, enabled, privacy (self-hosted asks the admin's
  confirmation, as adding does). `PUT /providers/{id}/key`: set or replace its key. An environment provider
  answers 409: it is edited in `.env`.
- `DELETE /providers/{id}`: a console provider with its models and its key, in one transaction
  (`provider.deleted`); 409 while a graph is assigned one of its models, naming the graphs
  (`kit/llm/removal.py`).
- `GET /providers/{id}/connection`: « Test connection » and « Add from provider »: `GET {base}/models`, the
  ids it serves, each marked when already in the catalog, with the window the provider reports for it
  (`kit/llm/discovery.py`). A read: open to every console reader. It brings the catalog's windows up to date
  with the provider's (`kit/llm/windows.py`): a model whose window came from the provider, or is unknown,
  takes the one reported now; the PO's own is never touched (`refreshed` lists those that moved).

Models
- `GET /models`; `GET /models/{id}` (the verification's steps and replies, the graphs that use it).
- `POST /models`: add served ids of a provider, each with its family's known quirks
  (`core/llm/quirks/registry.py`, `known_quirks`) and the window its provider reports (read then).
  `PATCH /models/{id}`: label, limits, capabilities, parameters, quirks, prices, scope, enabled; a window
  the PO changes becomes theirs (`context_source: po`), one they empty is read again at the next « Test ».
- `DELETE /models/{id}`: 409 while a graph is assigned it, or when `.env` lists it for an environment
  provider (disable it instead).
- `GET /quirks`: every quirk the registry knows, its stage and its help line, in the registry's order (the
  model editor's boxes).
- `POST /models/{id}/verify`: the probe (`kit/llm/probe.py`), on the provider's own client; stored with its
  date.
- `GET /model-file`, `POST /model-file`: the catalog as YAML, out and in (`kit/llm/model_file.py`).
- `GET /needs`: what each of the host's graphs needs from a model (the assignments page greys the others).

A key never appears in a response, an error, a log line or an activity line: the body field is a `SecretStr`,
an error names the provider, and the store records the provider's id only. The host includes this router
behind its write guard (René: `require_admin_to_write`, ADR-107): reads are open, writes an admin's.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.core.llm.config import Privacy, ProviderProtocol, Quirk, Scope
from app.core.llm.errors import LLMUnavailable
from app.core.llm.quirks import REGISTRY, Stage, known_quirks
from app.core.llm.router import LLMRouter
from app.kit.console.plug import ConsolePlug, get_plug
from app.kit.llm import needs
from app.kit.llm.catalog import (
    Capability,
    Catalog,
    ContextSource,
    KeyState,
    ModelEntry,
    ProbeStep,
    ProviderEntry,
    VerificationStatus,
    provider_id_refusal,
    split_model_id,
)
from app.kit.llm.discovery import ConnectionStatus, Window, served_models
from app.kit.llm.environment import environment_models
from app.kit.llm.model_file import ModelFileError, export, parse
from app.kit.llm.probe import probe
from app.kit.llm.removal import model_removal_refusal, provider_removal_refusal
from app.kit.llm.secrets import SecretBox, SecretsUnavailable
from app.kit.llm.store import CatalogConflict, CatalogMissing, ReadOnlyProvider
from app.kit.llm.urls import base_url_refusal, public_url
from app.kit.llm.windows import read_windows, window_refreshes, with_window

router = APIRouter(prefix="/console/llm", tags=["console"])
Plug = Annotated[ConsolePlug, Depends(get_plug)]
MODEL_FILE_BYTES = 256_000
NO_MASTER_KEY = "SECRETS_KEY is not set: run `make env`, then restart the API, to set a key from the console"
SELF_HOSTED = (
    "self-hosted means the text never leaves a server you run, so its calls are not masked (hard rule 12): "
    "confirm it (self_hosted_confirmed)"
)


# ── shapes ──────────────────────────────────────────────────────────────────────────────────────────


class KeyOut(BaseModel):
    set: bool
    via: Literal["console", "env"] | None
    env_name: str | None  # the `.env` name that holds it (an environment key)
    set_by: str | None  # an admin only
    set_at: datetime | None  # an admin only


class ProviderOut(BaseModel):
    id: str
    label: str
    protocol: ProviderProtocol
    base_url: str | None
    privacy: Privacy
    masked: bool  # its calls are pseudonymised on the way out (third-party)
    concurrency: int
    source: Literal["env", "console"]
    enabled: bool
    key: KeyOut
    models: int  # catalog models of this provider
    refusal: str | None  # why it cannot run now; None: it can


class AddProvider(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    label: str = Field(min_length=1, max_length=80)
    protocol: ProviderProtocol = "openai_compatible"
    base_url: str = Field(max_length=300)
    privacy: Privacy = "third_party"
    self_hosted_confirmed: bool = False
    concurrency: int = Field(default=1, ge=1, le=32)
    key: SecretStr | None = None  # sealed at once, never returned
    key_env: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{0,63}$")


class EditProvider(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, min_length=1, max_length=80)
    base_url: str | None = Field(default=None, max_length=300)
    concurrency: int | None = Field(default=None, ge=1, le=32)
    enabled: bool | None = None
    privacy: Privacy | None = None
    self_hosted_confirmed: bool = False


class SetKey(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: SecretStr = Field(min_length=1)


class DeletedProvider(BaseModel):
    provider: str
    models: list[str]  # the catalog ids that went with it


class DeletedModel(BaseModel):
    model: str


class ServedId(BaseModel):
    id: str
    in_catalog: bool
    context: int | None = None  # the window a call gets now, as the provider reports it; None: not reported
    max_context: int | None = None  # the most it could be loaded with (LM Studio), when reported


class ConnectionOut(BaseModel):
    provider: str
    status: ConnectionStatus
    latency_ms: int | None
    detail: str
    served: list[ServedId]
    refreshed: list[str] = []  # the catalog models whose window this read brought up to date


class StepOut(BaseModel):
    name: ProbeStep
    passed: bool
    detail: str
    reply: str  # the model's answer to the invented probe prompt
    seconds: float


class ModelOut(BaseModel):
    id: str
    provider_id: str
    provider_label: str
    masked: bool
    served_id: str
    label: str
    context: int | None
    context_source: ContextSource | None  # who set the window: its provider or the PO; None: unknown
    max_output: int | None
    capabilities: list[Capability]
    params: dict[str, Any]
    quirks: list[Quirk]
    price_in: Decimal | None
    price_out: Decimal | None
    currency: str
    scope: Scope
    enabled: bool
    status: VerificationStatus
    verified_at: datetime | None
    passed: list[ProbeStep]


class ModelDetail(ModelOut):
    steps: list[StepOut]
    used_by: list[str]  # the graphs assigned to it


class AddModels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str
    served_ids: list[Annotated[str, Field(min_length=1, max_length=180)]] = Field(min_length=1, max_length=50)
    scope: Scope = "product"


class AddedModels(BaseModel):
    added: list[str]
    already: list[str]


class EditModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str | None = Field(default=None, max_length=120)
    context: int | None = Field(default=None, gt=0)
    max_output: int | None = Field(default=None, gt=0)
    capabilities: list[Capability] | None = None
    params: dict[str, Any] | None = None
    quirks: list[Quirk] | None = None
    price_in: Decimal | None = Field(default=None, ge=0)
    price_out: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    scope: Scope | None = None
    enabled: bool | None = None


class ImportOut(BaseModel):
    providers_added: list[str]
    providers_updated: list[str]
    providers_skipped: list[str]  # environment providers: their models were imported, not their definition
    models_added: list[str]
    models_updated: list[str]


class GraphNeedsOut(BaseModel):
    graph: str
    tools: bool
    json_schema: bool
    window: bool  # fits each call in its model's window: an unknown window is warned about


class QuirkOut(BaseModel):
    name: Quirk
    stage: Stage
    help: str  # English: the console's line beside the quirk's box


# ── helpers ─────────────────────────────────────────────────────────────────────────────────────────


def _conflict(why: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=why)


def _missing(why: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=why)


def _key(state: KeyState, admin: bool) -> KeyOut:
    return KeyOut(
        set=state.set,
        via=state.via,
        env_name=state.env_name,
        set_by=state.set_by if admin else None,
        set_at=state.set_at if admin else None,
    )


def _provider(entry: ProviderEntry, catalog: Catalog, llm: LLMRouter, admin: bool) -> ProviderOut:
    return ProviderOut(
        id=entry.id,
        label=llm.configs[entry.id].label if entry.id in llm.configs else entry.label,
        protocol=entry.protocol,
        base_url=public_url(llm.configs[entry.id].base_url if entry.id in llm.configs else entry.base_url),
        privacy=entry.privacy,
        masked=entry.masked,
        concurrency=entry.concurrency,
        source=entry.source,
        enabled=entry.enabled,
        key=_key(catalog.key(entry.id), admin),
        models=len(catalog.models_of(entry.id)),
        refusal=llm.refusal(entry.id),
    )


def _model(entry: ModelEntry, catalog: Catalog) -> ModelOut:
    provider = catalog.provider(entry.provider_id)
    verification = entry.verification
    return ModelOut(
        id=entry.id,
        provider_id=entry.provider_id,
        provider_label=provider.label if provider else entry.provider_id,
        masked=provider.masked if provider else True,
        served_id=entry.served_id,
        label=entry.label,
        context=entry.context,
        context_source=entry.context_source,
        max_output=entry.max_output,
        capabilities=list(entry.capabilities),
        params=dict(entry.params),
        quirks=list(entry.quirks),
        price_in=entry.price_in,
        price_out=entry.price_out,
        currency=entry.currency,
        scope=entry.scope,
        enabled=entry.enabled,
        status=entry.status,
        verified_at=None if verification is None else verification.at,
        passed=[] if verification is None else sorted(verification.passed),
    )


async def _detail(entry: ModelEntry, catalog: Catalog, plug: ConsolePlug) -> ModelDetail:
    steps = [] if entry.verification is None else entry.verification.steps
    used = (await plug.usage()).get(entry.id, ())
    return ModelDetail(
        **_model(entry, catalog).model_dump(),
        steps=[StepOut(**s.to_json()) for s in steps],
        used_by=sorted(used),
    )


async def _catalog(plug: ConsolePlug) -> tuple[Catalog, LLMRouter]:
    """The catalog as stored, and the router once it has read it again (a write applies at once)."""
    llm = plug.router()
    await llm.reload()
    return await plug.store.load(), llm


def _box(plug: ConsolePlug) -> SecretBox:
    """The master key's box, or a 409 that says how to set it (never the key itself)."""
    try:
        box = plug.secrets()
    except SecretsUnavailable as e:
        raise _conflict(f"the master key cannot be used: {e}") from None
    if box is None:
        raise _conflict(NO_MASTER_KEY)
    return box


def _self_hosted_refusal(privacy: Privacy | None, confirmed: bool) -> str | None:
    return SELF_HOSTED if privacy == "self_hosted" and not confirmed else None


# ── providers ───────────────────────────────────────────────────────────────────────────────────────


@router.get("/providers")
async def providers(plug: Plug, request: Request) -> list[ProviderOut]:
    catalog, llm = await _catalog(plug)
    admin = plug.admin(request)
    return [_provider(p, catalog, llm, admin) for p in catalog.providers]


@router.post("/providers", status_code=status.HTTP_201_CREATED)
async def add_provider(body: AddProvider, plug: Plug, request: Request) -> ProviderOut:
    for why in (
        provider_id_refusal(body.id),
        base_url_refusal(body.base_url),
        _self_hosted_refusal(body.privacy, body.self_hosted_confirmed),
        "give a key or the .env name of one, not both" if body.key is not None and body.key_env else None,
    ):
        if why is not None:
            raise _conflict(why)
    sealed = None
    if body.key is not None:
        sealed = _box(plug).seal(body.id, body.key.get_secret_value())
    entry = ProviderEntry(
        id=body.id,
        label=body.label,
        protocol=body.protocol,
        base_url=body.base_url,
        privacy=body.privacy,
        concurrency=body.concurrency,
        key_env=body.key_env,
    )
    try:
        await plug.store.add_provider(entry, sealed)
    except CatalogConflict as e:
        raise _conflict(str(e)) from None
    catalog, llm = await _catalog(plug)
    return _provider(catalog.provider(body.id) or entry, catalog, llm, plug.admin(request))


@router.patch("/providers/{provider_id}")
async def edit_provider(provider_id: str, body: EditProvider, plug: Plug, request: Request) -> ProviderOut:
    changes = body.model_dump(exclude_unset=True, exclude={"self_hosted_confirmed"})
    if any(changes.get(k, 0) is None for k in ("label", "base_url", "concurrency", "enabled", "privacy")):
        raise _conflict("a field may be changed, not emptied")
    if "base_url" in changes and (why := base_url_refusal(changes["base_url"])) is not None:
        raise _conflict(why)
    if (why := _self_hosted_refusal(changes.get("privacy"), body.self_hosted_confirmed)) is not None:
        raise _conflict(why)
    try:
        await plug.store.update_provider(provider_id, changes)
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    except ReadOnlyProvider as e:
        raise _conflict(str(e)) from None
    catalog, llm = await _catalog(plug)
    entry = catalog.provider(provider_id)
    if entry is None:
        raise _missing(f"no provider {provider_id!r}")
    return _provider(entry, catalog, llm, plug.admin(request))


@router.put("/providers/{provider_id}/key")
async def set_key(provider_id: str, body: SetKey, plug: Plug, request: Request) -> KeyOut:
    """Set or replace the key: sealed at once, the field never sent back."""
    box = _box(plug)
    try:
        await plug.store.set_key(provider_id, box.seal(provider_id, body.key.get_secret_value()))
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    except ReadOnlyProvider as e:
        raise _conflict(str(e)) from None
    catalog, _ = await _catalog(plug)
    return _key(catalog.key(provider_id), plug.admin(request))


@router.delete("/providers/{provider_id}")
async def delete_provider(provider_id: str, plug: Plug) -> DeletedProvider:
    """A console provider, its models and its sealed key; refused while a graph runs on one of its models."""
    catalog = await plug.store.load()
    entry = catalog.provider(provider_id)
    if entry is None:
        raise _missing(f"no provider {provider_id!r}")
    if (why := provider_removal_refusal(entry, await plug.usage())) is not None:
        raise _conflict(why)
    try:
        models = await plug.store.delete_provider(provider_id)
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    except ReadOnlyProvider as e:
        raise _conflict(str(e)) from None
    await plug.router().reload()
    return DeletedProvider(provider=provider_id, models=list(models))


@router.get("/providers/{provider_id}/connection")
async def connection(provider_id: str, plug: Plug) -> ConnectionOut:
    """`GET {base}/models` with the provider's key, and its windows; no text sent, nothing recorded but the
    windows it reports now, on the catalog models whose window is not the PO's."""
    catalog, llm = await _catalog(plug)
    config = llm.configs.get(provider_id)
    if config is None or catalog.provider(provider_id) is None:
        raise _missing(f"no provider {provider_id!r}")
    found = await served_models(
        config.base_url,
        config.api_key,
        protocol=config.protocol,
        self_hosted=not config.cloud,
        transport=plug.transport,
    )
    refreshes = window_refreshes(catalog.models_of(provider_id), found.windows)
    for catalog_id, context in refreshes.items():
        await plug.store.update_model(catalog_id, {"context": context, "context_source": "provider"})
    if refreshes:
        await llm.reload()
    known = {m.served_id for m in catalog.models_of(provider_id)}
    return ConnectionOut(
        provider=provider_id,
        status=found.status,
        latency_ms=found.latency_ms,
        detail=found.detail,
        served=[_served(i, i in known, found.windows.get(i)) for i in found.ids],
        refreshed=sorted(refreshes),
    )


def _served(served_id: str, in_catalog: bool, window: Window | None) -> ServedId:
    if window is None:
        return ServedId(id=served_id, in_catalog=in_catalog)
    return ServedId(
        id=served_id, in_catalog=in_catalog, context=window.context, max_context=window.max_context
    )


# ── models ──────────────────────────────────────────────────────────────────────────────────────────


@router.get("/models")
async def models(plug: Plug) -> list[ModelOut]:
    catalog = await plug.store.load()
    return [_model(m, catalog) for m in catalog.models]


@router.post("/models", status_code=status.HTTP_201_CREATED)
async def add_models(body: AddModels, plug: Plug) -> AddedModels:
    """Each served id as a model of the provider, with the quirks its family is known to need there and the
    window the provider reports for it now (unknown when it reports none, or cannot be read)."""
    catalog, llm = await _catalog(plug)
    provider = catalog.provider(body.provider_id)
    # a provider that does not exist is refused by the store below
    privacy: Privacy = "third_party" if provider is None else provider.privacy
    config = llm.configs.get(body.provider_id)
    windows: Mapping[str, Window] = {}
    if provider is not None and config is not None:
        windows = await read_windows(config, transport=plug.transport)
    entries = [
        with_window(
            ModelEntry(body.provider_id, s, scope=body.scope, quirks=known_quirks(s, privacy)), windows
        )
        for s in dict.fromkeys(s.strip() for s in body.served_ids)
    ]
    try:
        added = await plug.store.add_models(entries)
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    await plug.router().reload()
    return AddedModels(added=added, already=[e.id for e in entries if e.id not in added])


@router.get("/quirks")
async def quirks() -> list[QuirkOut]:
    return [QuirkOut(name=q.name, stage=q.stage, help=q.help) for q in REGISTRY]


@router.get("/models/{model_id:path}")
async def model(model_id: str, plug: Plug) -> ModelDetail:
    catalog = await plug.store.load()
    entry = catalog.model(model_id)
    if entry is None:
        raise _missing(f"no model {model_id!r}")
    return await _detail(entry, catalog, plug)


@router.patch("/models/{model_id:path}")
async def edit_model(model_id: str, body: EditModel, plug: Plug) -> ModelDetail:
    changes = body.model_dump(exclude_unset=True)
    for name in ("capabilities", "quirks"):
        if name in changes:
            changes[name] = tuple(changes[name] or ())
    if "params" in changes and changes["params"] is None:
        changes["params"] = {}
    if any(changes.get(k, 0) is None for k in ("currency", "scope", "enabled")):
        raise _conflict("a field may be changed, not emptied")
    if "label" in changes and changes["label"] is None:
        changes["label"] = ""
    if "context" in changes:
        before = (await plug.store.load()).model(model_id)
        if before is not None and changes["context"] == before.context:
            del changes["context"]  # the editor sends every field: an unchanged window keeps its source
        else:
            changes["context_source"] = "po"  # emptied: unknown, read again at the next « Test »
    try:
        await plug.store.update_model(model_id, changes)
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    await plug.router().reload()
    catalog = await plug.store.load()
    entry = catalog.model(model_id)
    if entry is None:
        raise _missing(f"no model {model_id!r}")
    return await _detail(entry, catalog, plug)


@router.delete("/models/{model_id:path}")
async def delete_model(model_id: str, plug: Plug) -> DeletedModel:
    """A catalog model; refused while a graph runs on it, or while `.env` lists it."""
    catalog = await plug.store.load()
    entry = catalog.model(model_id)
    if entry is None:
        raise _missing(f"no model {model_id!r}")
    listed = {m.id for m in environment_models(plug.env)}
    provider = catalog.provider(entry.provider_id)
    if (why := model_removal_refusal(entry, provider, await plug.usage(), listed)) is not None:
        raise _conflict(why)
    try:
        await plug.store.delete_model(model_id)
    except CatalogMissing as e:
        raise _missing(str(e)) from None
    await plug.router().reload()
    return DeletedModel(model=model_id)


@router.post("/models/{model_id:path}/verify")
async def verify(model_id: str, plug: Plug) -> ModelDetail:
    """The probe on the model's provider, through its own client (gate, masking, quirks); the result stored
    with its date. 409 when the provider or the model cannot run now, saying why."""
    catalog, llm = await _catalog(plug)
    entry = catalog.model(model_id)
    if entry is None:
        raise _missing(f"no model {model_id!r}")
    provider, served = split_model_id(model_id)
    lab = llm.for_scope("lab")
    if (why := lab.refusal(provider, served)) is not None:
        raise _conflict(f"{model_id} cannot be verified now: {why}")
    try:
        client = lab.client(provider, served)
    except LLMUnavailable as e:
        raise _conflict(f"{model_id} cannot be verified now: {e}") from None
    verification = await probe(client, now=plug.clock)
    await plug.store.record_verification(model_id, verification)
    catalog = await plug.store.load()
    verified = catalog.model(model_id) or entry
    return await _detail(verified, catalog, plug)


# ── the model file ──────────────────────────────────────────────────────────────────────────────────


@router.get("/model-file")
async def model_file(plug: Plug) -> Response:
    text = export(await plug.store.load(), plug.model_file_title)
    headers = {"Content-Disposition": 'attachment; filename="models.yaml"'}
    return Response(text, media_type="application/yaml", headers=headers)


@router.post("/model-file")
async def import_model_file(request: Request, plug: Plug) -> ImportOut:
    """The YAML body imported: an upsert that never deletes (`model_file.py`)."""
    raw = await request.body()
    if len(raw) > MODEL_FILE_BYTES:
        raise HTTPException(status_code=413, detail=f"the model file is over {MODEL_FILE_BYTES // 1000} kB")
    try:
        providers, entries = parse(raw.decode("utf-8", errors="replace"))
        summary = await plug.store.import_file(providers, entries)
    except ModelFileError as e:
        raise HTTPException(status_code=422, detail=f"model file: {e}") from None
    except CatalogMissing as e:
        raise HTTPException(status_code=422, detail=f"model file: {e}") from None
    await plug.router().reload()
    return ImportOut(
        providers_added=list(summary.providers_added),
        providers_updated=list(summary.providers_updated),
        providers_skipped=list(summary.providers_skipped),
        models_added=list(summary.models_added),
        models_updated=list(summary.models_updated),
    )


# ── needs ───────────────────────────────────────────────────────────────────────────────────────────


@router.get("/needs")
async def graph_needs() -> list[GraphNeedsOut]:
    return [
        GraphNeedsOut(graph=g, tools=n.tools, json_schema=n.json, window=n.window)
        for g, n in needs.declared().items()
    ]
