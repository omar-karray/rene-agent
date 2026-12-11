"""The model file (`config/models.yaml`, ADR-121): the catalog's portable, versioned form.

The database is the truth at runtime; the file is its import and export, so a new project starts from a file
and a team reviews a model change in a pull request. It holds providers (never a key: only the `.env` name
of one, `key_env`) and models (their labels, limits, capabilities, parameters, quirks, prices and scope). A
model's verification is not in it: it belongs to the instance that ran the probe. A window says who set it
(`context_source`: `provider` or `po`; a window without one is the PO's), so a window read from a provider
is still refreshed at « Test » once imported elsewhere.

Import is an upsert that never deletes: a console provider is created or updated, an environment provider is
left as `.env` defines it (its models are still imported), a model is created or updated and keeps its
verification. Unknown fields are refused, a `key` field first among them.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, ValidationInfo, field_validator

from app.core.llm.config import Privacy, ProviderProtocol, Quirk, Scope
from app.core.yaml_io import safe_load
from app.kit.llm.catalog import (
    Capability,
    Catalog,
    ContextSource,
    ModelEntry,
    ProviderEntry,
    provider_id_refusal,
    split_model_id,
)
from app.kit.llm.urls import base_url_refusal

VERSION = 1


class ModelFileError(ValueError):
    """The file cannot be imported: the message says where and why."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FileProvider(_Strict):
    id: str
    # `env`: defined by a project's `.env` (exported for the reader); an import leaves such a provider to
    # that `.env` and imports only its models
    source: Literal["env", "console"] = "console"
    label: str = Field(min_length=1, max_length=80)
    protocol: ProviderProtocol
    base_url: str
    privacy: Privacy = "third_party"
    concurrency: int = Field(default=1, ge=1, le=32)
    key_env: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]{0,63}$")

    @field_validator("id")
    @classmethod
    def _id(cls, value: str) -> str:
        if (why := provider_id_refusal(value)) is not None:
            raise ValueError(why)
        return value

    @field_validator("base_url")
    @classmethod
    def _url(cls, value: str, info: ValidationInfo) -> str:
        if info.data.get("source") != "env" and (why := base_url_refusal(value)) is not None:
            raise ValueError(why)
        return value


class FilePrice(_Strict):
    input: Decimal | None = Field(default=None, ge=0)  # per million tokens
    output: Decimal | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class FileModel(_Strict):
    id: str  # provider/served_id
    label: str = ""
    context: int | None = Field(default=None, gt=0)
    context_source: ContextSource | None = None  # who set the window; none given: the PO
    max_output: int | None = Field(default=None, gt=0)
    capabilities: list[Capability] = []
    params: dict[str, Any] = {}
    quirks: list[Quirk] = []
    price: FilePrice = FilePrice()
    scope: Scope = "product"
    enabled: bool = True

    @field_validator("id")
    @classmethod
    def _id(cls, value: str) -> str:
        split_model_id(value)
        return value


class ModelFile(_Strict):
    version: Literal[1] = 1  # `VERSION`
    providers: list[FileProvider] = []
    models: list[FileModel] = []


def export(catalog: Catalog, title: str = "Model file") -> str:
    """The catalog as YAML: every provider (an environment one marked `source: env`), every model, under a
    comment line that names the file (`title`: the host's, « René's model file »)."""
    file = ModelFile(
        providers=[
            FileProvider(
                id=p.id,
                label=p.label,
                protocol=p.protocol,
                base_url=p.base_url,
                privacy=p.privacy,
                concurrency=p.concurrency,
                key_env=p.key_env,
                source=p.source,
            )
            for p in catalog.providers
        ],
        models=[
            FileModel(
                id=m.id,
                label=m.label,
                context=m.context,
                context_source=m.context_source,
                max_output=m.max_output,
                capabilities=list(m.capabilities),
                params=dict(m.params),
                quirks=list(m.quirks),
                price=FilePrice(input=m.price_in, output=m.price_out, currency=m.currency),
                scope=m.scope,
                enabled=m.enabled,
            )
            for m in catalog.models
        ],
    )
    data = file.model_dump(mode="json")
    header = f"# {title} (ADR-121): import it in the console, Settings → Models. Never a key here.\n"
    return header + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def parse(text: str) -> tuple[list[ProviderEntry], list[ModelEntry]]:
    """The file's console providers and every model, checked. Raises `ModelFileError` naming the first
    problem. An environment provider of the file is not returned: its project's `.env` defines it."""
    try:
        raw = safe_load(text)
    except yaml.YAMLError as e:
        raise ModelFileError(f"not YAML: {str(e).splitlines()[0]}") from None
    try:
        file = ModelFile.model_validate(raw or {})
    except ValidationError as e:
        first = e.errors()[0]
        where = ".".join(str(p) for p in first["loc"])
        raise ModelFileError(f"{where}: {first['msg']}") from None
    ids = [p.id for p in file.providers]
    if len(ids) != len(set(ids)):
        raise ModelFileError("a provider id appears twice")
    models = [m.id for m in file.models]
    if len(models) != len(set(models)):
        raise ModelFileError("a model id appears twice")
    providers = [
        ProviderEntry(
            id=p.id,
            label=p.label,
            protocol=p.protocol,
            base_url=p.base_url,
            privacy=p.privacy,
            concurrency=p.concurrency,
            source="console",
            key_env=p.key_env,
        )
        for p in file.providers
        if p.source == "console"
    ]
    entries = []
    for m in file.models:
        provider, served = split_model_id(m.id)
        entries.append(
            ModelEntry(
                provider_id=provider,
                served_id=served,
                label=m.label,
                context=m.context,
                context_source=m.context_source,
                max_output=m.max_output,
                capabilities=tuple(m.capabilities),
                params=m.params,
                quirks=tuple(m.quirks),
                price_in=m.price.input,
                price_out=m.price.output,
                currency=m.price.currency,
                scope=m.scope,
                enabled=m.enabled,
            )
        )
    return providers, entries
