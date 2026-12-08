"""LLM provider layer (app/core/llm.py): offline, on scripted fake models (hard rules 2, 3, 7, 12)."""

import asyncio
import contextlib
import itertools
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, cast

import httpx
import httpx2
import openai
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel

from app.core.llm import (
    CloudRedactionRequired,
    Final,
    LLMClient,
    LLMOutputError,
    LLMRouter,
    LLMUnavailable,
    Partial,
    ProviderConfig,
    ReplayStore,
    Retry,
    Tokens,
    ToolSpec,
    chat_model,
    check_health,
    tokens_of,
    total_tokens,
)
from app.llm_routes import get_llm_router
from app.main import app
from tests.fakes import ScriptedToolModel, tool_call, with_usage

pytestmark = pytest.mark.anyio

APP_DIR = Path(__file__).resolve().parents[1] / "app"
LOCAL_ENV = {
    "LOCAL_LLM_URL": "http://mac-mini.test:1234/v1",
    "LOCAL_LLM_MODEL": "google/gemma-4-26b-a4b-qat",
    "LLM_PROVIDER": "local",
}


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class Verdict(BaseModel):
    kind: Literal["bug", "feature_request"]


class ScriptedModel:
    """Stands in for a chat model: each call returns the next scripted structured output (or raises it)."""

    def __init__(self, outputs: list[Any], delay: float = 0.0) -> None:
        self.outputs = list(outputs)
        self.delay = delay
        self.calls: list[list[BaseMessage]] = []
        self.kwargs: dict[str, Any] = {}
        self.active = 0
        self.max_active = 0

    def with_structured_output(self, schema: type[BaseModel], **kwargs: Any) -> RunnableLambda[Any, Any]:
        self.kwargs = kwargs
        return RunnableLambda(self._call)

    async def _call(self, messages: list[BaseMessage]) -> Any:
        self.calls.append(list(messages))
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(self.delay)
        self.active -= 1
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out


def ok(kind: str = "bug") -> dict[str, Any]:
    return {"parsed": Verdict.model_validate({"kind": kind}), "parsing_error": None, "raw": None}


def invalid(error: str = "kind: Input should be 'bug' or 'feature_request'") -> dict[str, Any]:
    return {"parsed": None, "parsing_error": error, "raw": None}


def client_with(model: ScriptedModel, concurrency: int = 1) -> LLMClient:
    config = ProviderConfig.from_env("local", {**LOCAL_ENV, "LLM_LOCAL_CONCURRENCY": str(concurrency)})
    return LLMClient(config, cast(BaseChatModel, model))


MESSAGES: list[BaseMessage] = [
    SystemMessage("classe"),
    HumanMessage("<retour_client>ça plante</retour_client>"),
]


# ── provider factory ─────────────────────────────────────────────────────────────


def test_local_model_encodes_spike_s3_findings() -> None:
    model: Any = chat_model(ProviderConfig.from_env("local", LOCAL_ENV))

    assert model.reasoning_effort == "none"  # thinking off: no reasoning leaking into JSON fields
    assert model.max_retries == 0  # our single retry is the only one
    assert model.max_tokens == 2000  # a degenerate loop stops
    assert model.request_timeout == (3.0, 120.0)  # (connect, read): an unreachable server fails fast
    assert model.model_name == "google/gemma-4-26b-a4b-qat"
    assert model.openai_api_base == "http://mac-mini.test:1234/v1"
    # a streamed answer asks for its tokens (`stream_options.include_usage`): LangChain leaves it off for a
    # base URL that is not OpenAI's
    assert model.stream_usage is True
    assert model._should_stream_usage() is True


@pytest.mark.parametrize("url", ["", "http://<mac-mini-host>:1234/v1"])
def test_unconfigured_local_provider_is_unavailable(url: str) -> None:
    with pytest.raises(LLMUnavailable, match="not configured"):
        chat_model(ProviderConfig.from_env("local", {**LOCAL_ENV, "LOCAL_LLM_URL": url}))


