"""A provider's rate limit or quota (rev 3): its 429 read by code (`limits.classify`), raised as
`ProviderLimit` by the client, and the view the chat and the runs carry (`limit_view`). Offline: the SDKs' own
exceptions, built from fixtures; Google's 429 is its documented shape, not yet recorded live."""

from datetime import UTC, datetime

import httpx
import pytest

from app.core.llm import LLMClient, LLMUnavailable, ProviderConfig, ProviderLimit, classify, limit_view
from app.core.llm.errors import HIDDEN
from app.core.llm.limits import LimitInfo, limit_detail, limit_of, until
from tests.support.fakes import ScriptedToolModel
from tests.support.limits import fixture, from_fixture, mistral_error, openai_error
from tests.support.llm import Verdict

NOW = datetime(2026, 12, 14, 15, 0, 0, tzinfo=UTC)  # 07:00 in California (PST, UTC-8)


# ── classify: what a 429 says ─────────────────────────────────────────────────────────────────────────


def test_google_per_minute_quota_is_a_minute_limit_with_its_retry_delay() -> None:
    assert classify(from_fixture("limit_minute")) == LimitInfo(kind="minute", retry_after=41)


def test_google_daily_quota_is_a_day_limit_whatever_short_delay_it_names() -> None:
    assert classify(from_fixture("limit_day")) == LimitInfo(kind="day", retry_after=3)


def test_the_retry_after_header_comes_before_the_body() -> None:
    f = fixture("limit_minute")
    error = openai_error(429, f["body"], {"Retry-After": "12"})
    assert classify(error) == LimitInfo(kind="minute", retry_after=12)


def test_a_retry_in_the_message_is_read_when_no_delay_is_given() -> None:
    body = {"error": {"code": 429, "message": "Quota exceeded per minute. Please retry in 17.3s."}}
    assert classify(openai_error(429, body)) == LimitInfo(kind="minute", retry_after=18)  # rounded up


def test_any_429_is_a_limit_even_when_nothing_else_parses() -> None:
    assert classify(openai_error(429, "rate limited")) == LimitInfo(kind="unknown", retry_after=None)
    assert classify(openai_error(429, None)) == LimitInfo(kind="unknown", retry_after=None)


def test_a_mistral_429_is_a_limit_read_from_its_quoted_body() -> None:
    text = '{"object":"error","message":"Requests rate limit exceeded","type":"rate_limited","code":"1300"}'
    assert classify(mistral_error(429, text)) == LimitInfo(kind="unknown", retry_after=None)
    assert classify(mistral_error(429, text, {"retry-after": "5"})) == LimitInfo(
        kind="unknown", retry_after=5
    )


def test_a_daily_limit_named_in_a_message_is_read_in_the_text() -> None:
    text = '{"message":"Daily token quota exceeded"}'
    assert classify(mistral_error(429, text)) == LimitInfo(kind="day", retry_after=None)


def test_a_limit_under_another_exception_is_found() -> None:
    try:
        raise RuntimeError("wrapped") from from_fixture("limit_minute")
    except RuntimeError as e:
        assert classify(e) == LimitInfo(kind="minute", retry_after=41)


@pytest.mark.parametrize(
    "error",
    [
        openai_error(503, "Service Unavailable"),  # a bare 503 (a server with no model loaded): no notice
        openai_error(503, None),
        mistral_error(503, '{"code":"unreachable_backend"}'),
        openai_error(400, {"error": {"message": "bad request"}}),
        TimeoutError("slow"),
        httpx.ConnectError("refused"),
    ],
)
def test_anything_but_a_429_or_a_busy_provider_is_no_limit(error: BaseException) -> None:
    assert classify(error) is None


# ── busy: the provider's capacity, not the PO's quota ─────────────────────────────────────────────────


def test_google_503_high_demand_is_busy() -> None:
    assert classify(from_fixture("error_503")) == LimitInfo(kind="busy", retry_after=None)


def test_an_overloaded_529_is_busy_and_keeps_a_retry_after_header() -> None:
    body = {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}
    assert classify(openai_error(529, body, {"retry-after": "8"})) == LimitInfo(kind="busy", retry_after=8)


def test_a_busy_view_lasts_a_minute_when_no_wait_is_named() -> None:
    assert until("busy", None, NOW) == datetime(2026, 12, 14, 15, 1, tzinfo=UTC)


# ── until when, and the view ──────────────────────────────────────────────────────────────────────────


def limit(
    kind: str = "minute", retry_after: int | None = 42, label: str = "Google AI Studio"
) -> ProviderLimit:
    return ProviderLimit(
        "google-ai-studio: RateLimitError: …",
        provider="google-ai-studio",
        model="gemma-4-26b-a4b-it",
        kind=kind,  # type: ignore[arg-type]
        retry_after=retry_after,
        label=label,
    )


def test_the_view_says_who_which_model_the_kind_the_wait_and_until_when() -> None:
    assert limit_view(limit(), NOW) == {
        "provider": "google-ai-studio",
        "label": "Google AI Studio",
        "model": "gemma-4-26b-a4b-it",
        "kind": "minute",
        "retry_after": 42,
        "until": "2026-12-14T15:00:42+00:00",
    }


