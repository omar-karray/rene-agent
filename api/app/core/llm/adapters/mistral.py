"""Mistral's native protocol (`langchain-mistralai`): an output-token cap, no hidden client retries."""

from __future__ import annotations

from langchain_mistralai import ChatMistralAI
from pydantic import SecretStr

from app.core.llm.config import MAX_OUTPUT_TOKENS, READ_TIMEOUT_S, ProviderConfig


def mistral(config: ProviderConfig, *, temperature: float = 0.0) -> ChatMistralAI:
    return ChatMistralAI(
        base_url=config.base_url,
        api_key=SecretStr(config.api_key),
        model_name=config.model,
        temperature=temperature,
        max_tokens=MAX_OUTPUT_TOKENS,
        max_retries=0,
        timeout=int(READ_TIMEOUT_S),
    )
