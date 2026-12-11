"""The OpenAI-compatible protocol: LM Studio, llama.cpp's `llama-server`, Ollama, vLLM, OpenRouter, Google AI
Studio's OpenAI endpoint.

Spike S3 findings encoded here: thinking off for structured calls (`reasoning_effort="none"`: with thinking
on, the JSON grammar made Gemma loop and leak its reasoning into fields), an output-token cap against
degenerate loops, a 3 s connect timeout, no hidden client retries. A streamed answer asks for its usage
(`stream_usage=True`, i.e. `stream_options.include_usage`, which LangChain leaves off for any non-OpenAI
base URL).

A model with the `strip_thought` quirk (ADR-121) gets its answers through `ThoughtStripping`, a transport that
removes `<thought>` blocks from the server's reply before the OpenAI SDK reads it: the SDK parses json_schema
answer itself, so the thought must be gone by then. Async calls only: the product makes no sync call.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx2
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.core.llm.config import CONNECT_TIMEOUT_S, MAX_OUTPUT_TOKENS, READ_TIMEOUT_S, ProviderConfig
from app.core.llm.quirks import ThoughtFilter, strip_thought


def openai_compatible(
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> ChatOpenAI:
    """`transport`: where requests go (a recorded server in tests); the network when None."""
    if "strip_thought" in config.quirks:
        transport = ThoughtStripping(transport or httpx2.AsyncHTTPTransport())
    return ChatOpenAI(
        base_url=config.base_url,
        api_key=SecretStr(config.api_key),
        model=config.model,
        temperature=temperature,
        reasoning_effort="none",
        max_completion_tokens=max_tokens,
        stream_usage=True,  # a streamed answer reports its tokens too (off by default for our base URL)
        max_retries=0,
        timeout=(CONNECT_TIMEOUT_S, READ_TIMEOUT_S),  # (connect, read): the SDK's own httpx2 parses it
        http_async_client=None if transport is None else httpx2.AsyncClient(transport=transport),
    )


class ThoughtStripping(httpx2.AsyncBaseTransport):
    """Every chat answer's `<thought>` blocks removed, whole (JSON) or streamed (server-sent events)."""

    def __init__(self, inner: httpx2.AsyncBaseTransport) -> None:
        self._inner = inner

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        response = await self._inner.handle_async_request(request)
        kind = response.headers.get("content-type", "")
        if response.status_code != 200 or not request.url.path.endswith("/chat/completions"):
            return response
        headers = [
            (k, v)
            for k, v in response.headers.items()
            if k.lower() not in {"content-length", "content-encoding"}
        ]
        if kind.startswith("text/event-stream"):
            return httpx2.Response(200, headers=headers, stream=_Events(response), request=request)
        if kind.startswith("application/json"):
            body = json.loads(await response.aread())
            for choice in body.get("choices", []):
                message = choice.get("message") or {}
                if isinstance(message.get("content"), str):
                    message["content"] = strip_thought(message["content"])
            return httpx2.Response(200, headers=headers, content=json.dumps(body).encode(), request=request)
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


class _Events(httpx2.AsyncByteStream):
    """A server-sent event stream with each choice's content passed through its own `ThoughtFilter`."""

    def __init__(self, response: httpx2.Response) -> None:
        self._response = response
        self._filters: dict[int, ThoughtFilter] = {}

    def _event(self, line: str) -> str:
        if not line.startswith("data:") or line[5:].strip() == "[DONE]":
            return line
        chunk: dict[str, Any] = json.loads(line[5:])
        for choice in chunk.get("choices", []):
            delta, f = (
                choice.get("delta") or {},
                self._filters.setdefault(choice.get("index", 0), ThoughtFilter()),
            )
            if isinstance(delta.get("content"), str):
                delta["content"] = f.feed(delta["content"])
            if choice.get("finish_reason") and (rest := f.flush()):
                choice["delta"] = {**delta, "content": (delta.get("content") or "") + rest}
        return "data: " + json.dumps(chunk)

    async def __aiter__(self) -> AsyncIterator[bytes]:
        async for line in self._response.aiter_lines():
            yield (self._event(line) + "\n").encode()

    async def aclose(self) -> None:
        await self._response.aclose()