def test_cloud_client_cannot_exist_without_a_redactor() -> None:
    config = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
    with pytest.raises(CloudRedactionRequired):
        LLMClient(config)
    router = LLMRouter({**LOCAL_ENV, "MISTRAL_API_KEY": "k"})
    # the router's cloud client has its PII masker (TT.1, test_llm_masking.py): Mistral can be chosen
    assert router.refusal("mistral") is None
    assert router.client("mistral")._masker is not None


async def test_cloud_client_sends_only_redacted_text() -> None:
    model = ScriptedModel([ok()])
    config = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
    client = LLMClient(
        config, cast(BaseChatModel, model), redactor=lambda s: s.replace("ça plante", "[REDACTED]")
    )

    await client.structured(Verdict, MESSAGES)

    assert "ça plante" not in str(model.calls[0][1].content)


def test_only_llm_module_imports_chat_model_classes() -> None:
    pattern = re.compile(r"\b(ChatOpenAI|ChatMistralAI)\b|langchain_(openai|mistralai)")
    offenders = [
        str(p.relative_to(APP_DIR))
        for p in APP_DIR.rglob("*.py")
        if p != APP_DIR / "core" / "llm.py" and pattern.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


# ── structured calls ─────────────────────────────────────────────────────────────


async def test_valid_first_answer_needs_one_attempt() -> None:
    model = ScriptedModel([ok("feature_request")])

    result = await client_with(model).structured(Verdict, MESSAGES)

    assert result.value.kind == "feature_request"
    assert (result.attempts, result.provider) == (1, "local")
    assert model.kwargs == {"method": "json_schema", "include_raw": True}


async def test_invalid_answer_is_retried_once_with_the_error_fed_back() -> None:
    model = ScriptedModel([invalid("kind: Input should be 'bug'"), ok()])

    result = await client_with(model).structured(Verdict, MESSAGES)

    assert result.attempts == 2
    retry = model.calls[1]
    assert retry[: len(MESSAGES)] == MESSAGES
    assert "kind: Input should be 'bug'" in str(retry[-1].content)
    assert "ne respectait pas le schéma" in str(retry[-1].content)


async def test_two_invalid_answers_raise_output_error() -> None:
    model = ScriptedModel([invalid(), invalid()])

    with pytest.raises(LLMOutputError, match="after one retry"):
        await client_with(model).structured(Verdict, MESSAGES)
    assert len(model.calls) == 2


async def test_a_failed_code_check_spends_the_single_retry_with_its_message() -> None:
    def no_bug(verdict: Verdict) -> Verdict:
        if verdict.kind == "bug":
            raise ValueError("kind: pas de bug dans ce texte")
        return verdict

    model = ScriptedModel([ok("bug"), ok("feature_request")])

    result = await client_with(model).structured(Verdict, MESSAGES, check=no_bug)

    assert (result.value.kind, result.attempts) == ("feature_request", 2)
    assert "pas de bug dans ce texte" in str(model.calls[1][-1].content)


async def test_a_check_can_normalise_the_value_and_a_second_failure_raises() -> None:
    model = ScriptedModel([ok("bug")])
    result = await client_with(model).structured(
        Verdict, MESSAGES, check=lambda v: Verdict(kind="feature_request")
    )
    assert result.value.kind == "feature_request"

    def refuse(verdict: Verdict) -> Verdict:
        raise ValueError("toujours faux")

    model = ScriptedModel([ok(), ok()])
    with pytest.raises(LLMOutputError, match="toujours faux"):
        await client_with(model).structured(Verdict, MESSAGES, check=refuse)
    assert len(model.calls) == 2


async def test_transport_error_is_unavailable_and_not_retried() -> None:
    model = ScriptedModel([httpx.ConnectError("no route to host")])

    with pytest.raises(LLMUnavailable, match="ConnectError"):
        await client_with(model).structured(Verdict, MESSAGES)
    assert len(model.calls) == 1


@pytest.mark.parametrize(("concurrency", "expected"), [(1, 1), (3, 3)])
async def test_concurrency_gate_protects_the_local_server(concurrency: int, expected: int) -> None:
    model = ScriptedModel([ok(), ok(), ok()], delay=0.02)
    client = client_with(model, concurrency)

    await asyncio.gather(*(client.structured(Verdict, MESSAGES) for _ in range(3)))

    assert model.max_active == expected


# ── router: runtime switch, record and replay ────────────────────────────────────


async def test_recorded_call_replays_without_any_model(tmp_path: Path) -> None:
    model = ScriptedModel([ok("feature_request")])
    router = LLMRouter(
        {**LOCAL_ENV, "LLM_RECORD": "true", "LLM_REPLAY_DIR": str(tmp_path)},
        models={"local": cast(BaseChatModel, model)},
    )
    await router.structured(Verdict, MESSAGES)

    router.set_replay(True)
    replayed = await router.structured(Verdict, MESSAGES)

    assert replayed.value.kind == "feature_request"
    assert replayed.replayed
    assert len(model.calls) == 1
    assert router.replay.count() == 1
    with pytest.raises(LLMUnavailable, match="no recording"):
        await router.structured(Verdict, [HumanMessage("autre retour")])


def test_replay_key_ignores_provider_but_not_content() -> None:
    other = [*MESSAGES[:1], HumanMessage("<retour_client>autre</retour_client>")]

    assert ReplayStore.key(Verdict, MESSAGES) == ReplayStore.key(Verdict, list(MESSAGES))
    assert ReplayStore.key(Verdict, MESSAGES) != ReplayStore.key(Verdict, other)


def test_unknown_provider_is_refused() -> None:
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        LLMRouter({**LOCAL_ENV, "LLM_PROVIDER": "openai"})


def test_a_cloud_provider_can_be_the_startup_choice_with_its_masker() -> None:
    env = {**LOCAL_ENV, "LLM_PROVIDER": "mistral", "MISTRAL_API_KEY": "test-key"}
    assert LLMRouter(env).active == "mistral"
    router = LLMRouter(LOCAL_ENV)
    assert (router.locked("mistral"), router.locked("local")) == (False, False)


# ── health ───────────────────────────────────────────────────────────────────────


def transport(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.MockTransport:
    return httpx.MockTransport(handler)


def models_response(*ids: str) -> Callable[[httpx.Request], httpx.Response]:
    return lambda request: httpx.Response(200, json={"data": [{"id": i} for i in ids]})


async def test_health_ok_when_the_model_is_served() -> None:
    config = ProviderConfig.from_env("local", LOCAL_ENV)
    health = await check_health(config, transport=transport(models_response("google/gemma-4-26b-a4b-qat")))
    assert health.status == "ok"


async def test_health_reports_a_missing_model() -> None:
    config = ProviderConfig.from_env("local", LOCAL_ENV)
    health = await check_health(config, transport=transport(models_response("qwen/qwen3.8-27b")))
    assert health.status == "model_missing"


async def test_health_reports_an_unreachable_server() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    health = await check_health(ProviderConfig.from_env("local", LOCAL_ENV), transport=transport(refuse))
    assert (health.status, health.detail) == ("unreachable", "ConnectTimeout")


async def test_health_reports_auth_errors_and_missing_config() -> None:
    mistral = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
    denied = await check_health(mistral, transport=transport(lambda r: httpx.Response(401)))
    missing = await check_health(ProviderConfig.from_env("mistral", {}))

    assert (denied.status, denied.detail) == ("misconfigured", "HTTP 401")
    assert missing.status == "misconfigured"


# ── endpoints ────────────────────────────────────────────────────────────────────


def test_endpoints_report_health_and_switch_replay(tmp_path: Path) -> None:
    router = LLMRouter(
        {**LOCAL_ENV, "LLM_REPLAY_DIR": str(tmp_path)},
        transport=transport(models_response("google/gemma-4-26b-a4b-qat")),
    )
    app.dependency_overrides[get_llm_router] = lambda: router
    try:
        client = TestClient(app)
        health = client.get("/health/llm").json()
        on = client.put("/llm/replay", json={"on": True})
        off = client.put("/llm/replay", json={"on": False})
        gone = client.put("/llm/active", json={"provider": "mistral"})  # ADR-062: no global model any more
    finally:
        app.dependency_overrides.clear()

    assert (health["active"], health["default"], health["chat_default"]) == ("local", "local", "local")
    assert {p["provider"]: p["status"] for p in health["providers"]} == {
        "local": "ok",
        "mistral": "misconfigured",
    }
    # since TT.1 the cloud client masks PII: no provider is locked; without its key Mistral cannot be chosen
    assert {p["provider"]: p["locked"] for p in health["providers"]} == {"local": False, "mistral": False}
    assert {p["provider"]: p["refusal"] is None for p in health["providers"]} == {
        "local": True,
        "mistral": False,
    }
    assert health["replay"]["on"] is False
    assert on.json() == {"replay": True, "active": "replay"}
    assert off.json() == {"replay": False, "active": "local"}
    assert gone.status_code in (404, 405)


def test_mistral_model_is_built_with_the_same_guards() -> None:
    model: Any = chat_model(ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"}))

    assert (model.model, model.max_retries, model.max_tokens) == ("mistral-medium-2604", 0, 2000)


# ── the assistant's calls: tool turns and streamed structured answers (T8.1) ─────


class Search(BaseModel):
    query: str


class Reply(BaseModel):
    reponse: str
    refs: list[int]


SEARCH = ToolSpec("search_feedback", "Cherche des retours.", Search)


def tool_client(
    script: list[Any], *, cloud: bool = False, concurrency: int = 1
) -> tuple[LLMClient, ScriptedToolModel]:
    model = ScriptedToolModel(script=script)
    if cloud:
        config = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
        redactor: Callable[[str], str] | None = lambda s: s.replace("Jeanne", "<PERSON_1>")  # noqa: E731
    else:
        env = {**LOCAL_ENV, "LLM_LOCAL_CONCURRENCY": str(concurrency)}
        config, redactor = ProviderConfig.from_env("local", env), None
    return LLMClient(config, model, redactor=redactor), model


async def collect(stream: Any) -> list[Any]:
    return [event async for event in stream]


async def test_a_tool_turn_binds_the_tools_and_returns_the_call() -> None:
    client, model = tool_client([tool_call("search_feedback", query="Gantt")])

    turn = await client.tool_turn(MESSAGES, [SEARCH])

    assert turn.message.tool_calls[0]["name"] == "search_feedback"
    assert turn.message.tool_calls[0]["args"] == {"query": "Gantt"}
    assert (turn.provider, turn.model) == ("local", LOCAL_ENV["LOCAL_LLM_MODEL"])
    bound = model.tools[0][0]["function"]
    assert bound["name"] == "search_feedback"
    assert bound["parameters"]["properties"]["query"]["type"] == "string"
    assert model.tool_kwargs == [{}]  # no tool_choice: LM Studio ignores "required" (chat probe)


async def test_a_tool_turn_maps_a_provider_failure_to_unavailable() -> None:
    client, _ = tool_client([httpx.ConnectError("refused")])

    with pytest.raises(LLMUnavailable, match="ConnectError"):
        await client.tool_turn(MESSAGES, [SEARCH])


async def test_tool_turns_and_streams_wait_at_the_same_gate() -> None:
    class Slow(ScriptedToolModel):
        active: int = 0
        peak: int = 0

        async def _agenerate(self, *args: Any, **kwargs: Any) -> Any:
            self.active += 1
            self.peak = max(self.peak, self.active)
            await asyncio.sleep(0.02)
            self.active -= 1
            return self._generate(*args, **kwargs)

    model = Slow(script=[tool_call("search_feedback", query="a"), tool_call("search_feedback", query="b")])
    client = LLMClient(ProviderConfig.from_env("local", LOCAL_ENV), model)

    first = asyncio.create_task(client.tool_turn(MESSAGES, [SEARCH]))
    await asyncio.sleep(0.005)
    assert client.busy  # a second call would wait: the chat says it is queued
    await asyncio.gather(first, client.tool_turn(MESSAGES, [SEARCH]))

    assert model.peak == 1
    assert not client.busy


async def test_a_cloud_tool_turn_redacts_contents_and_tool_call_arguments() -> None:
    client, model = tool_client([tool_call("search_feedback", query="ok")], cloud=True)
    history = [
        *MESSAGES,
        AIMessage("", tool_calls=[{"name": "search_feedback", "args": {"query": "Jeanne"}, "id": "c1"}]),
        ToolMessage("<donnees_outil>Jeanne écrit…</donnees_outil>", tool_call_id="c1"),
    ]

    await client.tool_turn(history, [SEARCH])

    sent = model.seen[0]
    assert "Jeanne" not in repr(sent)
    assert sent[2].tool_calls[0]["args"] == {"query": "<PERSON_1>"}  # type: ignore[attr-defined]
    assert "<PERSON_1>" in str(sent[3].content)


async def test_replay_refuses_the_assistant_calls_before_any_model() -> None:
    router = LLMRouter({**LOCAL_ENV, "LLM_PROVIDER": "replay"})

    with pytest.raises(LLMUnavailable, match="replay"):
        await router.tool_turn(MESSAGES, [SEARCH])
    with pytest.raises(LLMUnavailable, match="replay"):
        router.stream_structured(Reply, MESSAGES)
    assert not router.busy


async def test_a_streamed_answer_grows_then_ends_validated() -> None:
    client, model = tool_client([AIMessage('{"reponse": "Trois retours sur le Gantt.", "refs": [12, 14]}')])

    events = await collect(client.stream_structured(Reply, MESSAGES))

    partials = [e.data.get("reponse") for e in events if isinstance(e, Partial)]
    assert len(partials) > 3  # it streamed in pieces
    texts = [p for p in partials if p]
    assert all(b.startswith(a) for a, b in itertools.pairwise(texts))  # each one extends the last
    final = events[-1]
    assert isinstance(final, Final)
    assert final.result.value == Reply(reponse="Trois retours sur le Gantt.", refs=[12, 14])
    assert final.result.attempts == 1
    assert model.streamed[0]["response_format"]["json_schema"]["name"] == "Reply"
    assert model.streamed[0]["response_format"]["json_schema"]["strict"] is True


async def test_a_refused_streamed_answer_is_retried_once_with_the_reason() -> None:
    client, model = tool_client(
        [
            AIMessage('{"reponse": "Il y a 99 retours.", "refs": [1]}'),
            AIMessage('{"reponse": "Ok.", "refs": []}'),
        ]
    )

    def check(value: Reply) -> Reply:
        if "99" in value.reponse:
            raise ValueError("chiffre absent des outils : 99")
        return value

    events = await collect(client.stream_structured(Reply, MESSAGES, check=check))

    retries = [e for e in events if isinstance(e, Retry)]
    assert [r.error for r in retries] == ["chiffre absent des outils : 99"]
    final = events[-1]
    assert isinstance(final, Final) and final.result.attempts == 2
    assert "chiffre absent des outils : 99" in str(model.seen[1][-1].content)  # the reason fed back


async def test_each_call_reports_the_tokens_its_provider_gave_never_an_estimate() -> None:
    client, _ = tool_client(
        [
            with_usage(tool_call("search_feedback", query="Gantt"), 1200, 18),
            with_usage(AIMessage('{"reponse": "Il y a 99 retours.", "refs": [1]}'), 1500, 12),
            with_usage(AIMessage('{"reponse": "Ok.", "refs": []}'), 1530, 6),
            tool_call("search_feedback", query="sans usage"),
        ]
    )

    def check(value: Reply) -> Reply:
        if "99" in value.reponse:
            raise ValueError("chiffre absent des outils : 99")
        return value

    turn = await client.tool_turn(MESSAGES, [SEARCH])
    events = await collect(client.stream_structured(Reply, MESSAGES, check=check))
    silent = await client.tool_turn(MESSAGES, [SEARCH])

    assert turn.tokens == {"input_tokens": 1200, "output_tokens": 18}
    (retry,) = [e for e in events if isinstance(e, Retry)]
    assert retry.tokens == {"input_tokens": 1500, "output_tokens": 12}  # the refused attempt's own
    final = events[-1]
    assert isinstance(final, Final) and final.result.tokens == {"input_tokens": 1530, "output_tokens": 6}
    assert silent.tokens is None


def test_tokens_add_up_only_when_every_call_reported_them() -> None:
    a: Tokens = {"input_tokens": 100, "output_tokens": 5}
    b: Tokens = {"input_tokens": 250, "output_tokens": 7}

    assert total_tokens([a, b]) == {"input_tokens": 350, "output_tokens": 12}
    assert total_tokens([a, None, b]) is None  # a partial sum would understate
    assert total_tokens([]) is None
    assert tokens_of(AIMessage("ok")) is None
    assert tokens_of(with_usage(AIMessage("ok"), 3, 4)) == {"input_tokens": 3, "output_tokens": 4}


async def test_the_local_client_asks_a_streamed_answer_for_its_usage_and_reads_it_once() -> None:
    """The real `ChatOpenAI` of `chat_model`, against a mocked OpenAI-compatible server (no network): the
    json_schema stream sends `stream_options.include_usage`, and the usage chunk comes back once, not twice
    (LangChain reads it from the stream's final completion)."""
    sent: list[dict[str, Any]] = []

    def server(request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        sent.append(body)
        text = '{"reponse": "Bonjour.", "refs": []}'
        base = {"id": "c", "object": "chat.completion.chunk", "created": 1, "model": "gemma"}
        delta = {"role": "assistant", "content": text}
        chunks = [{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": "stop"}]}]
        if body.get("stream_options", {}).get("include_usage"):
            usage = {"prompt_tokens": 1234, "completion_tokens": 56, "total_tokens": 1290}
            chunks.append({**base, "choices": [], "usage": usage})
        stream = "".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n"
        return httpx2.Response(200, text=stream, headers={"content-type": "text/event-stream"})

    config = ProviderConfig.from_env("local", LOCAL_ENV)
    model: Any = chat_model(config)
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(server))
    model.root_async_client = openai.AsyncOpenAI(base_url=config.base_url, api_key="k", http_client=http)
    model.async_client = model.root_async_client.chat.completions

    events = await collect(LLMClient(config, model).stream_structured(Reply, MESSAGES))

    assert sent[0]["stream_options"] == {"include_usage": True}
    final = events[-1]
    assert isinstance(final, Final)
    assert final.result.tokens == {"input_tokens": 1234, "output_tokens": 56}


async def test_two_refused_streamed_answers_raise_output_error() -> None:
    client, _ = tool_client([AIMessage("pas du JSON"), AIMessage('{"reponse": 3}')])

    with pytest.raises(LLMOutputError):
        await collect(client.stream_structured(Reply, MESSAGES))


async def test_a_streamed_answer_maps_a_provider_failure_to_unavailable() -> None:
    client, _ = tool_client([httpx.ReadTimeout("slow")])

    with pytest.raises(LLMUnavailable, match="ReadTimeout"):
        await collect(client.stream_structured(Reply, MESSAGES))


async def test_a_closed_stream_frees_the_gate_at_once() -> None:
    client, _ = tool_client([AIMessage('{"reponse": "' + "mot " * 50 + '", "refs": []}')])

    async with contextlib.aclosing(client.stream_structured(Reply, MESSAGES)) as stream:
        async for _ in stream:
            assert client.busy
            break

    assert not client.busy
