"""A failed chat turn stays in the conversation (TC.24, ADR-081): the short line code writes from the error,
and the thread that keeps the PO's question and the error across a reload. Offline: a scripted model that
raises."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from app.assistant.checkpoint import read_entries
from app.assistant.failure import LIMITS, OTHER, TIMEOUT, TurnFailure, describe_failure
from app.assistant.turn import run_turn
from app.core.llm import LLMUnavailable, ProviderConfig, ProviderLimit
from tests.assistant.support.chat import STOP, THREAD, Chat
from tests.assistant.support.world import FakeData
from tests.support.fakes import answer_json
from tests.support.limits import from_fixture

MISTRAL = ProviderConfig.from_env("mistral", {"MISTRAL_API_KEY": "k"})
LOCAL = ProviderConfig.from_env("local", {"LOCAL_LLM_URL": "http://box.test/v1", "LOCAL_LLM_LABEL": "Box 2"})
REQUEST = httpx.Request("POST", "https://api.test/v1/chat/completions")
UNREACHABLE_BACKEND = 'Error response 503 while fetching …: {"code":"unreachable_backend"}'


def unavailable(cause: BaseException) -> LLMUnavailable:
    """As `LLMClient` raises it: the provider's error string, the provider's exception as its cause."""
    try:
        raise LLMUnavailable(f"mistral: {type(cause).__name__}: {str(cause)[:300]}") from cause
    except LLMUnavailable as e:
        return e


def status(code: int, text: str = "") -> httpx.HTTPStatusError:
    return httpx.HTTPStatusError(text, request=REQUEST, response=httpx.Response(code, request=REQUEST))


# ── The short line, by code ─────────────────────────────────────────────────────────────────────────


def test_a_cloud_provider_out_of_service_says_who_and_its_status() -> None:
    failure = describe_failure(unavailable(status(503, UNREACHABLE_BACKEND)), MISTRAL)

    assert failure.summary == "Mistral ne répond pas pour le moment (erreur 503 de son service)."
    assert failure.retryable is True
    assert failure.detail.startswith("modèle injoignable : mistral: HTTPStatusError: Error response 503")


def test_the_self_hosted_server_is_named_by_its_label_never_a_fixed_name() -> None:
    failure = describe_failure(unavailable(httpx.ConnectError("refused")), LOCAL)

    assert failure.summary == "Le serveur auto-hébergé (Box 2) ne répond pas pour le moment."
    assert "Mac mini" not in failure.summary


@pytest.mark.parametrize("cause", [httpx.ReadTimeout("slow"), TimeoutError()])
def test_a_timeout_says_the_model_did_not_answer_in_time(cause: BaseException) -> None:
    assert describe_failure(unavailable(cause), MISTRAL).summary == TIMEOUT
    assert describe_failure(unavailable(cause), LOCAL).summary == TIMEOUT


def test_a_refusal_by_the_provider_says_so_with_its_status() -> None:
    refused = describe_failure(unavailable(status(429)), MISTRAL)
    assert refused.summary == "Mistral a refusé la demande (erreur 429)."
    assert (
        describe_failure(unavailable(status(404)), LOCAL).summary
        == "Le serveur auto-hébergé (Box 2) a refusé la demande (erreur 404)."
    )


def test_a_refusal_of_our_own_code_says_the_generic_line() -> None:
    why = "mistral-large is not an allowed mistral model"
    not_allowed = LLMUnavailable(why)  # no cause: our own code refused
    assert describe_failure(not_allowed, MISTRAL) == TurnFailure(
        summary=OTHER, detail=f"modèle injoignable : {why}", retryable=True
    )


# ── The provider's limit (rev 3): a calm line by kind, and the limit beside it ─────────────────────────

GOOGLE = ProviderConfig(
    name="google-ai-studio",
    base_url="https://g.test/v1",
    api_key="k",
    model="gemma",
    cloud=True,
    concurrency=1,
    label="Google AI Studio",
)
NOW = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)


def provider_limit(kind: str, retry_after: int | None) -> ProviderLimit:
    return ProviderLimit(
        "google-ai-studio: RateLimitError: Error code: 429",
        provider="google-ai-studio",
        model="gemma",
        kind=kind,  # type: ignore[arg-type]
        retry_after=retry_after,
        label="Google AI Studio",
    )


@pytest.mark.parametrize(
    ("kind", "retry_after", "summary", "until"),
    [
        (
            "minute",
            42,
            "Google AI Studio limite le nombre de demandes par minute : "
            "la limite est atteinte pour l'instant.",
            "2026-12-14T15:00:42+00:00",
        ),
        (
            "day",
            None,
            "Google AI Studio a épuisé le quota du jour pour ce modèle.",
            "2026-12-15T08:00:00+00:00",
        ),
        (
            "unknown",
            None,
            "Google AI Studio limite les demandes pour le moment (erreur 429).",
            "2026-12-14T15:01:00+00:00",
        ),
        (
            "busy",
            None,
            "Google AI Studio est très sollicité en ce moment : ce n'est pas votre quota.",
            "2026-12-14T15:01:00+00:00",
        ),
    ],
)
def test_a_limit_says_its_kind_calmly_and_carries_until_when(
    kind: str, retry_after: int | None, summary: str, until: str
) -> None:
    failure = describe_failure(provider_limit(kind, retry_after), GOOGLE, NOW)

    assert failure.summary == summary == LIMITS[kind].format(who="Google AI Studio")
    assert (failure.retryable, failure.cause) == (True, "provider")
    assert failure.detail.startswith("modèle injoignable : google-ai-studio: RateLimitError")
    assert failure.limit == {
        "provider": "google-ai-studio",
        "label": "Google AI Studio",
        "model": "gemma",
        "kind": kind,
        "retry_after": retry_after,
        "until": until,
    }


def test_no_other_failure_carries_a_limit() -> None:
    assert describe_failure(unavailable(status(429)), MISTRAL).limit is None  # a 429 not read by the client
    assert describe_failure(RuntimeError("bug"), MISTRAL).limit is None


# ── Whom it blames (ADR-096): what the workbench records ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("error", "cause"),
    [
        (unavailable(status(503, UNREACHABLE_BACKEND)), "provider"),  # the service down
        (unavailable(status(402, "Out of credits")), "provider"),  # a refusal: no credits
        (unavailable(status(429)), "provider"),  # a rate limit
        (unavailable(httpx.ConnectError("refused")), "provider"),  # no connection
        (unavailable(httpx.ReadTimeout("slow")), "timeout"),
        (unavailable(TimeoutError()), "timeout"),
        (LLMUnavailable("mistral-large is not an allowed mistral model"), "internal"),  # our own refusal
        (unavailable(ValueError("bad json")), "internal"),  # the line blames no one: ours
        (RuntimeError("a bug"), "internal"),
    ],
)
def test_the_cause_blames_whom_the_line_blames(error: BaseException, cause: str) -> None:
    assert describe_failure(error, MISTRAL).cause == cause


def test_any_other_failure_is_not_retryable_and_names_its_type_only() -> None:
    failure = describe_failure(RuntimeError("secret://do-not-show"), MISTRAL)

    assert failure == TurnFailure(summary=OTHER, detail="RuntimeError", retryable=False)


def test_the_detail_keeps_a_bounded_length() -> None:
    assert len(describe_failure(LLMUnavailable("x" * 5000), MISTRAL).detail) <= 500


# ── The thread keeps the failed turn ────────────────────────────────────────────────────────────────


def entries_of(chat: Chat) -> list[dict[str, Any]]:
    return asyncio.run(read_entries(chat.saver, THREAD))


def test_a_lost_model_leaves_the_question_and_the_error_in_the_thread() -> None:
    chat = Chat(status(503, UNREACHABLE_BACKEND))
    with pytest.raises(LLMUnavailable):
        chat.ask("Quels retours sur le Gantt ?")

    user, error = entries_of(chat)
    assert (user["kind"], user["turn"], user["text"]) == ("user", 1, "Quels retours sur le Gantt ?")
    assert error == {
        "kind": "error",
        "turn": 1,
        "at": "2026-12-04T09:00:00+00:00",
        "detail": error["detail"],
        # the test's local provider has no `LOCAL_LLM_LABEL`: its default label
        "summary": "Le serveur auto-hébergé (Mac mini) ne répond pas pour le moment "
        "(erreur 503 de son service).",
        "retryable": True,
        "question": "Quels retours sur le Gantt ?",
    }
    assert "unreachable_backend" in error["detail"]
    # the live event says the same, with the turn it belongs to
    sent = next(e for e in chat.events if e["type"] == "error")
    expected = {k: error[k] for k in ("turn", "detail", "summary", "retryable")}
    assert sent == expected | {"type": "error", "cause": "provider"}  # the bench records the cause (ADR-096)


def test_a_limit_is_kept_with_the_turn_and_sent_live_with_its_until() -> None:
    chat = Chat(from_fixture("limit_minute"))  # Google's per-minute 429, read by the client
    with pytest.raises(ProviderLimit):
        chat.ask("Quels retours sur le Gantt ?")

    _, error = entries_of(chat)
    limit = {
        "provider": "local",
        "label": "Mac mini",  # the test's local provider: its default label
        "model": error["limit"]["model"],
        "kind": "minute",
        "retry_after": 41,
        "until": "2026-12-04T09:00:41+00:00",  # the turn's clock, the one that stamps the entry
    }
    assert error["limit"] == limit
    assert error["summary"] == LIMITS["minute"].format(who="Le serveur auto-hébergé (Mac mini)")
    sent = next(e for e in chat.events if e["type"] == "error")
    assert sent["limit"] == limit and sent["cause"] == "provider" and sent["retryable"] is True


class BrokenData(FakeData):
    """A reader that fails before the turn's first step is saved: nothing of the turn is in the checkpoint."""

    async def known(self, question: str) -> Any:
        raise RuntimeError("database gone")