def test_a_day_limit_lasts_until_the_next_midnight_pacific() -> None:
    assert until("day", 3, NOW) == datetime(2026, 12, 15, 8, 0, tzinfo=UTC)  # PST: UTC-8
    summer = datetime(2026, 7, 1, 6, 30, tzinfo=UTC)  # 23:30 the day before in California (PDT)
    assert until("day", None, summer) == datetime(2026, 7, 1, 7, 0, tzinfo=UTC)


def test_a_minute_or_unnamed_limit_with_no_wait_lasts_a_minute() -> None:
    assert until("minute", None, NOW) == datetime(2026, 12, 14, 15, 1, tzinfo=UTC)
    assert limit_view(limit("unknown", None), NOW)["until"] == "2026-12-14T15:01:00+00:00"


def test_a_view_without_a_label_names_the_provider() -> None:
    assert limit_view(limit(label=""), NOW)["label"] == "google-ai-studio"


def test_only_a_limit_has_a_view() -> None:
    assert limit_of(limit(), NOW) is not None
    assert limit_of(LLMUnavailable("mistral: TimeoutError: slow"), NOW) is None


# ── The client raises it ──────────────────────────────────────────────────────────────────────────────

KEY = "AIzaSy-test-0123456789-abcdef"
CONFIG = ProviderConfig(
    name="google-ai-studio",
    base_url="https://g.test/v1",
    api_key=KEY,
    model="gemma-4-26b-a4b-it",
    cloud=False,
    concurrency=1,
    label="Google AI Studio",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_the_client_raises_a_provider_limit_an_llm_unavailable_still() -> None:
    client = LLMClient(CONFIG, ScriptedToolModel(script=[from_fixture("limit_minute")]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    error = raised.value
    assert isinstance(error, ProviderLimit)
    assert (error.provider, error.model, error.kind, error.retry_after, error.label) == (
        "google-ai-studio",
        "gemma-4-26b-a4b-it",
        "minute",
        41,
        "Google AI Studio",
    )
    assert str(error).startswith("google-ai-studio: RateLimitError: Error code: 429")


@pytest.mark.anyio
async def test_a_limit_keeps_the_key_scrubbing() -> None:
    body = {"error": {"code": 429, "message": f"quota per day exceeded for key {KEY}"}}
    client = LLMClient(CONFIG, ScriptedToolModel(script=[openai_error(429, body)]))

    with pytest.raises(ProviderLimit) as raised:
        await client.structured(Verdict, [])

    assert HIDDEN in str(raised.value) and KEY not in str(raised.value)
    assert raised.value.kind == "day"
    assert raised.value.__cause__ is None  # the key was in the text: the SDK's exception is not chained


@pytest.mark.anyio
async def test_any_other_failure_stays_a_plain_llm_unavailable() -> None:
    client = LLMClient(CONFIG, ScriptedToolModel(script=[openai_error(503, {"error": {"message": "down"}})]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    assert not isinstance(raised.value, ProviderLimit)


# ── The provider's own message (Google wraps its error in a list: the SDK's text leaves it out) ───────


@pytest.mark.anyio
async def test_a_recorded_google_400_keeps_its_message_in_the_detail() -> None:
    error = from_fixture("error_400")
    assert str(error) == "Error code: 400"  # the SDK's own text: the message is in the body only
    client = LLMClient(CONFIG, ScriptedToolModel(script=[error]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    assert not isinstance(raised.value, ProviderLimit)
    assert str(raised.value) == (
        "google-ai-studio: APIStatusError: Error code: 400 - Thinking budget is not supported for this model."
    )


@pytest.mark.anyio
async def test_a_recorded_google_503_high_demand_is_a_busy_provider_and_says_why() -> None:
    client = LLMClient(CONFIG, ScriptedToolModel(script=[from_fixture("error_503")]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    assert isinstance(raised.value, ProviderLimit) and raised.value.kind == "busy"
    assert "experiencing high demand" in str(raised.value)


@pytest.mark.anyio
async def test_the_provider_s_message_is_cut_and_scrubbed_of_the_key() -> None:
    body = [{"error": {"code": 400, "message": f"API key {KEY} not valid. " + "x" * 400}}]
    client = LLMClient(CONFIG, ScriptedToolModel(script=[openai_error(400, body)]))

    with pytest.raises(LLMUnavailable) as raised:
        await client.structured(Verdict, [])

    said = str(raised.value)
    assert HIDDEN in said and KEY not in said and "AIza" not in said
    assert len(said) <= len("google-ai-studio: APIStatusError: ") + 300
    assert raised.value.__cause__ is None  # the key was in the body: the SDK's exception is not chained


def test_a_list_wrapped_429_is_a_limit_and_a_body_code_alone_says_so_too() -> None:
    body = [{"error": {"code": 429, "message": "Resource exhausted.", "status": "RESOURCE_EXHAUSTED"}}]
    assert classify(openai_error(429, body)) == LimitInfo(kind="unknown", retry_after=None)

    wrapped = RuntimeError("quota")  # no HTTP status of its own, the provider's body kept
    wrapped.body = body  # type: ignore[attr-defined]
    assert classify(wrapped) == LimitInfo(kind="unknown", retry_after=None)


def test_a_route_s_503_detail_tells_a_busy_provider_from_a_quota() -> None:
    assert limit_detail(limit("busy", None)) == "provider busy"
    assert limit_detail(limit("day", None)) == limit_detail(limit("minute")) == "provider limit"
