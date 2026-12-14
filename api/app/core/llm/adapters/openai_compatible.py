"""The OpenAI-compatible protocol: LM Studio, llama.cpp's `llama-server`, Ollama, vLLM, OpenRouter, Google AI
Studio's OpenAI endpoint.

Spike S3 findings encoded here: thinking off for structured calls (`reasoning_effort="none"`: with thinking
on, the JSON grammar made Gemma loop and leak its reasoning into fields; left out for a model whose provider
refuses the switch, its `request` quirks, ADR-121), an output-token cap against
degenerate loops, a 3 s connect timeout, no hidden client retries. A streamed answer asks for its usage
(`stream_usage=True`, i.e. `stream_options.include_usage`, which LangChain leaves off for any non-OpenAI
base URL).

A model with quirks at the `stream` stage (ADR-121, `quirks/registry.py`) gets its answers through
`StreamFiltering`, a transport that runs them on the server's reply before the OpenAI SDK reads it: the SDK
parses a json_schema answer itself, so the text must be clean by then. A model with quirks at the `exchange`
stage gets its requests and whole answers through `Exchanging`, which hands their JSON to that stage (what a
reply carries that the next request must give back, and LangChain drops: Gemini 3's thought signatures). The
adapter asks the registry for those stages and names no quirk. Async calls only: the product makes no sync
call.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx2
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.core.llm.config import CONNECT_TIMEOUT_S, MAX_OUTPUT_TOKENS, READ_TIMEOUT_S, ProviderConfig
from app.core.llm.quirks import (
    ExchangeStage,
    StreamStage,
    TextFilter,
    exchange_stage,
    request_omits,
    stream_stage,
)

CHAT_PATH = "/chat/completions"


def openai_compatible(
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int = MAX_OUTPUT_TOKENS,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> ChatOpenAI:
    """`transport`: where requests go (a recorded server in tests); the network when None."""
    if (stage := stream_stage(config.quirks)) is not None:
        transport = StreamFiltering(transport or httpx2.AsyncHTTPTransport(), stage)
    if (both_ways := exchange_stage(config.quirks)) is not None:
        transport = Exchanging(transport or httpx2.AsyncHTTPTransport(), both_ways)
    return ChatOpenAI(
        base_url=config.base_url,
        api_key=SecretStr(config.api_key),
        model=config.model,
        temperature=temperature,
        reasoning_effort=None if "reasoning_effort" in request_omits(config.quirks) else "none",
        max_completion_tokens=max_tokens,
        stream_usage=True,  # a streamed answer reports its tokens too (off by default for our base URL)
        max_retries=0,
        timeout=(CONNECT_TIMEOUT_S, READ_TIMEOUT_S),  # (connect, read): the SDK's own httpx2 parses it
        http_async_client=None if transport is None else httpx2.AsyncClient(transport=transport),
    )


class StreamFiltering(httpx2.AsyncBaseTransport):
    """Every chat answer's content through the model's `stream` stage, whole (JSON) or streamed (server-sent
    events)."""

    def __init__(self, inner: httpx2.AsyncBaseTransport, stage: StreamStage) -> None:
        self._inner, self._stage = inner, stage

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        response = await self._inner.handle_async_request(request)
        kind = response.headers.get("content-type", "")
        if response.status_code != 200 or not request.url.path.endswith(CHAT_PATH):
            return response
        headers = [
            (k, v)
            for k, v in response.headers.items()
            if k.lower() not in {"content-length", "content-encoding"}
        ]
        if kind.startswith("text/event-stream"):
            events = _Events(response, self._stage)
            return httpx2.Response(200, headers=headers, stream=events, request=request)
        if kind.startswith("application/json"):
            body = json.loads(await response.aread())
            for choice in body.get("choices", []):
                message = choice.get("message") or {}
                if isinstance(message.get("content"), str):
                    message["content"] = self._stage.text(message["content"])
            return httpx2.Response(200, headers=headers, content=json.dumps(body).encode(), request=request)
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


class Exchanging(httpx2.AsyncBaseTransport):
    """Every chat request's body and whole answer through the model's `exchange` stage, as JSON. A streamed
    answer passes as it came: the product streams text and structured answers, never a tool turn
    (`LLMClient.tool_turn` waits for the whole answer)."""

    def __init__(self, inner: httpx2.AsyncBaseTransport, stage: ExchangeStage) -> None:
        self._inner, self._stage = inner, stage

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        if not request.url.path.endswith(CHAT_PATH):
            return await self._inner.handle_async_request(request)
        body = self._stage.outgoing(json.loads(await request.aread()))
        headers = [(k, v) for k, v in request.headers.items() if k.lower() != "content-length"]
        sent = httpx2.Request(
            request.method,
            request.url,
            headers=headers,
            content=json.dumps(body).encode(),
            extensions=request.extensions,
        )
        response = await self._inner.handle_async_request(sent)
        if response.status_code != 200 or not response.headers.get("content-type", "").startswith(
            "application/json"
        ):
            return response
        raw = await response.aread()
        self._stage.incoming(json.loads(raw))
        kept = [
            (k, v)
            for k, v in response.headers.items()
            if k.lower() not in {"content-length", "content-encoding"}
        ]
        return httpx2.Response(200, headers=kept, content=raw, request=sent)

    async def aclose(self) -> None:
        await self._inner.aclose()


class _Events(httpx2.AsyncByteStream):
    """A server-sent event stream with each choice's content passed through its own filter."""

    def __init__(self, response: httpx2.Response, stage: StreamStage) -> None:
        self._response, self._stage = response, stage
        self._filters: dict[int, TextFilter] = {}

    def _event(self, line: str) -> str:
        if not line.startswith("data:") or line[5:].strip() == "[DONE]":
            return line
        chunk: dict[str, Any] = json.loads(line[5:])
        for choice in chunk.get("choices", []):
            delta, index = choice.get("delta") or {}, choice.get("index", 0)
            if index not in self._filters:
                self._filters[index] = self._stage.filter()
            f = self._filters[index]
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
