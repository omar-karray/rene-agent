"""LLM provider layer (T1.1, ADR-024; a package since the providers lane, ADR-121).

The modules, each with one job:
- `config`: a provider's configuration (URL, key, models, scope, concurrency) and the `.env` readers;
- `adapters/`: one chat-model builder per protocol, the only modules that import a chat-model class (hard
  rule 3);
- `calls`: what a call takes and gives back (structured answers, tool turns, stream events, tokens);
- `client`: one provider's calls, behind its concurrency gate, a cloud one masked (hard rule 12);
- `quirks/`: what a model does that its protocol does not expect, undone in code: one module per quirk and
  the registry the adapter and the client ask, by stage (ADR-121);
- `limits`: a provider's 429 read (per minute, per day, how long to wait) and what the PO is told of it;
- `health`: `GET {base}/models`, no customer text sent;
- `router`: the process's providers and the provider and model each graph runs on (ADR-062);
- `check`: `make llm-check` (`python -m app.core.llm`).

Every name the single module exported stays importable from here: the graphs, the bench and the evals import
`from app.core.llm import …` and never need to know which module holds a name.
"""

from app.core.llm.adapters import chat_model
from app.core.llm.calls import (
    ATTEMPT,
    PROMPTS_DIR,
    RETRY_PROMPT,
    RETRY_PROMPT_FILE,
    Check,
    Final,
    Masker,
    Partial,
    Redactor,
    Retry,
    StreamEvent,
    Structured,
    T,
    Tokens,
    ToolSpec,
    ToolTurn,
    attempt_config,
    response_format,
    tokens_of,
    total_tokens,
)
from app.core.llm.check import PING_MESSAGES, _Ping, _provider_line, llm_check
from app.core.llm.client import LLMClient, _redact_values, _restored_turn, needs_redactor
from app.core.llm.config import (
    CONNECT_TIMEOUT_S,
    DEFAULT_LOCAL_API_KEY,
    DEFAULT_LOCAL_LABEL,
    DEFAULT_MISTRAL_MODEL,
    DEFAULT_SAMPLING,
    LAB_MODELS_KEY,
    LEGACY_LOCAL_PREFIX,
    LOCAL_LABEL_KEY,
    LOCAL_PREFIX,
    MAX_OUTPUT_TOKENS,
    MISTRAL_BASE_URL,
    MISTRAL_LABEL,
    MODELS_KEY,
    PROVIDERS,
    READ_TIMEOUT_S,
    LocalKey,
    ModelLimits,
    ModelProvider,
    ProviderConfig,
    Sampling,
    Scope,
    listed_models,
    local_env,
    local_key_source,
)
from app.core.llm.errors import (
    CloudRedactionRequired,
    LLMError,
    LLMOutputError,
    LLMUnavailable,
    ProviderLimit,
)
from app.core.llm.health import Health, HealthStatus, check_health
from app.core.llm.limits import LimitInfo, classify, limit_of, limit_view
from app.core.llm.router import _UNCONFIGURED, Assignments, LLMRouter, ModelChoice, _Shared

__all__ = [
    "ATTEMPT",
    "CONNECT_TIMEOUT_S",
    "DEFAULT_LOCAL_API_KEY",
    "DEFAULT_LOCAL_LABEL",
    "DEFAULT_MISTRAL_MODEL",
    "DEFAULT_SAMPLING",
    "LAB_MODELS_KEY",
    "LEGACY_LOCAL_PREFIX",
    "LOCAL_LABEL_KEY",
    "LOCAL_PREFIX",
    "MAX_OUTPUT_TOKENS",
    "MISTRAL_BASE_URL",
    "MISTRAL_LABEL",
    "MODELS_KEY",
    "PING_MESSAGES",
    "PROMPTS_DIR",
    "PROVIDERS",
    "READ_TIMEOUT_S",
    "RETRY_PROMPT",
    "RETRY_PROMPT_FILE",
    "_UNCONFIGURED",
    "Assignments",
    "Check",
    "CloudRedactionRequired",
    "Final",
    "Health",
    "HealthStatus",
    "LLMClient",
    "LLMError",
    "LLMOutputError",
    "LLMRouter",
    "LLMUnavailable",
    "LimitInfo",
    "LocalKey",
    "Masker",
    "ModelChoice",
    "ModelLimits",
    "ModelProvider",
    "Partial",
    "ProviderConfig",
    "ProviderLimit",
    "Redactor",
    "Retry",
    "Sampling",
    "Scope",
    "StreamEvent",
    "Structured",
    "T",
    "Tokens",
    "ToolSpec",
    "ToolTurn",
    "_Ping",
    "_Shared",
    "_provider_line",
    "_redact_values",
    "_restored_turn",
    "attempt_config",
    "chat_model",
    "check_health",
    "classify",
    "limit_of",
    "limit_view",
    "listed_models",
    "llm_check",
    "local_env",
    "local_key_source",
    "needs_redactor",
    "response_format",
    "tokens_of",
    "total_tokens",
]
