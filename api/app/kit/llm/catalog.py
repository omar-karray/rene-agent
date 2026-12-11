"""What a provider and a model of the catalog are (ADR-121), as plain values: no database, no network.

A provider has an id (a slug, `google-ai-studio`), a protocol (`openai_compatible` | `mistral`), a base URL, a
privacy class (`self_hosted` | `third_party`: masking follows it, hard rule 12), a concurrency, and a source:
the environment's (`local`, `mistral`, editable in `.env` only) or the console's. Its key is never a field
here: `KeyState` says whether one is set, where, by whom and when, nothing more.

A model is `provider/served_id`: a label, its context window (and who set it: its provider or the PO) and
maximum output, the capabilities it declares, its default parameters, its quirks, its price per million
tokens in and out, its scope (`product` | `lab`), whether it is enabled, and the probe's last verification.
Its cost is computed by code (hard rule 1).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal, get_args

from app.core.llm.config import Privacy, ProviderProtocol, Quirk, Scope

Source = Literal["env", "console"]
# What a model declares it can do (the model file, the catalog table); what it was verified to do is its
# verification's steps, never this list.
Capability = Literal["tools", "json_schema", "vision", "reasoning"]
CAPABILITIES: tuple[Capability, ...] = get_args(Capability)
# The probe's steps (`probe.py`): one tool call, a two-round tool loop, one json_schema answer.
ProbeStep = Literal["tool_call", "tool_loop", "json_schema"]
PROBE_STEPS: tuple[ProbeStep, ...] = get_args(ProbeStep)
VerificationStatus = Literal["passed", "failed", "never"]
# Who set a model's window (ADR-061, amended): `provider`, read from it when the model entered the catalog or
# at its last « Test » (refreshed when it reports another); `po`, typed in the console (never overwritten).
ContextSource = Literal["provider", "po"]
CONTEXT_SOURCES: tuple[ContextSource, ...] = get_args(ContextSource)

# 1 to 16 characters, lowercase letters, digits and inner dashes: it is stored in `run.provider` (VARCHAR 16)
PROVIDER_ID = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,14}[a-z0-9])?")
MILLION = Decimal(1_000_000)


def provider_id_refusal(provider_id: str) -> str | None:
    """Why `provider_id` cannot name a provider, or None."""
    if PROVIDER_ID.fullmatch(provider_id) is None:
        return (
            f"{provider_id!r} is not a provider id: 1 to 16 lowercase letters, digits or inner dashes "
            "(google-ai-studio)"
        )
    return None


def model_id(provider_id: str, served_id: str) -> str:
    """A catalog model's id: its provider's id, a slash, the id the provider serves it under."""
    return f"{provider_id}/{served_id}"


def split_model_id(catalog_id: str) -> tuple[str, str]:
    """`provider/served_id` → (provider, served_id); the served id may hold slashes of its own."""
    provider, sep, served = catalog_id.partition("/")
    if not sep or not provider or not served:
        raise ValueError(f"{catalog_id!r} is not a catalog model id (provider/model)")
    return provider, served


@dataclass(frozen=True)
class KeyState:
    """Whether a provider's key is set, and where: sealed in the catalog (`console`), or in `.env` under
    `env_name`. Who set a sealed one and when; never the key, nor a piece of it."""

    set: bool
    via: Literal["console", "env"] | None = None
    env_name: str | None = None
    set_by: str | None = None
    set_at: datetime | None = None


@dataclass(frozen=True)
class ProviderEntry:
    id: str
    label: str
    protocol: ProviderProtocol
    base_url: str
    privacy: Privacy = "third_party"  # a console-added provider is someone else's until an admin says
    concurrency: int = 1
    source: Source = "console"
    enabled: bool = True
    key_env: str | None = None  # the `.env` name of its key, never a value
    created_by: str = "local"

    @property
    def editable(self) -> bool:
        """An environment provider is edited in `.env` only."""
        return self.source == "console"

    @property
    def masked(self) -> bool:
        """Its calls are pseudonymised on the way out (hard rule 12): decided by the privacy class."""
        return self.privacy == "third_party"


@dataclass(frozen=True)
class StepResult:
    """One probe step: passed or not, why in one line, what the model answered (the invented prompt's only),
    how long it took."""

    name: ProbeStep
    passed: bool
    detail: str
    reply: str
    seconds: float

    def to_json(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "detail": self.detail,
            "reply": self.reply,
            "seconds": self.seconds,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> StepResult:
        return cls(
            name=data["name"],
            passed=bool(data["passed"]),
            detail=str(data.get("detail", "")),
            reply=str(data.get("reply", "")),
            seconds=float(data.get("seconds", 0.0)),
        )


@dataclass(frozen=True)
class Verification:
    """The probe's last run on a model: when, and each step's outcome."""

    at: datetime
    steps: tuple[StepResult, ...]

    @property
    def passed(self) -> frozenset[ProbeStep]:
        return frozenset(s.name for s in self.steps if s.passed)

    @property
    def status(self) -> VerificationStatus:
        return "passed" if all(s.passed for s in self.steps) and self.steps else "failed"

    def to_json(self) -> dict[str, Any]:
        return {"at": self.at.isoformat(), "steps": [s.to_json() for s in self.steps]}

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Verification:
        return cls(
            at=datetime.fromisoformat(str(data["at"])),
            steps=tuple(StepResult.from_json(s) for s in data.get("steps", ())),
        )


@dataclass(frozen=True)
class ModelEntry:
    provider_id: str
    served_id: str
    label: str = ""
    context: int | None = None
    max_output: int | None = None
    capabilities: tuple[Capability, ...] = ()
    params: Mapping[str, Any] = field(default_factory=dict, hash=False)
    quirks: tuple[Quirk, ...] = ()
    price_in: Decimal | None = None  # per million input tokens
    price_out: Decimal | None = None  # per million output tokens
    currency: str = "USD"
    scope: Scope = "product"
    enabled: bool = True
    verification: Verification | None = None
    # None exactly when the window is unknown; a window with no source predates sources: the PO's
    context_source: ContextSource | None = None

    def __post_init__(self) -> None:
        source = None if self.context is None else (self.context_source or "po")
        object.__setattr__(self, "context_source", source)

    @property
    def id(self) -> str:
        return model_id(self.provider_id, self.served_id)

    @property
    def status(self) -> VerificationStatus:
        return "never" if self.verification is None else self.verification.status


def cost_of(model: ModelEntry, input_tokens: int, output_tokens: int) -> Decimal | None:
    """What a call cost, from the tokens the provider reported and the model's prices (hard rule 1: code
    computes). None when a price is unknown: a partial cost would understate what was spent."""
    if model.price_in is None or model.price_out is None:
        return None
    return (model.price_in * input_tokens + model.price_out * output_tokens) / MILLION


@dataclass(frozen=True)
class Catalog:
    """The providers and models as the store holds them, and each provider's key state."""

    providers: tuple[ProviderEntry, ...] = ()
    models: tuple[ModelEntry, ...] = ()
    keys: Mapping[str, KeyState] = field(default_factory=dict, hash=False)

    def provider(self, provider_id: str) -> ProviderEntry | None:
        return next((p for p in self.providers if p.id == provider_id), None)

    def model(self, catalog_id: str) -> ModelEntry | None:
        return next((m for m in self.models if m.id == catalog_id), None)

    def models_of(self, provider_id: str) -> tuple[ModelEntry, ...]:
        return tuple(m for m in self.models if m.provider_id == provider_id)

    def key(self, provider_id: str) -> KeyState:
        return self.keys.get(provider_id, KeyState(set=False))
