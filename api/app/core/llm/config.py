"""A provider's configuration: where it answers, with which key, which models, how many calls at once.

Providers
- `local`: any OpenAI-compatible server we host: LM Studio on the Mac mini today (through LM Link or the
  network), llama.cpp's `llama-server`, Ollama, vLLM or a rented GPU server tomorrow. Only `LOCAL_LLM_URL` /
  `LOCAL_LLM_MODEL` change (TC.21, ADR-078: the keys name the role, not one server product; the older
  `LMSTUDIO_*` names are still read, see `local_env`). `LOCAL_LLM_LABEL` names where it runs in the UIs.
- `mistral`: cloud API. A cloud client cannot be built without a redactor (hard rule 12, `client.py`).

Two scopes (TC.30): the product (René's chat, the analysis, prioritization and story graphs) runs on the
product's models (`MISTRAL_MODELS`); the lab (the generators, the bench) may also use the lab's
(`MISTRAL_LAB_MODELS`), models tried there and kept out of the product.

Spike S3 findings encoded here: an output-token cap against degenerate loops and a 3 s connect timeout (an
unreachable server fails fast instead of hanging 120 s); one request at a time to the local server
(`LLM_LOCAL_CONCURRENCY`, default 1).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, get_args

ModelProvider = Literal["local", "mistral"]
PROVIDERS: tuple[ModelProvider, ...] = get_args(ModelProvider)

CONNECT_TIMEOUT_S = 3.0
READ_TIMEOUT_S = 120.0
MAX_OUTPUT_TOKENS = 2000
MISTRAL_BASE_URL = "https://api.mistral.ai/v1"
DEFAULT_MISTRAL_MODEL = "mistral-medium-2604"  # D8: pinned dated id, chosen in spike S3 (owner decision)


# The `local` provider's keys (TC.21, ADR-078): `LOCAL_LLM_<key>`, named after the role, so swapping LM Studio
# for llama.cpp, Ollama or vLLM renames nothing. The LM Studio names they replace (`LMSTUDIO_<key>`) are still
# read, indefinitely, when the new one is unset or empty: the live and production `.env` files use them, and
# `scripts/gen-env.sh` never appends a new name beside its legacy twin (two names for one value would be
# ambiguous).
LOCAL_PREFIX = "LOCAL_LLM_"
LEGACY_LOCAL_PREFIX = "LMSTUDIO_"
LocalKey = Literal["URL", "API_KEY", "MODEL"]
LOCAL_LABEL_KEY = "LOCAL_LLM_LABEL"
# where the self-hosted model runs today: the UIs' name for it until `.env` says (`LOCAL_LLM_LABEL`)
DEFAULT_LOCAL_LABEL = "Mac mini"
MISTRAL_LABEL = "Mistral"
DEFAULT_LOCAL_API_KEY = "lm-studio"  # a server without auth takes any bearer; the client library needs one


def local_key_source(env: Mapping[str, str], key: LocalKey) -> str | None:
    """The `.env` name that sets the `local` provider's `key`: `LOCAL_LLM_<key>`, else the legacy
    `LMSTUDIO_<key>`; None when neither holds a value (an empty value counts as unset, so an empty new name
    never hides the old)."""
    for name in (LOCAL_PREFIX + key, LEGACY_LOCAL_PREFIX + key):
        if env.get(name):
            return name
    return None


def local_env(env: Mapping[str, str], key: LocalKey) -> str:
    """The `local` provider's `key` (`URL`, `API_KEY`, `MODEL`) as `local_key_source` resolves it, "" when
    unset. Every reader of these keys goes through here: the router, the embeddings, the evals and the host's
    tools."""
    source = local_key_source(env, key)
    return "" if source is None else env[source]


# The .env key that lists a provider's allowed models. The self-hosted server's list comes later:
# `LOCAL_LLM_MODELS` slots in here and in `from_env`, and the rest (router, console, chat) already reads
# `allowed`.
MODELS_KEY: dict[str, str] = {"local": "LOCAL_LLM_MODEL", "mistral": "MISTRAL_MODELS"}
# The .env key that lists the lab's extra models (TC.30): Mistral only, the self-hosted server has its one.
LAB_MODELS_KEY = "MISTRAL_LAB_MODELS"

# Who a job is for (TC.30): `product`, René's chat and the analysis, prioritization and story graphs, on the
# product's models; `lab`, the generators and the bench, which may also use the lab's.
Scope = Literal["product", "lab"]


def listed_models(listed: str) -> tuple[str, ...]:
    """A comma list from .env (`MISTRAL_MODELS`): trimmed, empty pieces and repeats dropped, order kept."""
    return tuple(dict.fromkeys(m.strip() for m in listed.split(",") if m.strip()))


# How the API talks to a provider (ADR-121): one adapter per protocol (`adapters/`). A provider names its
# protocol, never its product: a new server that speaks a known protocol is configuration, not code.
ProviderProtocol = Literal["openai_compatible", "mistral"]
PROTOCOLS: tuple[ProviderProtocol, ...] = get_args(ProviderProtocol)
# Who receives the text (hard rule 12): masking is decided by this class, never by a provider's name.
Privacy = Literal["self_hosted", "third_party"]
# What a model needs worked around (ADR-121): the names of `quirks/registry.py`, as a type for Pydantic and
# mypy (a test keeps the two equal). Each quirk's stage, help and code live in the registry.
Quirk = Literal["strip_thought", "recover_tool_calls", "no_thinking_switch", "keep_thought_signature"]


@dataclass(frozen=True)
class ModelLimits:
    """What one model holds, as the console's catalog declares it (ADR-121): its context window and its
    maximum output, in tokens; None when the catalog does not say (an `.env` model never imported, a test)."""

    context: int | None = None
    max_output: int | None = None

    @property
    def output_cap(self) -> int:
        """The most a call to this model may write: the cap every client sends (`MAX_OUTPUT_TOKENS`), lower
        when the model itself writes less. What a call keeps free of its window for the answer (ADR-061)."""
        return min(self.max_output or MAX_OUTPUT_TOKENS, MAX_OUTPUT_TOKENS)


@dataclass(frozen=True)
class ProviderConfig:
    """One provider as a client needs it. `name` is its id: `local` and `mistral` from the environment, any
    catalog id (`google-ai-studio`) for one added in the console (ADR-121).

    `cloud`: its privacy class is `third_party` (someone else receives the text): every call is masked (hard
    rule 12), whatever the provider's name; `privacy` says it in the catalog's word."""

    name: str
    base_url: str
    api_key: str = field(repr=False)
    model: str  # the default: what a graph runs on when nothing chose another model of this provider
    cloud: bool
    concurrency: int
    models: tuple[
        str, ...
    ] = ()  # the allowed models (`MISTRAL_MODELS`); empty: the default alone (`allowed`)
    lab_models: tuple[str, ...] = ()  # the lab's extra models (`MISTRAL_LAB_MODELS`, TC.30)
    label: str = ""  # where it runs, as the UIs name it (`LOCAL_LLM_LABEL`, « Mistral »); never a secret
    protocol: ProviderProtocol = "openai_compatible"
    enabled: bool = True  # a provider disabled in the console is refused, never removed
    # where its models come from when one is refused: `.env` (`MODELS_KEY`) or the console's catalog
    listed_in: Literal["env", "catalog"] = "env"
    quirks: tuple[Quirk, ...] = ()  # the current model's (`model`): set per client by the router
    # each catalog model's quirks, read by the router when it builds that model's client
    model_quirks: Mapping[str, tuple[Quirk, ...]] = field(default_factory=dict, hash=False)
    limits: ModelLimits = ModelLimits()  # the current model's (`model`): set per client by the router
    # each catalog model's window and output cap, read by the router like the quirks (`LLMRouter.limits`)
    model_limits: Mapping[str, ModelLimits] = field(default_factory=dict, hash=False)

    @property
    def privacy(self) -> Privacy:
        return "third_party" if self.cloud else "self_hosted"

    @classmethod
    def from_env(cls, name: ModelProvider, env: Mapping[str, str] | None = None) -> ProviderConfig:
        e = os.environ if env is None else env
        if name == "local":
            return cls(
                name="local",
                base_url=local_env(e, "URL"),
                api_key=local_env(e, "API_KEY") or DEFAULT_LOCAL_API_KEY,
                model=local_env(e, "MODEL"),
                cloud=False,
                concurrency=int(e.get("LLM_LOCAL_CONCURRENCY") or 1),
                label=e.get(LOCAL_LABEL_KEY) or DEFAULT_LOCAL_LABEL,
            )
        return cls(
            name="mistral",
            protocol="mistral",
            base_url=e.get("MISTRAL_BASE_URL") or MISTRAL_BASE_URL,
            api_key=e.get("MISTRAL_API_KEY", ""),
            model=e.get("MISTRAL_MODEL") or DEFAULT_MISTRAL_MODEL,
            cloud=True,
            concurrency=int(e.get("LLM_CLOUD_CONCURRENCY") or 4),
            models=listed_models(e.get("MISTRAL_MODELS", "")),
            lab_models=listed_models(e.get(LAB_MODELS_KEY, "")),
            label=MISTRAL_LABEL,
        )

    @property
    def allowed(self) -> tuple[str, ...]:
        """The models a graph or the PO may choose on this provider: those listed, else the default alone."""
        return self.models or ((self.model,) if self.model else ())

    @property
    def lab_only(self) -> tuple[str, ...]:
        """The lab's extra models: listed for the lab and not for the product (a model in both is the
        product's)."""
        return tuple(m for m in self.lab_models if m not in self.allowed)

    def allowed_in(self, scope: Scope) -> tuple[str, ...]:
        """The models a job of `scope` may run on: the product's, then for the lab its extra ones."""
        return self.allowed if scope == "product" else (*self.allowed, *self.lab_only)

    @property
    def unlisted_default(self) -> str | None:
        """Why the list is inconsistent (the default is not one of the allowed models), or None. Reported as
        the provider's refusal rather than raised: an .env typo must not stop the API from starting."""
        if not self.models or self.model in self.models:
            return None
        listed = ", ".join(self.models)
        if self.listed_in == "catalog" or self.name not in MODELS_KEY:
            return f"the default model {self.model} is not among the enabled models ({listed}): enable it"
        return f"the default model {self.model} is not in {MODELS_KEY[self.name]} ({listed}): add it in .env"

    @property
    def configured(self) -> bool:
        """URL, model and key are set (a `<placeholder>` from .env.example does not count)."""
        return (
            self.base_url.startswith("http")
            and "<" not in self.base_url
            and bool(self.model and self.api_key)
        )


@dataclass(frozen=True)
class Sampling:
    """A client's sampling, when its caller sets it (the bench's question generator, ADR-120): the model's
    temperature and its output cap. The default is the app's: 0, `MAX_OUTPUT_TOKENS`."""

    temperature: float = 0.0
    max_tokens: int = MAX_OUTPUT_TOKENS


DEFAULT_SAMPLING = Sampling()
