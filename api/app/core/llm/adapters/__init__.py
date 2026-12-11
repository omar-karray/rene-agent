"""One adapter per protocol: the only modules that import a chat-model class (hard rule 3).

A provider names its protocol (`ProviderConfig.protocol`), never its product: a new server that speaks a known
protocol is configuration, not code. Imports are local to each adapter so tests never need the cloud SDKs.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from langchain_core.language_models.chat_models import BaseChatModel

from app.core.llm.config import MAX_OUTPUT_TOKENS, ProviderConfig
from app.core.llm.errors import LLMUnavailable

if TYPE_CHECKING:
    import httpx2


def chat_model(
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> BaseChatModel:
    """Build the LangChain chat model of a provider, through its protocol's adapter. `transport`: a recorded
    server in tests (OpenAI-compatible protocol only)."""
    if not config.configured:
        raise LLMUnavailable(f"{config.name}: not configured (URL, model or key missing)")
    if config.protocol == "openai_compatible":
        from app.core.llm.adapters.openai_compatible import openai_compatible

        return openai_compatible(config, temperature=temperature, max_tokens=max_tokens, transport=transport)
    from app.core.llm.adapters.mistral import mistral

    return mistral(config, temperature=temperature, max_tokens=max_tokens)