def test_a_turn_failing_before_its_first_step_still_records_the_question() -> None:
    chat = Chat(data=BrokenData())
    with pytest.raises(RuntimeError):
        chat.ask("Et la demande 12 ?")

    assert [(e["kind"], e["turn"]) for e in entries_of(chat)] == [("user", 1), ("error", 1)]
    error = entries_of(chat)[1]
    assert (error["summary"], error["detail"], error["retryable"]) == (OTHER, "RuntimeError", False)
    assert error["question"] == "Et la demande 12 ?"


def test_the_next_turn_answers_below_the_error_which_stays() -> None:
    chat = Chat(httpx.ConnectError("refused"), STOP, STOP, answer_json("Deux retours."))  # reminded once
    with pytest.raises(LLMUnavailable):
        chat.ask("Quels retours ?")
    outcome = chat.ask("Quels retours ?")

    kinds = [(e["kind"], e["turn"]) for e in entries_of(chat)]
    assert kinds == [("user", 1), ("error", 1), ("user", 2), ("answer", 2)]
    assert outcome.turn == 2 and outcome.answer["text"] == "Deux retours."


def test_a_question_failing_twice_before_its_first_step_takes_two_turns() -> None:
    chat = Chat(data=BrokenData())
    for _ in range(2):
        with pytest.raises(RuntimeError):
            asyncio.run(run_turn(chat.context(), THREAD, "Et la demande 12 ?"))

    assert [(e["kind"], e["turn"]) for e in entries_of(chat)] == [
        ("user", 1),
        ("error", 1),
        ("user", 2),
        ("error", 2),
    ]
