"""How one of René's turns ended, as the bench's row keeps it (`ending.py`): one rule for a live turn and a
recorded one. A turn that never got its chance is « not answered », not a model fail (ADR-096): its kind is
read from the turn's end (the `error` event's `cause`, a stop), never guessed on read.

Pure, offline: hand-made thread entries and run rows.
"""

import pytest

from app.assistant.failure import UNREACHABLE
from app.bench.model import STOPPED
from app.bench.targets.rene.ending import NO_ANSWER, RunRecord, TurnEnd, filled, kind_of_cause, next_turn
from app.bench.targets.rene.recording import CUT, recorded_kind
from app.db.models import BenchErrorKind, BenchStatus
from tests.bench.targets.rene.support import answered_entries

KIND = BenchErrorKind
PAYMENT = (
    "modèle injoignable : mistral: HTTPStatusError: Error response 402 while fetching https://api.test/v1/"
    'chat/completions: {"object":"error","message":"Out of credits. Top up your balance to restore access."}'
)


def end(reason: str, kind: BenchErrorKind | None = None, error: str | None = "x") -> TurnEnd:
    return TurnEnd.model_validate(
        {"reason": reason, "error": error, "error_kind": kind, "entries": answered_entries()[:2]}
    )


# ── An answer ───────────────────────────────────────────────────────────────────────────────────────


def test_an_answer_is_filled_from_the_thread_and_the_run() -> None:
    run = RunRecord(provider="local", model="gemma-3-27b", stats={"seconds": 7.25, "toolset": "v2"})
    fill = filled(TurnEnd(reason="answered", entries=answered_entries(), run=run), 1)

    assert fill.status == BenchStatus.DONE
    assert fill.answer == "Le thème TH-72 compte 16 retours."
    assert fill.refs == ["TH-72"]  # typed keys
    assert fill.tools == [
        {
            "name": "get_themes",
            "args": {"limit": 5},
            "summary": {"count": 1, "ids": {"theme": [72]}},
            "ms": 12,
        }
    ]
    assert (fill.input_tokens, fill.output_tokens) == (900, 40)
    assert (fill.provider, fill.model, fill.seconds) == ("local", "gemma-3-27b", 7.25)  # the run's
    # the tool set stays on the run row (`run.stats`, ADR-084): the row has no column of its own for it
    assert "toolset" not in fill.model_dump()


def test_a_failed_turn_keeps_its_reason_and_a_stopped_one_its_tools() -> None:
    failed = filled(
        TurnEnd(reason="failed", error="modèle injoignable : timeout", entries=answered_entries()[:2]), 1
    )
    stopped = filled(TurnEnd(reason="stopped", entries=answered_entries()[:2]), 1)
    silent = filled(TurnEnd(reason="answered", entries=answered_entries()[:2]), 1)

    assert (failed.status, failed.error, failed.answer) == (
        BenchStatus.FAILED,
        "modèle injoignable : timeout",
        None,
    )
    assert (stopped.status, stopped.error) == (BenchStatus.STOPPED, STOPPED)
    assert [t["name"] for t in stopped.tools] == ["get_themes"]
    assert (silent.status, silent.error) == (BenchStatus.FAILED, NO_ANSWER)


def test_a_conversation_turn_is_filled_from_its_own_entries_only() -> None:
    entries = answered_entries("Premier.", turn=1) + answered_entries("Second.", turn=2)[:2]  # no answer yet
    second = filled(TurnEnd(reason="answered", entries=entries), 2)

    assert (second.status, second.answer, second.error) == (BenchStatus.FAILED, None, NO_ANSWER)
    assert [t["name"] for t in second.tools] == ["get_themes"]  # turn 2's chip, not turn 1's as well
    assert filled(TurnEnd(reason="answered", entries=entries), 1).answer == "Premier."
    assert (next_turn(entries), next_turn([])) == (3, 1)


# ── Not answered (ADR-096): the kind, as the end carries it ─────────────────────────────────────────


@pytest.mark.parametrize("kind", [KIND.PROVIDER, KIND.TIMEOUT, KIND.INTERRUPTED, KIND.RENE])
def test_a_failed_turn_keeps_the_kind_its_end_carries(kind: BenchErrorKind) -> None:
    fill = filled(end("failed", kind), 1)
    assert (fill.status, fill.error_kind) == (BenchStatus.FAILED, kind)


def test_a_failure_nobody_blamed_or_a_turn_with_no_answer_is_rene_s() -> None:
    assert filled(end("failed", None), 1).error_kind == KIND.RENE  # an older process's event: never the model
    silent = filled(end("answered", KIND.PROVIDER, None), 1)  # no answer entry: René's, whatever was said
    assert (silent.error, silent.error_kind) == (NO_ANSWER, KIND.RENE)


def test_a_stop_is_written_stopped_and_an_answer_has_no_kind() -> None:
    stopped = filled(end("stopped"), 1)
    assert (stopped.status, stopped.error, stopped.error_kind) == (BenchStatus.STOPPED, STOPPED, KIND.STOPPED)
    answered = filled(TurnEnd(reason="answered", entries=answered_entries()), 1)
    assert (answered.status, answered.error_kind) == (BenchStatus.DONE, None)


def test_the_error_event_s_cause_names_the_kind_and_an_unknown_one_is_rene_s() -> None:
    assert [kind_of_cause(c) for c in ("provider", "timeout", "internal")] == [
        KIND.PROVIDER,
        KIND.TIMEOUT,
        KIND.RENE,
    ]
    assert kind_of_cause(None) == kind_of_cause("weather") == KIND.RENE


def test_a_recorded_turn_s_kind_is_read_from_the_detail_our_code_wrote() -> None:
    assert recorded_kind("done", None) is None
    assert recorded_kind("stopped", None) == KIND.STOPPED
    assert recorded_kind("failed", PAYMENT) == KIND.PROVIDER
    assert recorded_kind("failed", f"{UNREACHABLE} : local: ReadTimeout: timed out") == KIND.TIMEOUT
    assert recorded_kind("failed", CUT) == KIND.INTERRUPTED
    assert (
        recorded_kind("failed", f"{UNREACHABLE} : mistral: not configured (URL, model or key)") == KIND.RENE
    )
    assert recorded_kind("failed", "RuntimeError") == KIND.RENE


def test_a_limit_of_a_provider_whose_id_has_a_dash_is_the_provider_s_never_rene_s() -> None:
    limit = f"{UNREACHABLE} : google-ai-studio: RateLimitError: Error code: 429 - [{{'error': …}}]"
    assert recorded_kind("failed", limit) == KIND.PROVIDER
    assert (
        recorded_kind("failed", f"{UNREACHABLE} : google-ai-studio: APITimeoutError: timed out")
        == KIND.TIMEOUT
    )
    assert recorded_kind("failed", f"{UNREACHABLE} : g2: RateLimitError: 429") == KIND.PROVIDER
    # our own refusal names no exception type, whatever the provider's id
    assert (
        recorded_kind("failed", f"{UNREACHABLE} : google-ai-studio: not configured (URL, model or key)")
        == KIND.RENE
    )
